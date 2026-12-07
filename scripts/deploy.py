"""사용자가 명시한 Raspberry Pi 한 대에 SYSTEX를 배포한다."""

import argparse
import hashlib
import io
import json
import os
import platform
import re
import shlex
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import uuid
import zipfile
from contextlib import closing
from http.client import HTTPConnection, HTTPException
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1] if __file__ != "<stdin>" and __file__ != "-" else None
MAX_BUNDLE = 16 * 1024 * 1024
INSTALL_RESERVE = 256 * 1024 * 1024
EXAMPLES = r"examples/(linux|windows)-(normal|mismatch|missing|conflict|unsupported)\.json"
SOURCE_PATHS = [
    r"README\.md", r"requirements(?:-dev)?\.txt",
    r"systex/(?:__init__|__main__|api|web|cli|diagnostics|evaluation|lab_worker|lab|store|service|models|benchmark|reports)\.py",
    r"systex/static/(?:index\.html|app\.js|style\.css)",
    r"tests/test_(?:deploy|diagnostics|models|lab|store|integration|web|reports)\.py", r"models/manifest\.json",
    EXAMPLES, r"evaluation/(?:inputs/[0-9]{3}|truth)\.json",
    r"docs/(?:scope|snapshot|deploy|research-notes|models|lab|verification|demo)\.md",
    r"docs/snapshot\.schema\.json",
    r"scripts/(?:deploy|demo|model_prepare|verify_pi)\.py",
]


def allowed(name):
    return any(re.fullmatch(pattern, name, re.ASCII) for pattern in SOURCE_PATHS)


def ssh_target(value):
    account = r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}@)?"
    host = r"(?:[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}|\[[0-9a-fA-F:]+\])"
    if not re.fullmatch(account + host, value, re.ASCII):
        raise ValueError("SSH 별칭 또는 사용자명@호스트를 지정하세요.")
    return value


def make_bundle(root):
    # Only product directories are traversed. User databases and virtual environments may be large.
    names = [root / name for name in ("README.md", "requirements.txt", "requirements-dev.txt")]
    for directory in ("systex", "systex/static", "tests", "models", "examples", "evaluation",
                      "evaluation/inputs", "docs", "scripts"):
        parent = root / directory
        if parent.is_dir() and parent.resolve() == parent.absolute():
            names.extend(parent.iterdir())
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(names):
            name = file.relative_to(root).as_posix()
            if allowed(name) and file.is_file() and file.resolve() == file.absolute():
                archive.write(file, name)
    data = output.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        verified_members(archive)
        if not {"systex/__main__.py", "requirements.txt", "models/manifest.json"} <= set(archive.namelist()):
            raise ValueError("배포에 필요한 앱·의존성·모델 명세 파일이 빠졌습니다.")
    return data


def verified_members(archive):
    members = archive.infolist()
    if len(members) > 512 or sum(m.file_size for m in members) > MAX_BUNDLE:
        raise ValueError("소스 패키지 크기 제한을 초과했습니다.")
    if len(set(archive.namelist())) != len(members) or any(not allowed(m.filename) for m in members):
        raise ValueError("소스 패키지에 허용하지 않은 경로가 있습니다.")
    return members


def project_root(value):
    home = Path.home().resolve()
    location = Path(value).expanduser()
    if not location.is_absolute():
        location = home / location
    path = location.resolve()
    if path in (home, Path(path.anchor)):
        raise ValueError("홈이나 파일시스템 루트 대신 별도 프로젝트 디렉터리를 지정하세요.")
    return path


def release_path(directory, release):
    if not re.fullmatch(r"r-[a-f0-9]{16}", release):
        raise ValueError("배포 ID 형식이 올바르지 않습니다.")
    path = directory / "releases" / release
    if path.resolve() != path:
        raise ValueError("배포 경로의 심볼릭 링크를 확인하세요.")
    return path


def pi_info(directory):
    model_file = Path("/proc/device-tree/model")
    model = model_file.read_bytes().rstrip(b"\0").decode(errors="replace") if model_file.is_file() else ""
    if platform.system() != "Linux" or platform.machine() not in ("aarch64", "arm64") or "Raspberry Pi 5" not in model:
        raise ValueError("지정한 기기에서 ARM64 Linux와 Raspberry Pi 5 모델 정보를 확인할 수 없습니다.")
    if sys.version_info < (3, 11):
        raise ValueError("고정한 FastAPI와 Uvicorn에는 Pi의 Python 3.11 이상이 필요합니다.")
    ancestor = next(p for p in (directory, *directory.parents) if p.exists())
    if ancestor.stat().st_uid != os.getuid() or not os.access(ancestor, os.W_OK | os.X_OK):
        raise ValueError("Pi 사용자가 소유하고 쓸 수 있는 경로를 지정하세요.")
    memory = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":", 1)
        if key in ("MemTotal", "MemAvailable"):
            memory[key + "_bytes"] = int(value.split()[0]) * 1024
    os_release = platform.freedesktop_os_release()
    return {"model": model, "os": os_release["PRETTY_NAME"], "architecture": platform.machine(),
            "python": platform.python_version(), "free_bytes": shutil.disk_usage(ancestor).free,
            **memory, "project_dir": str(directory)}


