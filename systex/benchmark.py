"""같은 입력 순서를 세 번 실행하고 실제 결과와 비용을 비교한다."""

import argparse
import json
import math
import os
import platform
import time
from pathlib import Path

from . import models
from .diagnostics import MAX_BYTES, diagnose
from .lab import run_lab


def compare_models(raw_snapshots, mode="equal_cases", seconds=180, *, include_lab=True,
                   protocol="all_checks", checkpoint=None):
    if protocol not in ("all_checks", "representative"):
        raise ValueError("등록된 모델 설명 범위를 선택하세요.")
    if mode not in ("equal_cases", "equal_time") or not 1 <= len(raw_snapshots) <= 32:
        raise ValueError("1~32개 스냅샷과 등록된 실험 조건을 선택하세요.")
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or not 1 <= seconds <= 3600:
        raise ValueError("모델별 시간 예산은 1~3600초입니다.")
    if not all(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES for raw in raw_snapshots):
        raise ValueError("입력 자료가 스냅샷 크기 제한을 벗어났습니다.")
    tasks = [("snapshot", raw) for raw in raw_snapshots]
    if include_lab:
        tasks += [(target, version) for target in ("parser", "policy") for version in ("v1", "v2")]
    signatures = {}
    output = {"mode": mode, "protocol": protocol, "session_policy": "one_model_per_arm", "tasks_per_arm": len(tasks), "seconds_per_arm": seconds if mode == "equal_time" else None,
              "platform": platform.system(), "architecture": platform.machine(),
              "annotations_scope": "annotations는 시작한 검사 행 수이며 생성 중·실패한 행도 포함합니다. 유효한 응답 수는 valid_responses입니다.",
              "lab_conditions": {"cases": 96, "seed": 42, "timeout": 8} if include_lab else None,
              "arms": [], "common_result_consistency": None}
    matched = []
    for model in ("none", "e2b", "e4b"):
        arm = {"model": model, "status": "running", "records": [], "rules_completed": 0,
               "tests_executed": 0, "completed_tasks": 0, "annotations": 0, "valid_responses": 0,
               "attempts": 0, "exact_evidence": 0, "matched_uncertainty": 0, "retries": 0,
               "energy_joules": None}
        output["arms"].append(arm)
        start = time.perf_counter()
        def publish():
            arm["elapsed_seconds"] = time.perf_counter() - start
            analyses = [record["analysis"] for record in arm["records"] if "analysis" in record]
            for field in ("valid_responses", "attempts", "exact_evidence", "matched_uncertainty", "retries"):
                arm[field] = sum(a["metrics"][field] for a in analyses)
            arm["annotations"] = sum(len(a["annotations"]) for a in analyses)
            output["common_result_consistency"] = {"matches": sum(matched), "compared": len(matched)}
            if checkpoint:
                checkpoint(output)
        publish()
        deadline = time.monotonic() + seconds if mode == "equal_time" else None
        with models.ModelBatch() as batch:
            for index, (kind, payload) in enumerate(tasks):
                if deadline is not None and time.monotonic() >= deadline:
                    arm["status"] = "budget_exhausted"
                    break
                if kind == "snapshot":
                    result = diagnose(payload)
                    arm["rules_completed"] += 1
                    record = {"kind": kind, "source_kind": result["snapshot"]["source_kind"],
                              "input_sha256": result["input_sha256"]}
                else:
                    budget = 8 if deadline is None else min(8, max(0.001, deadline - time.monotonic()))
                    result = run_lab(kind, payload, 42, 96, budget)
                    arm["tests_executed"] += result["executed"]
                    record = {"kind": "lab", "target": kind, "version": payload, "source_kind": "educational_model",
                              "input_sha256": result["input_corpus_sha256"], "executed": result["executed"],
                              "valid": result["valid"], "violations": result["violations"],
                              "unique_findings": result["unique_findings"], "lab_status": result["status"],
                              "findings": result["findings"], "worker_peak_rss_bytes": result.get("peak_rss_bytes")}
                arm["records"].append(record)
                if kind != "snapshot" and result["status"] != "completed":
                    arm["status"] = result["status"]
                    if result["status"] == "timeout" and deadline is not None and time.monotonic() >= deadline:
                        arm["status"] = "budget_exhausted"
                    break
                facts = models.observations(result)
                signature = models.hash_json(facts)
                record["facts_sha256"] = signature
                record["observations"] = facts
                if model == "none":
                    signatures[index] = signature
                elif index in signatures:
                    agrees = signatures[index] == signature
                    matched.append(agrees)
                    if not agrees:
                        arm.update(status="error", reason="같은 입력의 공통 엔진 결과가 달라 비교를 중단했습니다.")
                        break
                selected = result
                if protocol == "representative":
                    if kind == "snapshot":
                        family = result["snapshot"]["os_family"]
                        eligible = [r for r in result["results"] if r["applicable_os"] in ("both", family)]
                        chosen = eligible[index % len(eligible)]
                    else:
                        chosen = result["results"][0]
                    selected = {**result, "results": [chosen]}
                record["analysis_check_ids"] = [r["check_id"] for r in selected["results"]]
                publish()
                if model != "none":
                    def save_analysis(partial):
                        record["analysis"] = partial
                        publish()
                    analysis = models.analyze(selected, model, deadline=deadline, batch=batch, checkpoint=save_analysis)
                    save_analysis(analysis)
                    if analysis["status"] != "completed":
                        if (analysis.get("error_kind") == "timeout" and deadline is not None
                                and time.monotonic() >= deadline):
                            arm.update(status="budget_exhausted", reason=analysis["reason"])
                            break
                        if arm["status"] != "error":
                            arm.update(status=analysis["status"], reason=analysis["reason"])
                        # 리소스 자체가 없으면 나머지도 실행할 수 없다. 개별 응답 오류는 다음 기록과 독립적이다.
                        if analysis["status"] == "not_run":
                            break
                        continue
                arm["completed_tasks"] += 1
                publish()
        arm["elapsed_seconds"] = time.perf_counter() - start
        arm["app_peak_rss_bytes"] = models.peak_rss(os.getpid())
        arm["budget_exhausted"] = deadline is not None and time.monotonic() >= deadline
        if arm["status"] == "running":
            arm["status"] = "completed"
        if batch.owner is not None:
            arm["load_seconds"] = batch.owner["metrics"]["load_seconds"]
            arm["model_peak_rss_bytes"] = batch.owner["metrics"]["model_peak_rss_bytes"]
            arm["model_unloaded"] = batch.owner["model_unloaded"]
        measured = arm["status"] != "not_run" or arm["attempts"] or arm["completed_tasks"]
        arm["completed_tasks_per_second"] = (arm["completed_tasks"] / arm["elapsed_seconds"]
                                             if measured and arm["elapsed_seconds"] > 0 else None)
        for numerator, denominator, key in (("valid_responses", "attempts", "schema_valid_rate"),
                                            ("exact_evidence", "valid_responses", "evidence_exact_rate"),
                                            ("matched_uncertainty", "valid_responses", "uncertainty_match_rate")):
            arm[key] = arm[numerator] / arm[denominator] if arm[denominator] else None
        publish()
    output["common_result_consistency"] = {"matches": sum(matched), "compared": len(matched)}
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--mode", choices=("equal_time", "equal_cases"), default="equal_cases")
    parser.add_argument("--seconds", type=float, default=180)
    parser.add_argument("--protocol", choices=("all_checks", "representative"), default="all_checks")
    parser.add_argument("--snapshots-only", action="store_true")
    args = parser.parse_args()
    inputs = []
    for path in args.files:
        with path.open("rb") as f:
            inputs.append(f.read(MAX_BYTES + 1))
    print(json.dumps(compare_models(inputs, args.mode, args.seconds, include_lab=not args.snapshots_only, protocol=args.protocol),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
