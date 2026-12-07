"""노트북의 지정된 SSH 터널을 통해 snap-214 E4B 전체 검사 한 건을 회수한다."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from contextlib import contextmanager

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from systex import models


SOURCE_ID = "b68c0902d896414a81c461b7b2591751"
SOURCE_SHA = "6bb0c4a620d02e9e21a557f42a5dc307272d6d314b71b58d0637bde7cb7ff185"
SNAPSHOT_ID = "snap-214"
# Same nine projected observations as the recovered E2B all-checks run.
INPUT_SHA = "f2cc438c2094c0d3b8de0f07ac9d7ea17fa4010782e8664cf292657d08ca13b6"
TERMINAL = {"interrupted", "error", "timeout", "cancelled", "not_run", "unverified"}
MAX_BYTES = 8 * 1024 * 1024


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode(raw):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "응답 JSON에 중복된 키가 있습니다.")
        return result
    return json.loads(raw, object_pairs_hook=unique)


class Tunnel:
    def __init__(self, port):
        require(1 <= port <= 65535, "터널 포트 범위를 확인하세요.")
        self.port = port

    def request(self, method, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            conn.request(method, path, headers={"Accept":"application/json"})
            response = conn.getresponse()
            require(response.status == 200, f"터널 API 응답 HTTP {response.status} ({method}).")
            data = response.read(MAX_BYTES+1)
            require(len(data) <= MAX_BYTES, "API 응답 크기가 제한을 초과했습니다.")
            return data
        finally:
            conn.close()


@contextmanager
def submit_lock():
    """Serialize submitters of this one follow-up on this laptop."""
    path = Path(tempfile.gettempdir()) / ("systex-resume-" + SOURCE_ID + ".lock")
    with path.open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt
                if not handle.tell():
                    handle.write(b"0")
                    handle.flush()
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError("같은 노트북에서 E4B 재개 요청을 확인 중입니다.") from exc
        yield


def valid_id(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value), "실행 ID 형식을 확인하세요.")
    return value


def read_run(api, run_id):
    row = decode(api.request("GET", "/api/runs/" + valid_id(run_id)))
    require(isinstance(row,dict) and row.get("id") == run_id, "요청한 ID와 받은 실행 기록의 ID가 다릅니다.")
    return row


def platform_ok(record):
    return record.get("runtime_os") == "Linux" and record.get("architecture") in ("aarch64","arm64")


def verify_source(api):
    require(platform_ok(decode(api.request("GET","/api/status"))), "지정했던 Linux ARM64 앱을 확인할 수 없습니다.")
    row = read_run(api, SOURCE_ID)
    p = row["payload"]
    require(row["kind"] == "diagnosis" and row["status"] == "completed" and platform_ok(row)
            and row["source_kind"] == "synthetic_fixture" and p["snapshot"]["snapshot_id"] == SNAPSHOT_ID
            and row["output_sha256"] == SOURCE_SHA == digest(p), "원본 진단 ID·프로필 또는 결과 해시가 다릅니다.")
    checks = [item["check_id"] for item in p["results"]]
    require(len(checks) == len(set(checks)) == 9, "원본 진단의 9개 검사 ID가 일치하지 않습니다.")
    return checks


def verify_link(row):
    config = row["config"]
    require(row["kind"] == "model" and platform_ok(row) and row["source_kind"] == "synthetic_fixture"
            and row["config_sha256"] == digest(config) and config["model"] == "e4b"
            and config["source_id"] == SOURCE_ID and config["source_sha256"] == SOURCE_SHA
            and config["source_snapshot_id"] == SNAPSHOT_ID, "E4B 기록의 원본 연결 또는 설정 해시가 다릅니다.")


def verify_complete(row, checks):
    valid_id(row["id"])
    verify_link(row)
    p = row["payload"]
    require(row["status"] == p["status"] == "completed" and p["model"] == "e4b" and platform_ok(p)
            and p["inference_device"] == "Raspberry Pi 5 Model B Rev 1.1" and p["model_unloaded"] is True
            and row["output_sha256"] == digest(p), "완료 상태·Pi 장치·해제 기록·결과 해시를 확인하세요.")
    require(all(p["manifest"].get(k) == v for k,v in models.MODELS["e4b"].items()), "E4B 모델 manifest가 다릅니다.")
    obs, annotations = p["observations"], p["annotations"]
    require(models.hash_json(obs) == p["input_sha256"] == INPUT_SHA and [i["check_id"] for i in obs] == checks,
            "E2B와 같은 9개 관측 자료인지 확인할 수 없습니다.")
    require(len(annotations) == 9 and [item["check_id"] for item in annotations] == checks
            and models.hash_json(annotations) == p["output_sha256"], "9개 설명의 검사 ID·순서·해시가 다릅니다.")
    expected_exact = expected_uncertainty = attempts = 0
    for item, annotated in zip(obs, annotations):
        grade = models.grade(annotated["answer"], item)
        history = annotated["attempt_history"]
        require(grade == annotated["review"] and grade["citations_verified"] and history
                and history[-1]["status"] == "valid", "설명의 근거 또는 시도 기록을 검증하지 못했습니다.")
        expected_exact += grade["evidence_exact"]
        expected_uncertainty += grade["uncertainty_match"]
        attempts += len(history)
    metrics = p["metrics"]
    require((metrics["valid_responses"], metrics["attempts"], metrics["retries"],
             metrics["exact_evidence"], metrics["matched_uncertainty"])
            == (9, attempts, attempts-9, expected_exact, expected_uncertainty), "9개 설명과 집계 지표가 다릅니다.")


def inventory(api):
    ids, matches, busy = set(), [], []
    offset = 0
    while True:
        page = decode(api.request("GET", f"/api/runs?limit=200&offset={offset}"))
        require(isinstance(page,list) and len(page) <= 200,"실행 이력 페이지 형식이 다릅니다.")
        for summary in page:
            run_id = valid_id(summary["id"])
            require(run_id not in ids, "이력에 중복 ID가 있습니다. 목록이 바뀌었다면 조회를 다시 실행하세요.")
            ids.add(run_id)
            if summary["status"] == "running":
                busy.append(run_id)
            if summary["kind"] != "model":
                continue
            row = read_run(api, run_id)
            config = row["config"]
            if config.get("source_id") == SOURCE_ID and config.get("model") == "e4b":
                verify_link(row)
                require(row["status"] in TERMINAL | {"completed","running"}, "알 수 없는 E4B 실행 상태입니다.")
                if row["status"] != "running":
                    require(row["output_sha256"] == digest(row["payload"]), "보존된 E4B 결과 해시가 다릅니다.")
                matches.append(row)
        if len(page) < 200:
            break
        offset += len(page)
    require(SOURCE_ID in ids, "실행 목록에 원본 진단 ID가 없습니다.")
    current = [r for r in matches if r["status"] in ("completed","running")]
    require(len(current) <= 1, "완료 또는 진행 중인 E4B 기록이 중복됩니다. 원본을 개별 확인하세요.")
    return (current or matches or [None])[0], busy


def save_verified(api, row, checks, out):
    if out is None:
        return
    raw = api.request("GET", "/api/runs/" + row["id"] + "/report/json")
    exported = decode(raw)
    verify_complete(exported, checks)
    require(exported == row, "독립 JSON 보고서와 실행 조회 결과가 다릅니다.")
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=out.parent, prefix=".systex-report-", delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink()
            raise
    try:
        try:
            os.link(temp, out)
        except FileExistsError:
            require(out.is_file() and out.stat().st_size == len(raw) and out.read_bytes() == raw,
                    "기존 증거 파일의 바이트가 다릅니다. 별도 출력 경로를 지정하세요.")
    finally:
        temp.unlink(missing_ok=True)


def resume(api, *, run_missing=False, wait=0, out=None):
    checks = verify_source(api)
    submitted = False
    if run_missing:
        with submit_lock():
            row, busy = inventory(api)
            if row is None or row["status"] in TERMINAL:
                if out is not None and Path(out).exists():
                    raise ValueError("출력 파일이 이미 있으며 대응하는 완료 이력이 없습니다. 기존 증거를 확인하세요.")
                if busy:
                    return {"state":"busy","active_ids":busy}
                try:
                    row = decode(api.request("POST", "/api/runs/"+SOURCE_ID+"/model/e4b"))
                    valid_id(row["id"])
                    verify_link(row)
                    submitted = True
                except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
                    raise ValueError("E4B 요청의 접수 여부를 확인할 수 없습니다. 기본 조회로 이력을 확인하세요.") from exc
    else:
        row, _ = inventory(api)
    if row is None:
        return {"state":"missing","source_id":SOURCE_ID}
    was_running = row["status"] == "running"
    deadline = time.monotonic()+wait
    while row["status"]=="running" and time.monotonic()<deadline:
        time.sleep(min(4, max(0,deadline-time.monotonic())))
        row = read_run(api,row["id"])
        verify_link(row)
    state = row["status"]
    require(state in TERMINAL | {"completed","running"}, "알 수 없는 실행 상태입니다.")
    result = {"state":state, "id":row["id"], "source_id":SOURCE_ID}
    if state=="completed":
        if was_running or submitted:
            current, _ = inventory(api)
            require(current is not None and current["id"] == row["id"] and current["output_sha256"] == row["output_sha256"],
                    "완료 시점의 이력과 대기하던 결과가 다릅니다.")
        verify_complete(row,checks)
        save_verified(api,row,checks,out)
        result.update(valid_responses=9, output_sha256=row["output_sha256"])
        if out is not None:
            result["out"] = str(out)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766, help="127.0.0.1의 기존 SSH 터널 포트")
    parser.add_argument("--run-missing", action="store_true", help="미완료 E4B 전체 검사 한 건만 요청")
    parser.add_argument("--wait", type=int, default=0, metavar="SECONDS", help="진행 중인 기록을 조회할 최대 대기 시간")
    parser.add_argument("--out", type=Path, help="검증한 원본 JSON 보고서를 저장할 경로")
    args = parser.parse_args(argv)
    try:
        require(args.wait>=0, "대기 시간은 0 이상이어야 합니다.")
        result = resume(Tunnel(args.port), run_missing=args.run_missing, wait=args.wait, out=args.out)
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        print(f"재개 확인 실패: {exc}",file=sys.stderr)
        return 1
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["state"]=="completed" else 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
