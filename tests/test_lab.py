import copy
import multiprocessing
import unittest

from systex.lab import replay, run_lab


class LabTests(unittest.TestCase):
    def test_shared_corpus_observes_benign_mismatch_only_in_first_revision(self):
        for target in ("parser", "policy"):
            with self.subTest(target=target):
                first = run_lab(target, "v1", 42, 96, 8)
                second = run_lab(target, "v2", 42, 96, 8)
                self.assertEqual(first["status"], "completed")
                self.assertEqual(first["executed"], 96)
                self.assertEqual(first["input_corpus_sha256"], second["input_corpus_sha256"])
                self.assertGreater(first["expected_rejections"], 0)
                self.assertGreater(first["violations"], first["unique_findings"])
                self.assertEqual(second["violations"], 0)
                self.assertEqual(first["valid"] + first["expected_rejections"], 96)
                self.assertEqual(sum(first["methods"].values()), 96)
                for item in first["findings"]:
                    self.assertIn(item["evidence_id"], first["evidence"])
                    self.assertNotEqual(item["expected"], item["actual"])
                    self.assertEqual(item["reproduction"]["reproduced"], 2)
                    self.assertGreaterEqual(item["minimization"]["attempts"], 1)
                rerun = replay(first)
                self.assertEqual(rerun["status"], "completed")
                self.assertEqual(rerun["reproduced"], first["unique_findings"])
                corrupted = copy.deepcopy(first)
                corrupted["findings"][0]["original_input"] = {}
                with self.assertRaises(ValueError):
                    replay(corrupted)

    def test_invalid_arguments_never_become_execution_targets(self):
        for opts in [("http://localhost", "v1", 0, 2, 1), ("parser", "command", 0, 2, 1),
                     ("parser", "v1", 0, True, 1), ("parser", "v1", -1, 2, 1),
                     ("parser", "v1", 1, 2, float("nan")), ("policy", "v1", 1, 100000, 1)]:
            with self.subTest(opts=opts), self.assertRaises(ValueError):
                run_lab(*opts)

    def test_deadline_and_active_cancel_stop_only_owned_worker(self):
        prior_children = {p.pid for p in multiprocessing.active_children()}
        expired = run_lab("parser", "v1", 42, 2048, 0.001)
        self.assertEqual(expired["status"], "timeout")
        seen = []
        result = run_lab("policy", "v1", 42, 2048, 8, cancelled=lambda: bool(seen), progress=seen.append)
        self.assertEqual(result["status"], "cancelled")
        self.assertGreater(result["executed"], 0)
        self.assertLess(result["executed"], 2048)
        self.assertEqual(result["executed"], seen[-1]["executed"])
        self.assertEqual({p.pid for p in multiprocessing.active_children()}, prior_children)
