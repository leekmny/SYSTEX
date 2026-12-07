import copy
import hashlib
import io
from contextlib import contextmanager
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from systex import models
from systex.benchmark import compare_models
from scripts import model_prepare


RECORD = {
    "snapshot": {"snapshot_id": "private-fixture-name"},
    "results": [{"check_id": "LNX-01", "status": "unknown", "expected_value": True,
                 "reason": "private-instruction", "evidence_ids": ["E001", "E002"]}],
    "evidence": {
        "E001": {"kind": "fact", "field": "private-instruction", "value": True},
        "E002": {"kind": "fact", "value": False, "location": "private-path"},
    },
}


class ModelContractTests(unittest.TestCase):
    def test_facts_are_projected_without_raw_names_or_instructions(self):
        data = models.observations(RECORD)
        self.assertNotIn("private", json.dumps(data))
        self.assertEqual([row["value"] for row in data[0]["evidence"]], [True, False])
        self.assertEqual(data[0]["check_id"], "LNX-01")

    def test_valid_shape_and_out_of_scope_citations_scored_separately(self):
        item = models.observations(RECORD)[0]
        answer = {"check_id": "LNX-01", "evidence_ids": ["E999"], "explanation": "두 관측값이 상충합니다.",
                  "uncertainty": "insufficient"}
        judged = models.grade(answer, item)
        self.assertFalse(judged["evidence_exact"])
        self.assertFalse(judged["citations_verified"])
        self.assertTrue(judged["uncertainty_match"])
        answer["evidence_ids"] = ["E002", "E001"]
        self.assertTrue(models.grade(answer, item)["evidence_exact"])
        self.assertFalse(models.grade({**answer, "explanation": "E999에서 확인했습니다."}, item)["citations_verified"])
        for extra in [{"command": "x"}, {"check_id": "LNX-02"}, {"explanation": 1}, {"evidence_ids": ["E001"] * 2}]:
            with self.assertRaises(ValueError):
                models.grade({**answer, **extra}, item)

    def test_absent_pi_has_no_measurements_or_inference(self):
        record = copy.deepcopy(RECORD)
        with patch.object(models, "pi_device", return_value=None):
            for model in ("e2b", "e4b"):
                out = models.analyze(record, model)
                self.assertEqual(out["status"], "not_run")
                self.assertIsNone(out["metrics"]["inference_seconds"])
                self.assertIsNone(out["inference_device"])
        self.assertEqual(record, RECORD)
        with self.assertRaises(ValueError):
            models.analyze(record, "https://example.invalid")

    def test_digest_mismatch_blocks_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "model"
            f.write_bytes(b"GGUF")
            with self.assertRaises(ValueError):
                models.verify_file(f, {"size_bytes": 4, "sha256": "0" * 64})

    def test_preparation_writes_only_verified_bytes_and_reuses_existing(self):
        blob = b"fixture bytes"
        spec = {"filename": "fixture.gguf", "size_bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
                "revision": "abc", "repository": "test/fixture"}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(model_prepare.MODELS, {"fixture": spec}), \
                patch.object(model_prepare, "check_upstream"), \
                patch("urllib.request.urlopen", side_effect=[io.BytesIO(b"bad"), io.BytesIO(blob)]) as download:
            folder = Path(tmp)
            with self.assertRaises(ValueError):
                model_prepare.prepare(["fixture"], folder)
            self.assertEqual(list(folder.iterdir()), [])
            model_prepare.prepare(["fixture"], folder)
            self.assertEqual((folder / spec["filename"]).read_bytes(), blob)
            model_prepare.prepare(["fixture"], folder, verify_only=True)
            self.assertEqual(download.call_count, 2)

    def test_malformed_generation_retry_is_counted_and_foreign_citation_is_unverified(self):
        # 전송 경계만 대체한다. 실제 GGUF 실행으로 기록하는 경로에서는 호출하지 않는다.
        item = models.observations(RECORD)[0]
        record = {"metrics": {"attempts": 0, "retries": 0, "inference_seconds": None,
                              "valid_responses": 0, "exact_evidence": 0, "matched_uncertainty": 0}}
        replies = iter(["{", json.dumps({"check_id": "LNX-01", "evidence_ids": ["E999"],
                                         "explanation": "근거 부족", "uncertainty": "insufficient"})])
        routes = []
        def transport(route, end, body):
            routes.append(route)
            if route == "/apply-template":
                return {"prompt": "검사"}
            if route == "/tokenize":
                return {"tokens": [1, 2]}
            self.assertEqual(body["response_format"]["schema"], models.SHAPE)
            return {"choices": [{"message": {"content": next(replies)}}]}
        output = models.explain(transport, item, models.parameters(), time.monotonic() + 2, record)
        self.assertEqual(routes.count("/v1/chat/completions"), 2)
        self.assertEqual(record["metrics"]["valid_responses"], 1)
        self.assertEqual(record["metrics"]["retries"], 1)
        self.assertFalse(output["review"]["citations_verified"])

    def test_zero_measurements_are_displayed_as_unmeasured(self):
        with patch.object(models, "pi_device", return_value=None):
            raw = (Path(__file__).resolve().parents[1] / "examples/linux-normal.json").read_bytes()
            bench = compare_models([raw], include_lab=False)
        for arm in bench["arms"]:
            self.assertIsNone(arm["schema_valid_rate"])
            self.assertIsNone(arm["evidence_exact_rate"])
            self.assertIsNone(arm["uncertainty_match_rate"])

    def test_batch_holds_exactly_one_owned_process_until_arm_exit(self):
        events = []
        @contextmanager
        def session_fixture(model, config, end, run):
            events.append("load")
            run["inference_device"] = "unit-test"
            try:
                yield object()
            finally:
                events.append("unload")
        model_config = models.parameters()
        owner = {"model": "e2b", "manifest": {"parameters": model_config}}
        follow = {"model": "e2b", "manifest": {"parameters": model_config}}
        with patch.object(models, "session", session_fixture), models.ModelBatch() as batch:
            first = batch.attach("e2b", model_config, 0, owner)
            self.assertIs(first, batch.attach("e2b", model_config, 0, follow))
            with self.assertRaises(ValueError):
                batch.attach("e4b", model_config, 0, follow)
            self.assertEqual(events, ["load"])
        self.assertEqual(events, ["load", "unload"])

    def test_representative_projection_preserves_all_rules_and_saves_intermediate_state(self):
        raw = (Path(__file__).resolve().parents[1] / "examples/linux-normal.json").read_bytes()
        checkpoints = []
        with patch.object(models, "pi_device", return_value=None):
            run = compare_models([raw, raw], include_lab=False, protocol="representative",
                                 checkpoint=lambda r: checkpoints.append(copy.deepcopy(r)))
        before, after = run["arms"][0]["records"]
        self.assertEqual(len(before["observations"]), 9)
        self.assertEqual(before["analysis_check_ids"], ["CFG-01"])
        self.assertEqual(after["analysis_check_ids"], ["LNX-01"])
        self.assertTrue(any(c["arms"][-1]["status"] == "running" for c in checkpoints))
        self.assertEqual(checkpoints[-1]["arms"][-1]["status"], "not_run")

    def test_benchmark_keeps_same_inputs_and_marks_missing_arms(self):
        with patch.object(models, "pi_device", return_value=None):
            raw = (Path(__file__).resolve().parents[1] / "examples/linux-normal.json").read_bytes()
            for mode in ("equal_cases", "equal_time"):
                out = compare_models([raw], mode=mode, seconds=3)
                self.assertEqual([a["model"] for a in out["arms"]], ["none", "e2b", "e4b"])
                self.assertEqual(out["arms"][0]["rules_completed"], 1)
                self.assertEqual(out["arms"][1]["status"], "not_run")
                self.assertEqual(out["arms"][2]["status"], "not_run")

    def test_worker_failure_before_arm_deadline_preserves_cause(self):
        raw = (Path(__file__).resolve().parents[1] / "examples/linux-normal.json").read_bytes()
        for status in ("timeout", "error"):
            result = {"status": status, "input_corpus_sha256": "", "executed": 0, "valid": 0,
                      "violations": 0, "unique_findings": 0, "findings": []}
            with self.subTest(status=status), patch("systex.benchmark.run_lab", return_value=result), \
                    patch.object(models, "pi_device", return_value=None):
                arm = compare_models([raw], mode="equal_time", seconds=180)["arms"][0]
                self.assertFalse(arm["budget_exhausted"])
                self.assertEqual(arm["status"], status)

    def test_deadline_expiry_preserves_worker_error_but_labels_deadline_timeout(self):
        raw = (Path(__file__).resolve().parents[1] / "examples/linux-normal.json").read_bytes()
        for status,expected in (("timeout","budget_exhausted"), ("error","error")):
            clock = [100.0]
            def stopped_worker(*_):
                clock[0] += 2
                return {"status": status, "input_corpus_sha256": "", "executed": 0, "valid": 0,
                        "violations": 0, "unique_findings": 0, "findings": []}
            with self.subTest(status=status), patch("systex.benchmark.run_lab", stopped_worker), \
                    patch("time.monotonic", side_effect=lambda:clock[0]), patch.object(models,"pi_device",return_value=None):
                arm = compare_models([raw], mode="equal_time", seconds=1)["arms"][0]
                self.assertTrue(arm["budget_exhausted"])
                self.assertEqual(arm["status"], expected)

    def test_first_generation_timeout_counts_zero_throughput_and_preserves_pending_checkpoint(self):
        @contextmanager
        def timed_session(*_):
            def call(route, end, payload):
                if route == "/apply-template":
                    return {"prompt": "검사"}
                if route == "/tokenize":
                    return {"tokens": [1]}
                raise TimeoutError("시험용 전송 지연")
            yield call

        raw = (Path(__file__).resolve().parents[1] / "examples/linux-normal.json").read_bytes()
        checkpoints = []
        with patch.object(models, "session", timed_session), patch.object(models, "pi_device", return_value="test"):
            run = compare_models([raw], include_lab=False, protocol="representative",
                                 checkpoint=lambda state: checkpoints.append(copy.deepcopy(state)))
        arm = run["arms"][1]
        self.assertEqual(arm["status"], "error")
        self.assertEqual((arm["completed_tasks"], arm["valid_responses"], arm["attempts"], arm["annotations"]),
                         (0, 0, 1, 1))
        self.assertEqual(arm["completed_tasks_per_second"], 0)
        observed = []
        for checkpoint in checkpoints:
            if len(checkpoint["arms"]) < 2:
                continue
            for record in checkpoint["arms"][1]["records"]:
                for row in record.get("analysis", {}).get("annotations", []):
                    observed.extend(a["status"] for a in row["attempt_history"])
        self.assertIn("running", observed)
        self.assertEqual(observed[-1], "timeout")
        with patch.object(models, "pi_device", return_value=None):
            unavailable = compare_models([raw], include_lab=False)["arms"][1]
        self.assertIsNone(unavailable["completed_tasks_per_second"])