def _proc_start(pid):
    return Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()[19]


def _owns_listener(pid, port):
    listener = f"0100007F:{port:04X}"
    inodes = set()
    for line in Path(f"/proc/{pid}/net/tcp").read_text().splitlines()[1:]:
        fields = line.split()
        if fields[1] == listener and fields[3] == "0A":
            inodes.add(f"socket:[{fields[9]}]")
    if inodes:
        for fd in Path(f"/proc/{pid}/fd").iterdir():
            try:
                if os.readlink(fd) in inodes:
                    return True
            except FileNotFoundError:
                continue
    return False


def _recorded_process(path, record):
    proc = Path(f"/proc/{record['pid']}")
    expected = [str(path / ".venv/bin/python"), "-m", "systex", "serve", "--port", str(record["port"])]
    native = b"\0".join(map(os.fsencode, expected)) + b"\0"
    try:
        if proc.joinpath("cwd").resolve() != path or _proc_start(record["pid"]) != record["start_ticks"]:
            return False
        actual = proc.joinpath("cmdline").read_bytes()
        if "cmdline_sha256" not in record:
            return actual == native
        # binfmt emulators may prepend their own argv. The full kernel-reported bytes must still match
        # the launched child and end with this release's original command, including the recorded port.
        return ((actual == native or actual.endswith(b"\0" + native))
                and hashlib.sha256(actual).hexdigest() == record["cmdline_sha256"])
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return False


def _healthy(pid, port):
    connection = HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        if not _owns_listener(pid, port):
            return False
        connection.request("GET", "/api/status")
        response = connection.getresponse()
        return response.status == 200 and isinstance(json.loads(response.read(262144)), dict)
    except (OSError, ValueError, HTTPException):
        return False
    finally:
        connection.close()


