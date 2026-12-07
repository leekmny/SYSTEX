import sqlite3
from concurrent.futures import ThreadPoolExecutor

from systex.store import Store
from systex.service import Service


def test_history_is_immutable_and_persists(tmp_path):
    store = Store(tmp_path)
    run = store.begin("lab", "시험", "educational_model", {"seed": 1})
    store.finish(run, "completed", {"executed": 3})
    store.finish(run, "error", {"executed": 0})
    reread = Store(tmp_path).get(run)
    assert reread["payload"]["executed"] == 3
    assert len(reread["output_sha256"]) == 64
    assert reread["status"] == "completed"


def test_recover_orphan_preserve_live_job(tmp_path):
    store = Store(tmp_path)
    gone = store.begin("lab", "중단", "educational_model", {})
    live = store.begin("lab", "실행", "educational_model", {})
    with sqlite3.connect(store.path) as db:
        db.execute("UPDATE runs SET owner_pid=-1 WHERE id=?", (gone,))
    assert Store(tmp_path).get(gone)["status"] == "interrupted"
    assert Store(tmp_path).get(live)["status"] == "running"


def test_concurrent_writes(tmp_path):
    store = Store(tmp_path)
    with ThreadPoolExecutor(max_workers=5) as pool:
        ids = list(pool.map(lambda i: store.begin("diagnosis", str(i), "synthetic_fixture", {}), range(12)))
    assert len(set(ids)) == len(store.list()) == 12


def test_job_error_retains_last_measurement(tmp_path):
    service = Service(tmp_path)

    def compute(run):
        service.store.progress(run, {"completed_tasks": 1})
        raise ValueError("측정 중단")

    row = service.execute("benchmark", "비교", "mixed", {}, compute)
    assert row["status"] == "error"
    assert row["payload"]["completed_tasks"] == 1
