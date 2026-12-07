import json
import unittest
from pathlib import Path

from systex.diagnostics import MAX_BYTES, compare, diagnose
from systex.evaluation import evaluate


ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return (ROOT / "examples" / (name + ".json")).read_bytes()


def statuses(record):
    return {r["check_id"]: r["status"] for r in record["results"]}


class DiagnosisTests(unittest.TestCase):
    def test_normal_and_unsupported_versions(self):
        for os_family in ("linux", "windows"):
            normal = diagnose(fixture(os_family + "-normal"))
            self.assertEqual(normal["summary"]["pass"], 5)
            self.assertEqual(normal["summary"]["not_applicable"], 4)
            unsupported = diagnose(fixture(os_family + "-unsupported"))
            self.assertEqual(unsupported["summary"]["not_applicable"], 9)

    def test_missing_conflict_and_source_pointers(self):
        for family in ("linux", "windows"):
            for scenario in ("missing", "conflict"):
                record = diagnose(fixture(f"{family}-{scenario}"))
                unknown = [r for r in record["results"] if r["status"] == "unknown"]
                self.assertEqual(len(unknown), 1)
                self.assertTrue(unknown[0]["evidence_ids"])
                for key in unknown[0]["evidence_ids"]:
                    evidence = record["evidence"][key]
                    self.assertIn(evidence["pointer"].split("/")[1], {"facts", "gaps"})
                if scenario == "conflict":
                    values = {record["evidence"][k]["value"] for k in unknown[0]["evidence_ids"]}
                    self.assertEqual(values, {True, False})

    def test_strict_input_and_private_error(self):
        def reject(raw):
            with self.assertRaises(ValueError) as ctx:
                diagnose(raw)
            self.assertNotIn("sensitiveMarker", str(ctx.exception))
        for raw in (b" " * (MAX_BYTES + 1), b'{"a":1,"a":2}', b"\xff", b"NaN", b"[" * 1500 + b"]" * 1500):
            reject(raw)
        original = json.loads(fixture("linux-normal"))
        for mutation in ({"os_family": "sensitiveMarker"}, {"imported_at": "2020-01-01"}, {"token": "sensitiveMarker"}):
            reject(json.dumps({**original, **mutation}).encode())
        original["facts"][0]["value"] = 1
        reject(json.dumps(original).encode())
        original["facts"][0]["value"] = "sensitiveMarker"
        reject(json.dumps(original).encode())

    def test_unknown_version_and_partial_run(self):
        original = json.loads(fixture("linux-normal"))
        record = diagnose(fixture("linux-normal"), selected_checks=[])
        self.assertEqual(record["summary"]["not_run"], 5)
        original["os_version"] = None
        record = diagnose(json.dumps(original).encode())
        self.assertEqual(record["summary"]["unknown"], 5)
        self.assertEqual(record["summary"]["not_applicable"], 4)

    def test_timestamp_validation_and_scoped_fact(self):
        original = json.loads(fixture("linux-normal"))
        for bad in ("2026-06-31T10:00:00Z", "2026-05-01T10:00:00", "2026-06-14T10:00:00+13:99"):
            with self.assertRaises(ValueError):
                diagnose(json.dumps({**original, "created_at": bad}).encode())
        original["facts"][0]["field"] = "domain_firewall_enabled"
        with self.assertRaises(ValueError):
            diagnose(json.dumps(original).encode())

    def test_repeated_agreement_and_declared_gap(self):
        original = json.loads(fixture("linux-normal"))
        observation = original["facts"][0]
        original["facts"].append(observation)
        result = diagnose(json.dumps(original).encode())
        self.assertEqual(statuses(result)["CFG-01"], "pass")
        original["gaps"].append({"field": observation["field"], "reason": "ambiguous"})
        result = diagnose(json.dumps(original).encode())
        self.assertEqual(statuses(result)["CFG-01"], "unknown")

    def test_comparison_checks_identity_and_retains_evidence(self):
        a, b = (diagnose(fixture("linux-" + kind)) for kind in ("normal", "mismatch"))
        diff = compare(a, b)
        self.assertTrue(diff["comparable"])
        self.assertEqual(len(diff["changes"]), 1)
        self.assertTrue(diff["changes"][0]["before_evidence_ids"])
        self.assertTrue(diff["changes"][0]["after_evidence_ids"])
        self.assertFalse(compare(b, a)["comparable"])
        self.assertFalse(compare(a, diagnose(fixture("windows-normal")))["comparable"])
        original = json.loads(fixture("linux-mismatch"))
        original["asset_id"] = "asset-999"
        self.assertFalse(compare(a, diagnose(json.dumps(original).encode()))["comparable"])

    def test_independent_benchmark(self):
        metrics = evaluate()
        self.assertGreater(metrics["true_positive"], 0)
        self.assertGreater(metrics["unknown"], 0)
        self.assertGreater(metrics["excluded"], 0)
        self.assertEqual(metrics["false_positive"], 0)
        self.assertEqual(metrics["false_negative"], 0)
        self.assertEqual(metrics["exact_status_matches"], metrics["total"])
        self.assertEqual(metrics["evidence_matches"], metrics["evidence_denominator"])

if __name__ == "__main__":
    unittest.main()