def ensure_running(path):
    import fcntl
    with (path / "ensure.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        record = json.loads((path / "server.json").read_text(encoding="utf-8"))
        pid, port = record["pid"], record["port"]
        if type(pid) is not int or pid <= 0 or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("server.json의 PID 또는 포트가 올바르지 않습니다.")
        digest = hashlib.sha256((path / "bundle.zip").read_bytes()).hexdigest()
        if _recorded_process(path, record):
            if _healthy(pid, port):
                return {"release": path.name, **record, "status": "already_running", "health": 200,
                        "directory": str(path), "bundle_sha256": digest}
            raise ValueError("기존 앱 프로세스의 상태 응답을 확인할 수 없습니다. 서버 로그를 확인하세요.")
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError as exc:
                raise ValueError("기록된 loopback 포트를 사용할 수 없습니다. 기존 서비스의 상태를 확인하세요.") from exc
        started = start_release(path, digest, port, record.get("model_runtime", ""))
        return {**started, "status": "started"}


def stop_release(path):
    record = json.loads((path / "server.json").read_text())
    pid = record["pid"]
    try:
        fd = os.pidfd_open(pid)
    except ProcessLookupError:
        return {"status": "already_stopped"}
    try:
        if not _recorded_process(path, record):
            raise ValueError("PID의 실행 정보가 배포 기록과 다릅니다. 중지하지 않았습니다.")
        signal.pidfd_send_signal(fd, signal.SIGTERM)
        import select
        poll = select.poll()
        poll.register(fd, select.POLLIN)
        if not poll.poll(5000):
            raise ValueError("프로세스가 5초 안에 종료되지 않았습니다. 앱 로그를 확인하세요.")
        return {"status": "stopped", "release": path.name}
    finally:
        os.close(fd)


def copy_history(previous, new):
    source = previous / "data" / "history.sqlite3"
    destination = new / "data"
    destination.mkdir(mode=0o700, exist_ok=False)
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as origin:
        with closing(sqlite3.connect(destination / "history.sqlite3")) as copy:
            origin.backup(copy)
            if copy.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("복사한 SQLite 이력의 무결성 검증에 실패했습니다.")


def install_release(path, expected_hash, port, model_runtime="", previous=None):
    packed = path / "bundle.zip"
    if packed.stat().st_size > MAX_BUNDLE or hashlib.sha256(packed.read_bytes()).hexdigest() != expected_hash:
        raise ValueError("업로드한 소스의 크기 또는 SHA-256이 일치하지 않습니다.")
    with zipfile.ZipFile(packed) as archive:
        for item in verified_members(archive):
            destination = path / PurePosixPath(item.filename)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as target, archive.open(item) as source:
                shutil.copyfileobj(source, target)
    py = str(path / ".venv/bin/python")
    if shutil.disk_usage(path).free < INSTALL_RESERVE:
        raise ValueError("소스 압축을 푼 뒤 설치 여유 공간이 256 MiB보다 적습니다.")
    temporary = path / "install-tmp"
    temporary.mkdir()
    environment = {**os.environ, "TMPDIR": str(temporary), "PIP_NO_INPUT": "1"}
    with (path / "install.log").open("xb") as log:
        subprocess.run([sys.executable, "-m", "venv", str(path / ".venv")], check=True, env=environment,
                       stdout=log, stderr=log)
        subprocess.run([py, "-m", "pip", "--disable-pip-version-check", "--no-cache-dir", "install",
                        "--only-binary=:all:", "-r", "requirements.txt"], check=True, env=environment,
                       stdout=log, stderr=log, cwd=path, timeout=600)
    if previous is None:
        return start_release(path, expected_hash, port, model_runtime)
    # Install/prepare first. The existing service stays online during dependency installation.
    old = json.loads((previous / "server.json").read_text())
    with closing(sqlite3.connect((previous / "data/history.sqlite3").as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("SELECT count(*) FROM runs WHERE status='running'").fetchone()[0]:
            raise ValueError("이전 배포에 진행 중인 실행이 있습니다. 이력을 보존하려면 완료 후 전환하세요.")
    stop_release(previous)
    try:
        copy_history(previous, path)
        return start_release(path, expected_hash, port, model_runtime or old.get("model_runtime", ""))
    except Exception:
        old_hash = hashlib.sha256((previous / "bundle.zip").read_bytes()).hexdigest()
        start_release(previous, old_hash, old["port"], old.get("model_runtime", ""))
        raise


def start_release(path, expected_hash, port, model_runtime):
    py = str(path / ".venv/bin/python")
    env = {**os.environ, "SYSTEX_DATA_DIR": str(path / "data")}
    if model_runtime:
        env["SYSTEX_LLAMA_SERVER"] = model_runtime
    with (path / "server.log").open("ab") as log:
        child = subprocess.Popen([py, "-m", "systex", "serve", "--port", str(port)], cwd=path,
                                 env=env,
                                 stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    try:
        for _ in range(80):
            if child.poll() is not None:
                raise ValueError("서버가 시작 중 종료됐습니다. 배포 디렉터리의 server.log를 확인하세요.")
            if _healthy(child.pid, port):
                cmdline = Path(f"/proc/{child.pid}/cmdline").read_bytes()
                record = {"pid": child.pid, "start_ticks": _proc_start(child.pid), "port": port,
                          "cmdline_sha256": hashlib.sha256(cmdline).hexdigest(),
                          "model_runtime": model_runtime}
                pending = path / ("server-" + uuid.uuid4().hex + ".tmp")
                try:
                    pending.write_text(json.dumps(record), encoding="utf-8")
                    pending.replace(path / "server.json")
                finally:
                    pending.unlink(missing_ok=True)
                return {"release": path.name, "directory": str(path), "health": 200, "bundle_sha256": expected_hash, **record}
            time.sleep(0.25)
        raise ValueError("시작한 서버의 상태 응답을 확인하지 못했습니다.")
    except BaseException:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
        raise


def remote(action, directory, release, port, digest, model_runtime="", predecessor=""):
    os.umask(0o077)
    directory = project_root(directory)
    info = pi_info(directory)
    if action == "check":
        return info
    path = release_path(directory, release)
    previous = release_path(directory, predecessor) if predecessor else None
    if action == "stop":
        return stop_release(path)
    if action == "ensure":
        return ensure_running(path)
    if model_runtime and (not Path(model_runtime).is_absolute() or not Path(model_runtime).is_file()
                          or not os.access(model_runtime, os.X_OK)):
        raise ValueError("Pi의 실행 가능한 llama-server 절대 경로를 확인하세요.")
    if action == "restart":
        recorded = json.loads((path / "server.json").read_text())
        digest = hashlib.sha256((path / "bundle.zip").read_bytes()).hexdigest()
        stop_release(path)
        return start_release(path, digest, recorded["port"], model_runtime or recorded.get("model_runtime", ""))
    if action == "prepare":
        if info["free_bytes"] < INSTALL_RESERVE + 2 * MAX_BUNDLE:
            raise ValueError("앱 설치 공간 288 MiB 이상이 필요합니다. 모델 저장 공간은 별도입니다.")
        if previous:
            old = json.loads((previous / "server.json").read_text())
            if old["port"] != port or not _owns_listener(old["pid"], port) or _proc_start(old["pid"]) != old["start_ticks"]:
                raise ValueError("지정한 이전 배포와 이 포트의 실행 상태가 일치하지 않습니다.")
        else:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))
        path.mkdir(parents=True, exist_ok=False)
        return {**info, "release_path": str(path)}
    if action == "install":
        return install_release(path, digest, port, model_runtime, previous)
    raise ValueError("지원하지 않는 배포 단계입니다.")


def ssh(args, command, payload, timeout):
    options = ["ssh", "-T", "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes",
               "-o", "ConnectTimeout=10", "-o", "ForwardAgent=no", "-o", "ClearAllForwardings=yes"]
    if args.ssh_port:
        options += ["-p", str(args.ssh_port)]
    if args.identity:
        options += ["-o", "IdentitiesOnly=yes", "-i", str(args.identity)]
    result = subprocess.run([*options, ssh_target(args.target), command], input=payload,
                            stdout=subprocess.PIPE, timeout=timeout, check=True)
    return result.stdout.decode("utf-8")


def deploy(args):
    if not 1 <= args.port <= 65535 or args.ssh_port is not None and not 1 <= args.ssh_port <= 65535:
        raise ValueError("포트 번호는 1~65535 범위여야 합니다.")
    release = args.stop or args.restart or args.ensure_running or "r-" + uuid.uuid4().hex[:16]
    digest = ""

    def call(action, timeout=60):
        command = shlex.join(["python3", "-", "--remote", action, args.directory, release, str(args.port), digest,
                              args.model_runtime or "", args.from_release or ""])
        return json.loads(ssh(args, command, Path(__file__).read_bytes(), timeout))

    for action, selected in (("check", args.check), ("stop", args.stop), ("restart", args.restart),
                             ("ensure", args.ensure_running)):
        if selected:
            return call(action)
    data = make_bundle(ROOT)
    digest = hashlib.sha256(data).hexdigest()
    print(f"배포 ID {release} · 소스 SHA-256 {digest}", flush=True)
    ready = call("prepare")
    destination = shlex.quote(str(PurePosixPath(ready["release_path"]) / "bundle.zip"))
    print(json.dumps(ready, ensure_ascii=False), flush=True)
    # The shell's noclobber flag also prevents a retried upload from replacing an earlier copy.
    ssh(args, "umask 077 && set -C && cat > " + destination, data, 120)
    return call("install", timeout=900)


def main():
    if len(sys.argv) == 9 and sys.argv[1] == "--remote":
        result = remote(sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), sys.argv[6], sys.argv[7], sys.argv[8])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("target", help="사용자가 지정한 SSH 별칭 또는 사용자명@주소")
        parser.add_argument("--directory", default="systex", help="Pi 사용자가 소유한 별도 프로젝트 경로. 상대 경로는 홈 기준")
        parser.add_argument("--port", type=int, default=8765, help="Pi 앱의 loopback 포트")
        parser.add_argument("--ssh-port", type=int, help="SSH 포트. 생략하면 SSH 설정을 따릅니다.")
        parser.add_argument("--identity", type=Path, help="SSH에 사용할 로컬 키 파일 경로")
        parser.add_argument("--model-runtime", help="Pi에 설치된 llama-server 실행 파일의 절대 경로")
        action = parser.add_mutually_exclusive_group()
        action.add_argument("--check", action="store_true", help="Pi의 모델·OS·설치 경로·자원 확인")
        action.add_argument("--stop", metavar="RELEASE_ID", help="이 배포가 시작한 서버만 중지")
        action.add_argument("--restart", metavar="RELEASE_ID", help="기존 배포를 같은 포트와 이력으로 재시작")
        action.add_argument("--ensure-running", metavar="RELEASE_ID", help="상태를 확인하고 중지된 배포만 기존 설정으로 시작")
        action.add_argument("--from-release", metavar="RELEASE_ID", help="지정한 배포의 포트와 SQLite 이력을 이어받아 새로 배포")
        result = deploy(parser.parse_args())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(f"배포 오류: {exc}", file=sys.stderr)
        sys.exit(1)
