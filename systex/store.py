"""Local run ledger. Each terminal update commits the result and digest together."""
import hashlib
import json
import os
import platform
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import psutil

from . import __version__


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


class Store:
    def __init__(self, directory=None):
        folder = Path(directory or os.environ.get("SYSTEX_DATA_DIR") or Path.home() / ".systex")
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = folder / "history.sqlite3"
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, label TEXT NOT NULL, source_kind TEXT NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL, finished_at TEXT,
                runtime_os TEXT, architecture TEXT, app_version TEXT, config TEXT, config_sha256 TEXT,
                payload TEXT, output_sha256 TEXT, raw BLOB, owner_pid INTEGER, owner_start REAL,
                stop_requested INTEGER DEFAULT 0)""")
            pending = db.execute("SELECT id,owner_pid,owner_start FROM runs WHERE status='running'").fetchall()
        for row in pending:
            try:
                alive = psutil.Process(row["owner_pid"]).create_time() == row["owner_start"]
            except (psutil.NoSuchProcess, ValueError):
                alive = False
            except psutil.AccessDenied:
                continue
            if not alive:
                payload = self.get(row["id"])["payload"]
                self.finish(row["id"], "interrupted", {**payload, "reason": "실행 프로세스가 종료되었습니다."})

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def begin(self, kind, label, source, config, raw=None):
        run = uuid.uuid4().hex
        with self.connect() as db:
            db.execute("""INSERT INTO runs
                (id,kind,label,source_kind,status,created_at,runtime_os,architecture,app_version,
                 config,config_sha256,payload,raw,owner_pid,owner_start)
                VALUES (?,?,?,?,'running',?,?,?,?,?,?,?,?,?,?)""",
                       (run, kind, label, source, now(), platform.system(), platform.machine(), __version__,
                        canonical(config), digest(config), "{}", raw, os.getpid(), psutil.Process().create_time()))
        return run

    def finish(self, run, status, payload):
        with self.connect() as db:
            db.execute("""UPDATE runs SET status=?,finished_at=?,payload=?,output_sha256=?
                          WHERE id=? AND status='running'""",
                       (status, now(), canonical(payload), digest(payload), run))

    def progress(self, run, payload):
        with self.connect() as db:
            db.execute("UPDATE runs SET payload=? WHERE id=? AND status='running'", (canonical(payload), run))

    def stop(self, run):
        with self.connect() as db:
            db.execute("UPDATE runs SET stop_requested=1 WHERE id=? AND kind='lab' AND status='running'", (run,))

    def should_stop(self, run):
        with self.connect() as db:
            return bool(db.execute("SELECT stop_requested FROM runs WHERE id=?", (run,)).fetchone()[0])

    def raw(self, run):
        with self.connect() as db:
            row = db.execute("SELECT raw FROM runs WHERE id=? AND kind='diagnosis'", (run,)).fetchone()
        if not row:
            raise ValueError("설정 진단 기록을 선택하세요.")
        return row[0]

    def get(self, run):
        with self.connect() as db:
            row = db.execute("""SELECT id,kind,label,status,source_kind,created_at,finished_at,app_version,
                            architecture,runtime_os,config,config_sha256,payload,output_sha256,
                            stop_requested FROM runs WHERE id=?""", (run,)).fetchone()
        if row is None:
            raise KeyError("실행 기록을 찾을 수 없습니다.")
        record = dict(row)
        for field in ("config", "payload"):
            record[field] = json.loads(record[field])
        return record

    def list(self, limit=200, offset=0):
        with self.connect() as db:
            return [dict(row) for row in db.execute("""SELECT id,kind,label,status,source_kind,
                    created_at,finished_at,runtime_os,architecture FROM runs
                    ORDER BY rowid DESC LIMIT ? OFFSET ?""", (limit, offset))]
