import csv
import io
import json
import time
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from systex.reports import export
from systex.service import EXAMPLES, Service
from systex.web import create_app


def test_product_rejects_outbound_socket_before_dns():
    script = """import socket
from systex.service import enable_offline
enable_offline()
try:
    socket.getaddrinfo('outside.invalid', 443)
except PermissionError:
    pass
else:
    raise AssertionError('external DNS was allowed')
with socket.socket() as s:
    try:
        s.connect(('192.0.2.1', 443))
    except PermissionError:
        pass
    else:
        raise AssertionError('external connection was allowed')
assert socket.getaddrinfo('127.0.0.1', 8765)
"""
    subprocess.run([sys.executable, "-c", script], check=True, timeout=10)


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path), base_url="http://localhost") as c:
        yield c


def test_import_compare_reproduce_and_export(client):
    first = client.post("/api/examples/linux-normal.json").json()
    second = client.post("/api/diagnose", content=EXAMPLES["linux-mismatch.json"].read_bytes(),
                         headers={"content-type":"application/json"}).json()
    assert second["payload"]["summary"]["fail"] == 1
    diff = client.post("/api/compare", json={"before":first["id"],"after":second["id"]}).json()
    assert diff["payload"]["comparable"] and len(diff["payload"]["changes"]) == 1
    root = "/api/runs/" + second["id"]
    rerun = client.post(root+"/replay").json()
    assert rerun["payload"]["reproduced"] == 1
    for fmt in ("html","md","csv","json"):
        resp = client.get(root+"/report/"+fmt)
        assert resp.status_code == 200 and second["output_sha256"] in resp.text
    assert client.get(root+"/report/json").json() == second


def test_origin_size_target_and_schema(client):
    assert client.post("/api/examples/linux-normal.json", headers={"origin":"https://example.org"}).status_code == 403
    assert client.post("/api/diagnose",content=b"0"*65537).status_code == 413
    assert client.post("/api/diagnose",json={"password":"example"}).status_code == 400
    assert client.post("/api/lab",json={"target":"anything"}).status_code == 422
    assert client.post("/api/lab",json={"target":"parser","url":"https://example.org"}).status_code == 422
    assert client.get("/api/runs").json() == []


def test_live_stop_and_restart(client,tmp_path):
    run = client.post("/api/lab", json={"cases":2048,"seconds":30}).json()
    root = "/api/runs/"+run["id"]
    client.post(root+"/stop").raise_for_status()
    for _ in range(150):
        row = client.get(root).json()
        if row["status"] != "running":
            break
        time.sleep(.04)
    assert row["status"] == "cancelled"
    assert Service(tmp_path).store.get(row["id"])["output_sha256"] == row["output_sha256"]


def test_export_escapes_model_response(client):
    row = client.post("/api/examples/linux-normal.json").json()
    row["payload"]["results"][0]["reason"] = '<script>alert("test")</script>'
    row["payload"]["results"][0]["title"] = '=1+2'
    html, _ = export(row,"html")
    assert "<script>" not in html and "&lt;script&gt;" in html
    csv_text, _ = export(row,"csv")
    entries = list(csv.reader(io.StringIO(csv_text)))
    assert any(entry and entry[0] == "'=1+2" for entry in entries)
