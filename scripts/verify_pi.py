"""Pi에 배포한 앱에서 번들 합성 자료로 종단 검증을 반복한다."""

import argparse
import hashlib
import json
import platform
import time
import zipfile
from datetime import datetime, timezone
from http.client import HTTPConnection
from pathlib import Path


def verify(port, output):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    began = datetime.now(timezone.utc).isoformat()

    def http(method, route, body=None):
        conn = HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            conn.request(method, route, body, {"Content-Type": "application/json"})
            response = conn.getresponse()
            data = response.read()
            if response.status != 200:
                raise RuntimeError(f"{method} {route} HTTP {response.status}")
            return data
        finally:
            conn.close()

    def submit(route, body=None):
        raw = http("POST", route, body)
        record = json.loads(raw)
        end = time.monotonic() + 60
        while record["status"] == "running" and time.monotonic() < end:
            time.sleep(0.1)
            record = json.loads(http("GET", f"/api/runs/{record['id']}"))
        if record["status"] != "completed":
            raise RuntimeError(f"실행 {record['id']} 상태 {record['status']}")
        return record

    records = {}

    def archive(name, record):
        (output / (name + ".json")).write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        records[name] = record["id"]
        return record["payload"]

    for name in ("linux-normal", "linux-mismatch", "windows-missing"):
        record = submit("/api/diagnose", (Path("examples") / (name + ".json")).read_bytes())
        archive(name, record)
    for target in ("parser", "policy"):
        for version in ("v1", "v2"):
            name = f"{target}-{version}"
            body = json.dumps(dict(target=target, version=version, seed=42, cases=96, seconds=15)).encode()
            payload = archive(name, submit("/api/lab", body))
            if payload["executed"] != 96 or (payload["violations"] > 0) != (version == "v1"):
                raise RuntimeError("번들 시험 결과가 등록 버전의 계약과 다릅니다.")
        run_id = records[target + "-v1"]
        replay = archive(target + "-replay", submit(f"/api/runs/{run_id}/replay"))
        if not replay["reproduced"] or replay["reproduced"] != replay["attempted"]:
            raise RuntimeError("번들 원본 입력 재현에 실패했습니다.")
        comparison = archive(target + "-compare", submit("/api/compare", json.dumps(
            {"before": run_id, "after": records[target + "-v2"]}).encode()))
        if not comparison["comparable"]:
            raise RuntimeError("교육용 두 버전의 입력열을 비교할 수 없습니다.")
    change = archive("snapshot-compare", submit("/api/compare", json.dumps(
        {"before": records["linux-normal"], "after": records["linux-mismatch"]}).encode()))
    if not change["comparable"] or len(change["changes"]) != 1:
        raise RuntimeError("스냅샷 변경 감지에 실패했습니다.")
    score = archive("evaluation", submit("/api/evaluate"))
    for fmt in ("html", "md", "json", "csv"):
        raw = http("GET", f"/api/runs/{records['parser-v1']}/report/{fmt}")
        (output / ("report." + fmt)).write_bytes(raw)
    files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.iterdir())}
    source_hashes = {}
    with zipfile.ZipFile("bundle.zip") as archive:
        for name in archive.namelist():
            if name.startswith(("systex/", "scripts/")):
                checksum = hashlib.sha256(Path(name).read_bytes()).hexdigest()
                if checksum != hashlib.sha256(archive.read(name)).hexdigest():
                    raise RuntimeError(f"배포 ZIP과 설치한 파일의 해시가 다릅니다 ({name}).")
                source_hashes[name] = checksum
    result = {"started_utc": began, "finished_utc": datetime.now(timezone.utc).isoformat(),
              "release": Path.cwd().name, "port": port, "os": platform.system(), "architecture": platform.machine(),
              "python": platform.python_version(), "runtime_status": json.loads(http("GET", "/api/status")),
              "model": Path("/proc/device-tree/model").read_bytes().rstrip(b"\0").decode(),
              "bundle_sha256": hashlib.sha256(Path("bundle.zip").read_bytes()).hexdigest(),
              "source_kind": "synthetic_fixture / educational_model", "records": records, "sha256": files,
              "source_sha256": source_hashes,
              "rule_matches": score["exact_status_matches"], "rule_total": score["total"],
              "power_watts": None, "network_isolation_verified": False}
    (output / "measurements.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    verify(args.port, args.out)
