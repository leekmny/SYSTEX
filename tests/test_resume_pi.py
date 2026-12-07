import copy
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

import pytest

from scripts import resume_pi as resume
from systex import models
from systex.diagnostics import diagnose


ROOT = Path(__file__).resolve().parents[1]


class LocalLedger:
    """In-memory transport. No sockets or remote devices are used."""

    def __init__(self, monkeypatch):
        payload = diagnose((ROOT / "evaluation/inputs/214.json").read_bytes())
        self.source = {"id": resume.SOURCE_ID, "kind":"diagnosis", "source_kind":"synthetic_fixture",
                       "status":"completed", "runtime_os":"Linux", "architecture":"aarch64",
                       "config":{}, "payload":payload}
        seal(self.source)
        monkeypatch.setattr(resume,"SOURCE_SHA",self.source["output_sha256"])
        self.rows = [self.source]
        self.status = {"runtime_os":"Linux","architecture":"aarch64","offline":True}
        self.posts = 0
        self.ambiguous = False

    def model(self, status="completed", key="1"):
        result = json.loads((ROOT/"evidence/pi-models/all-checks-e2b.json").read_bytes())
        result["id"] = key * 32
        result["status"] = status
        result["config"].update(model="e4b", source_sha256=self.source["output_sha256"])
        p = result["payload"]
        p.update(model="e4b", status=status)
        p["manifest"].update(models.MODELS["e4b"])
        if status=="running":
            result["payload"] = {}
        seal(result)
        self.rows.append(result)
        return result

    def request(self, method, path):
        if method=="POST":
            assert path == "/api/runs/"+resume.SOURCE_ID+"/model/e4b"
            self.posts += 1
            row = self.model("running","f")
            if self.ambiguous:
                raise TimeoutError()
            return wire(row)
        if path=="/api/status":
            return wire(self.status)
        if path.startswith("/api/runs?"):
            return wire([{k:v for k,v in row.items() if k in ("id","status","kind")} for row in self.rows])
        run_id = path.split("/")[3]
        return wire(next(row for row in self.rows if row["id"]==run_id))


def seal(row):
    row["output_sha256"] = resume.digest(row["payload"])
    row["config_sha256"] = resume.digest(row["config"])


def wire(row):
    return json.dumps(row,ensure_ascii=False,indent=2).encode()


def test_noop_on_missing_active_and_concurrent(monkeypatch):
    ledger=LocalLedger(monkeypatch)
    assert resume.resume(ledger)["state"]=="missing"
    other={"id":"2"*32,"kind":"lab","status":"running"}
    ledger.rows.append(other)
    assert resume.resume(ledger,run_missing=True)["state"]=="busy"
    active=ledger.model("running")
    assert resume.resume(ledger,run_missing=True)["id"]==active["id"]
    assert ledger.posts==0


def test_terminal_can_submit_once_and_ambiguous_post_is_not_retried(monkeypatch):
    ledger=LocalLedger(monkeypatch)
    ledger.model("interrupted")
    assert resume.resume(ledger)["state"]=="interrupted"
    ledger.ambiguous=True
    with pytest.raises(ValueError,match="접수"):
        resume.resume(ledger,run_missing=True)
    assert ledger.posts==1
    assert resume.resume(ledger,run_missing=True)["state"]=="running"
    assert ledger.posts==1


def test_existing_run_waits_by_id_without_another_submission(monkeypatch,tmp_path):
    ledger=LocalLedger(monkeypatch)
    row=ledger.model()
    complete=copy.deepcopy(row)
    row.update(status="running",payload={},output_sha256=None)
    def finish(_):
        row.clear()
        row.update(complete)
    monkeypatch.setattr(resume.time,"sleep",finish)
    result=resume.resume(ledger,run_missing=True,wait=2,out=tmp_path/"e4b.json")
    assert result["state"]=="completed" and result["id"]==row["id"]
    assert ledger.posts==0


def test_existing_verified_record_atomic_exact_export_and_no_relaunch(monkeypatch,tmp_path):
    ledger=LocalLedger(monkeypatch)
    expected=ledger.model()
    expected_bytes=wire(expected)
    out=tmp_path/"report.json"
    result=resume.resume(ledger,run_missing=True,out=out)
    assert result["state"]=="completed" and result["valid_responses"]==9
    assert out.read_bytes()==expected_bytes
    assert resume.resume(ledger,out=out)["id"]==expected["id"]
    out.write_bytes(b'{"original":"keep"}')
    with pytest.raises(ValueError):
        resume.resume(ledger,run_missing=True,out=out)
    assert out.read_bytes()==b'{"original":"keep"}' and ledger.posts==0


def test_wrong_source_device_and_duplicate_ids_never_post(monkeypatch):
    ledger=LocalLedger(monkeypatch)
    ledger.status["architecture"]="AMD64"
    with pytest.raises(ValueError):
        resume.resume(ledger,run_missing=True)
    ledger.status["architecture"]="aarch64"
    ledger.source["payload"]["snapshot"]["snapshot_id"]="snap-999"
    with pytest.raises(ValueError):
        resume.resume(ledger,run_missing=True)
    ledger=LocalLedger(monkeypatch)
    ledger.rows.append(copy.deepcopy(ledger.source))
    with pytest.raises(ValueError):
        resume.resume(ledger,run_missing=True)
    assert ledger.posts==0


def test_completed_but_conflicting_evidence_cannot_be_replaced(monkeypatch):
    ledger=LocalLedger(monkeypatch)
    row=ledger.model()
    row["payload"]["annotations"][1]=row["payload"]["annotations"][0]
    row["payload"]["output_sha256"]=models.hash_json(row["payload"]["annotations"])
    seal(row)
    with pytest.raises(ValueError):
        resume.resume(ledger,run_missing=True)
    ledger=LocalLedger(monkeypatch)
    ledger.model(key="1")
    ledger.model(key="2")
    with pytest.raises(ValueError):
        resume.resume(ledger,run_missing=True)
    assert ledger.posts==0


def test_entrypoint_reads_http_report_and_reuses_bytes_without_post(monkeypatch,tmp_path,capsys):
    # Local HTTP replay of the stored real E2B response structure, with synthetic E4B metadata.
    # The source output hash is pinned to this test's locally generated diagnosis only.
    ledger=LocalLedger(monkeypatch)
    model=ledger.model()
    requests=[]
    class Replay(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(("GET",self.path))
            payload=ledger.request("GET",self.path)
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):
            requests.append(("POST",self.path))
            self.send_error(409)

        def log_message(self,*_):
            pass

    with ThreadingHTTPServer(("127.0.0.1",0), Replay) as server:
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            out=tmp_path/"e4b.json"
            code=resume.main(["--port",str(server.server_port),"--run-missing","--out",str(out)])
            assert code==0
            assert json.loads(capsys.readouterr().out)["id"]==model["id"]
            assert out.read_bytes()==wire(model)
            assert ("GET","/api/runs/"+model["id"]+"/report/json") in requests
            assert all(method=="GET" for method,_ in requests)
            assert resume.main(["--port",str(server.server_port),"--out",str(out)])==0
            assert out.read_bytes()==wire(model)
        finally:
            server.shutdown()
            thread.join()
