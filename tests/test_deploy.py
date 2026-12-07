import io
import hashlib
import json
import os
import socket
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from scripts.deploy import _owns_listener, _recorded_process, copy_history, ensure_running, make_bundle, pi_info, ssh_target, stop_release, verified_members


class DeploymentTests(unittest.TestCase):
    def test_only_named_ssh_target(self):
        self.assertEqual(ssh_target("student@pi-lab"), "student@pi-lab")
        for value in ("", "-Foverride", "a;rm", "ssh pi@host", "user@host/path", "a@b@localhost"):
            with self.assertRaises(ValueError):
                ssh_target(value)

    @unittest.skipIf(Path("/proc/device-tree/model").exists(), "실제 하드웨어는 별도 검사합니다.")
    def test_non_pi_rejected_without_creating_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "release"
            with self.assertRaisesRegex(ValueError, "Raspberry Pi 5"):
                pi_info(destination)
            self.assertFalse(destination.exists())

    def test_archive_does_not_capture_private_files_or_model_weights(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for file in ("requirements.txt", "systex/__main__.py", "models/manifest.json",
                         "systex/.env", ".ssh/id_ed25519", "models/model.gguf", "data/state.db",
                         "examples/personal.json", "systex/private.key", "systex/private_config.py"):
                path = root / file
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("data")
            with zipfile.ZipFile(io.BytesIO(make_bundle(root))) as archive:
                self.assertEqual(set(archive.namelist()), {"requirements.txt", "systex/__main__.py", "models/manifest.json"})

    def test_unsafe_archive_entry_rejected_before_extract(self):
        for names in (["../file"], ["systex/../../file"], ["/systex/app.py"], ["src/secret.txt"]):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                for name in names:
                    archive.writestr(name, "x")
            with zipfile.ZipFile(data) as archive:
                with self.assertRaises(ValueError):
                    verified_members(archive)

    def test_copy_history_preserves_source_and_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "old"
            (old / "data").mkdir(parents=True)
            new = Path(tmp) / "new"
            new.mkdir()
            with closing(sqlite3.connect(old / "data" / "history.sqlite3")) as db:
                db.execute("CREATE TABLE runs(id, status)")
                db.execute("INSERT INTO runs VALUES ('from-previous', 'completed')")
                db.commit()
            copy_history(old, new)
            for release in (old, new):
                with closing(sqlite3.connect(release / "data" / "history.sqlite3")) as db:
                    self.assertEqual(db.execute("SELECT id FROM runs").fetchall(), [("from-previous",)])
            with self.assertRaises(FileExistsError):
                copy_history(old, new)

    @unittest.skipUnless(sys.platform == "linux", "Pi 중지 절차는 Linux procfs를 사용합니다.")
    def test_listener_matches_own_pid_and_port(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            self.assertTrue(_owns_listener(os.getpid(), port))
        self.assertFalse(_owns_listener(os.getpid(), port))

    @unittest.skipUnless(sys.platform == "linux", "Pi 중지 절차는 Linux pidfd를 사용합니다.")
    def test_stop_preserves_unrelated_process(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "server.json").write_text(json.dumps({"pid": os.getpid(), "start_ticks": "0", "port": 1234}))
            with self.assertRaisesRegex(ValueError, "PID"):
                stop_release(path)

    @unittest.skipUnless(sys.platform == "linux", "Pi 재시작은 Linux procfs와 flock을 사용합니다.")
    def test_ensure_keeps_occupied_port_and_starts_once_after_pid_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            release = Path(tmp)
            py = release / ".venv/bin/python"
            py.parent.mkdir(parents=True)
            py.symlink_to(sys.executable)
            runtime = str(release / "llama-server")
            Path(runtime).symlink_to(sys.executable)
            (release / "bundle.zip").write_bytes(b"test package identity")
            with socket.socket() as listener:
                listener.bind(("127.0.0.1", 0))
                listener.listen()
                port = listener.getsockname()[1]
                stale = {"pid": os.getpid(), "start_ticks": "0", "port": port, "model_runtime": runtime}
                (release / "server.json").write_text(json.dumps(stale))
                with self.assertRaisesRegex(ValueError, "포트"):
                    ensure_running(release)
                self.assertEqual(json.loads((release / "server.json").read_text()), stale)
            # Use the project's installed engine and dependencies with the temporary release interpreter.
            paths = [str(Path(__file__).resolve().parents[1]), *filter(None, sys.path)]
            with patch.dict(os.environ, {"PYTHONPATH": os.pathsep.join(paths)}):
                try:
                    with ThreadPoolExecutor(max_workers=2) as callers:
                        results = list(callers.map(ensure_running, (release, release)))
                    self.assertEqual({r["status"] for r in results}, {"started", "already_running"})
                    self.assertEqual(len({r["pid"] for r in results}), 1)
                    self.assertEqual(ensure_running(release)["pid"], results[0]["pid"])
                    self.assertTrue((release / "data/history.sqlite3").is_file())
                    record = json.loads((release / "server.json").read_text())
                    self.assertEqual(record["model_runtime"], runtime)
                    self.assertEqual(record["port"], port)
                    cmdline = Path(f"/proc/{record['pid']}/cmdline").read_bytes()
                    self.assertEqual(record["cmdline_sha256"], hashlib.sha256(cmdline).hexdigest())
                    with self.subTest("mismatched process identity"):
                        wrong = {**record, "cmdline_sha256": "0" * 64}
                        (release / "server.json").write_text(json.dumps(wrong))
                        try:
                            with self.assertRaisesRegex(ValueError, "PID"):
                                stop_release(release)
                            self.assertTrue(_owns_listener(record["pid"], port))
                        finally:
                            (release / "server.json").write_text(json.dumps(record))
                    with self.subTest("legacy records require exact native argv"):
                        legacy = {k: v for k, v in record.items() if k != "cmdline_sha256"}
                        expected = [str(py), "-m", "systex", "serve", "--port", str(port)]
                        native = cmdline == b"\0".join(map(os.fsencode, expected)) + b"\0"
                        self.assertEqual(_recorded_process(release, legacy), native)
                    environ = Path(f"/proc/{record['pid']}/environ").read_bytes().split(b"\0")
                    self.assertIn(os.fsencode("SYSTEX_LLAMA_SERVER=" + runtime), environ)
                    with closing(HTTPConnection("127.0.0.1", port, timeout=3)) as conn:
                        conn.request("POST", "/api/examples/linux-normal.json", body=b"")
                        saved = json.load(conn.getresponse())["id"]
                    stop_release(release)
                    stale = {**record, "pid": 2147483647}
                    (release / "server.json").write_text(json.dumps(stale))
                    revived = ensure_running(release)
                    self.assertEqual(revived["status"], "started")
                    self.assertNotEqual(revived["pid"], record["pid"])
                    with closing(HTTPConnection("127.0.0.1", port, timeout=3)) as conn:
                        conn.request("GET", "/api/runs/" + saved)
                        self.assertEqual(json.load(conn.getresponse())["id"], saved)
                finally:
                    if json.loads((release / "server.json").read_text())["pid"] != os.getpid():
                        stop_release(release)
