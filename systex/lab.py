"""Execution boundary for SYSTEX's two bundled, data-only teaching fixtures."""

import json
import math
import multiprocessing
import platform
import time
import uuid
from hashlib import sha256

from .lab_worker import ENGINE, MAX_STEPS, TARGETS, VERSIONS, digest, encode, worker


MAX_CASES = 2048
MAX_SECONDS = 30
MAX_SEED = 2**32 - 1
LABEL = {"label_set": "정규화한 표시 이름", "relation_count": "관계 표시 건수",
         "input_rejection": "형식 오류 입력 거부"}


def validate(target, version, seed, cases, seconds):
    if type(target) is not str or target not in TARGETS or version not in VERSIONS:
        raise ValueError("번들 시험 대상과 버전을 선택해 주세요.")
    if type(seed) is not int or not 0 <= seed <= MAX_SEED:
        raise ValueError("시드는 0 이상 4294967295 이하의 정수여야 합니다.")
    if type(cases) is not int or not 1 <= cases <= MAX_CASES:
        raise ValueError(f"사례 수는 1부터 {MAX_CASES}까지 지정할 수 있습니다.")
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0 < seconds <= MAX_SECONDS:
        raise ValueError(f"시간 제한은 0초 초과 {MAX_SECONDS}초 이하여야 합니다.")


def _supervise(target, version, seed, cases, seconds, replay_cases, on_record, cancelled):
    started = time.monotonic()
    deadline = started + seconds
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=worker, args=(sender, target, version, seed, cases, replay_cases),
                              name="systex-bundled-lab", daemon=True)
    try:
        process.start()
        sender.close()
        while True:
            if cancelled and cancelled():
                return "cancelled"
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return "timeout"
            if receiver.poll(min(remaining, 0.04)):
                try:
                    record = json.loads(receiver.recv_bytes(131072))
                except EOFError:
                    return "error"
                on_record(record)
                if record["done"]:
                    return "completed"
    finally:
        sender.close()
        receiver.close()
        if process.pid is not None:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join()
            process.close()


def _record_event(result, event, by_outcome):
    outcome = event["outcome"]
    result["executed"] += 1
    result["valid"] += int(event["valid"])
    result["methods"][event["method"]] += 1
    successful = outcome in ("pass", "expected_rejection")
    if outcome == "expected_rejection":
        result["expected_rejections"] += 1
    if not successful:
        result["violations"] += 1
    key = (event["valid"], outcome)
    if key in by_outcome:
        group = by_outcome[key]
        group["occurrences"] += 1
        if not successful:
            group["other_cases"].append({key: event[key] for key in ("case", "input_sha256", "original_input")})
        return
    check = TARGETS[result["target_id"]] if event["valid"] else "input_rejection"
    evidence_id = f"L{len(by_outcome) + 1:03}"
    group = {"evidence_id": evidence_id, "check_id": check, "first_case": event["case"], "error_type": outcome,
             "expected": event["expected"], "actual": event["actual"], "original_input": event["original_input"],
             "input_sha256": event["input_sha256"], "occurrences": 1}
    result["evidence"][evidence_id] = {"check_id": check, "case": event["case"], "method": event["method"],
                                       "original_input": group["original_input"], "input_sha256": group["input_sha256"],
                                       "observed": group["actual"], "expected": group["expected"]}
    by_outcome[key] = group
    if not successful:
        group.update(reproduction=event["reproduction"], minimization=event["minimization"], other_cases=[],
                     dedup_key=[result["target_id"], result["target_version"], check, outcome])
        result["findings"].append(group)


def run_lab(target: str, version: str, seed: int = 42, cases: int = 96, seconds: float = 5,
            cancelled=None, progress=None, *, run_id=None) -> dict:
    validate(target, version, seed, cases, seconds)
    started = time.monotonic()
    budget = {"seed": seed, "cases": cases, "seconds": seconds, "max_input_bytes": 512,
              "max_state_steps": MAX_STEPS, "max_relation_pairs": 9}
    result = {"run_id": run_id or uuid.uuid4().hex, "target_id": target, "target_version": version, "seed": seed,
              "engine_version": ENGINE, "profile": "bundled_educational", "source_kind": "educational_model",
              "runtime_os": platform.system(), "architecture": platform.machine(), "python": platform.python_version(),
              "budget": budget, "config_sha256": digest([ENGINE, target, version, budget]),
              "executed": 0, "valid": 0, "expected_rejections": 0, "violations": 0,
              "methods": {"generation": 0, "mutation": 0, "state_generation": 0},
              "results": [], "evidence": {}, "findings": [], "peak_rss_bytes": None,
              "branch_coverage": None, "input_corpus_sha256": sha256(b"").hexdigest()}
    by_outcome = {}

    def on_record(record):
        for event in record["events"]:
            _record_event(result, event, by_outcome)
        result["input_corpus_sha256"] = record["input_corpus_sha256"]
        result["peak_rss_bytes"] = record["peak_rss_bytes"]
        if progress:
            progress({key: result[key] for key in ("executed", "violations", "valid", "expected_rejections")})

    result["status"] = _supervise(target, version, seed, cases, seconds, None, on_record, cancelled)
    result["elapsed_seconds"] = time.monotonic() - started
    result["unique_findings"] = len(result["findings"])
    result["valid_ratio"] = result["valid"] / result["executed"] if result["executed"] else None
    groups = list(by_outcome.values())
    for check in (TARGETS[target], "input_rejection"):
        observations = [g for g in groups if g["check_id"] == check]
        failed = any(g.get("dedup_key") for g in observations)
        status = "not_run"
        if failed:
            status = "fail"
        elif observations:
            status = "pass"
        result["results"].append({"check_id": check, "label": LABEL[check], "status": status,
                                  "evidence_ids": [g["evidence_id"] for g in observations],
                                  "tested": sum(g["occurrences"] for g in observations)})
    result["observations_sha256"] = digest([result["results"], result["evidence"], result["findings"]])
    return result


def replay(result: dict) -> dict:
    """Repeat the stored representatives in a fresh, time-limited worker."""
    target, version = result.get("target_id"), result.get("target_version")
    validate(target, version, 0, 1, 5)
    if result.get("engine_version") != ENGINE:
        raise ValueError("시험 엔진 버전이 달라 저장한 실행을 재현할 수 없습니다.")
    findings = result.get("findings")
    if not isinstance(findings, list) or len(findings) > 16:
        raise ValueError("재현 기록 형식을 확인해 주세요.")
    cases = []
    for item in findings:
        sample = item["original_input"]
        if len(encode(sample)) > 512 or digest(sample) != item["input_sha256"]:
            raise ValueError("저장한 입력의 크기 또는 해시가 실행 기록과 다릅니다.")
        cases.append((item["evidence_id"], sample, item["error_type"], item["expected"], item["actual"]))
    rows = []
    status = _supervise(target, version, 0, 1, 5, cases, lambda m: rows.extend(m["results"]), None)
    return {"status": status, "attempted": len(rows), "reproduced": sum(r["reproduced"] for r in rows),
            "results": rows, "source_run_id": result["run_id"], "engine_version": ENGINE,
            "runtime_os": platform.system(), "architecture": platform.machine()}
