"""비식별 평가 입력과 별도 정답표로 공통 규칙 엔진을 채점한다."""

import hashlib
import json
import platform
from pathlib import Path
from time import perf_counter

from .diagnostics import ENGINE_VERSION, diagnose


DATA = Path(__file__).resolve().parents[1] / "evaluation"


def input_cases():
    """모델 실험에는 이 함수로 가져온 입력만 사용한다."""
    for file in sorted((DATA / "inputs").glob("[0-9][0-9][0-9].json")):
        yield file.stem, file.read_bytes()


def evaluate() -> dict:
    started = perf_counter()
    truth_raw = (DATA / "truth.json").read_bytes()
    truth = json.loads(truth_raw)
    cases = []
    metrics = dict.fromkeys((
        "true_positive", "false_positive", "false_negative", "actual_positive", "actual_negative",
        "unknown", "expected_unknown", "excluded", "evidence_matches", "evidence_denominator",
        "exact_status_matches", "total",
    ), 0)
    seen = set()
    for case_id, raw in input_cases():
        seen.add(case_id)
        labels = truth["cases"][case_id]
        result = diagnose(raw)
        indexed = {r["check_id"]: r for r in result["results"]}
        if len(labels) != len(truth["check_order"]) or set(indexed) != set(truth["check_order"]):
            raise ValueError("평가 정답의 규칙 목록과 검사 결과가 일치하지 않습니다.")
        rows = []
        for key, label in zip(truth["check_order"], labels):
            expected, *ids = label.split()
            row = indexed[key]
            actual = row["status"]
            references = row["evidence_ids"]
            matched = set(ids) == set(references) and all(e in result["evidence"] for e in references)
            metrics["total"] += 1
            metrics["unknown"] += actual == "unknown"
            metrics["expected_unknown"] += expected == "unknown"
            metrics["excluded"] += expected == "not_applicable"
            metrics["actual_positive"] += expected == "fail"
            metrics["actual_negative"] += expected == "pass"
            metrics["true_positive"] += expected == "fail" and actual == "fail"
            metrics["false_positive"] += expected == "pass" and actual == "fail"
            metrics["false_negative"] += expected == "fail" and actual != "fail"
            metrics["exact_status_matches"] += actual == expected
            if ids:
                metrics["evidence_denominator"] += 1
                metrics["evidence_matches"] += matched
            rows.append({"check_id": key, "status": actual, "expected_status": expected,
                         "expected_ids": ids, "evidence_ids": references, "evidence_match": matched})
        encoded = json.dumps(result["results"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        cases.append({"case_id": case_id, "input_sha256": result["input_sha256"],
                      "rules_sha256": hashlib.sha256(encoded).hexdigest(), "rows": rows})
    if not seen or seen != set(truth["cases"]):
        raise ValueError("평가 입력 묶음이 정답표와 일치하지 않습니다.")
    return {**metrics, "cases": cases, "case_count": len(cases), "engine_version": ENGINE_VERSION,
            "source_kind": "synthetic_fixture", "model": "none", "runtime_os": platform.system(),
            "architecture": platform.machine(), "elapsed_seconds": perf_counter() - started,
            "truth_sha256": hashlib.sha256(truth_raw).hexdigest(),
            "scope": "독립 정답표와 대조한 합성 자료의 규칙 판정 및 근거 ID 집합"}
