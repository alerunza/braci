from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from lab.profiling.validation import compare_logits, paired_overhead
from lab.simulators.dispatch import ExpertCost, LookupCost, modeled_lookup_ns
from lab.simulators.split import verify_split
from test_simulator import mct1_bytes


class DispatchTest(unittest.TestCase):
    def test_overlap_requires_independent_work(self):
        miss = ExpertCost(cpu_ns=20, upload_ns=12, gpu_ns=5)
        self.assertEqual(modeled_lookup_ns([], [miss], LookupCost(upload_overlap_limit_ns=50)), 17)
        self.assertEqual(modeled_lookup_ns([], [miss], LookupCost(8, upload_overlap_limit_ns=50)), 17)
        self.assertEqual(modeled_lookup_ns([miss], [], LookupCost(8, cpu_gpu_overlap_limit_ns=50)), 20)

    def test_activation_and_join_can_change_the_preferred_assignment(self):
        miss = ExpertCost(8, 10, 4)
        serial = LookupCost()
        self.assertLess(modeled_lookup_ns([miss], [], serial), modeled_lookup_ns([], [miss], serial))
        parallel = LookupCost(9, upload_overlap_limit_ns=9, cpu_gpu_overlap_limit_ns=8,
                              cpu_activation_ns=3, merge_ns=4)
        self.assertEqual(modeled_lookup_ns([miss], [], parallel), 16)
        self.assertEqual(modeled_lookup_ns([], [miss], parallel), 14)

    def test_mixed_assignment_and_invalid_costs(self):
        a, b = ExpertCost(7, 0, 0), ExpertCost(0, 6, 2)
        self.assertEqual(modeled_lookup_ns([a], [b], LookupCost(3, 2, 4, 1, 2)), 15)
        with self.assertRaises(ValueError):
            ExpertCost(1, -1, 1)
        with self.assertRaises(ValueError):
            LookupCost(merge_ns=True)


class SplitTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        root = Path(work.name)
        self.fit, self.test, self.manifest = [root / name for name in ("fit.mct", "test.mct", "split.json")]
        self.fit.write_bytes(mct1_bytes([(0, [0, 1])]))
        self.test.write_bytes(mct1_bytes([(0, [1, 2])]))
        self.rows = {
            "version": 1,
            "calibration": self.entry(self.fit, "fit", b"fixture prompt A"),
            "validation": self.entry(self.test, "test", b"fixture prompt B"),
        }

    @staticmethod
    def entry(trace, run, prompt):
        return {"run_id": run, "prompts": [sha256(prompt).hexdigest()],
                "trace_sha256": sha256(trace.read_bytes()).hexdigest()}

    def write(self):
        self.manifest.write_text(json.dumps(self.rows), encoding="utf-8")

    def test_cli_verifies_a_disjoint_split(self):
        self.write()
        output = subprocess.check_output(
            [sys.executable, "-B", "-m", "lab.simulators.moe_cache",
             "--mct1", self.fit, self.test, "--split-manifest", self.manifest,
             "--bandwidth-bytes-per-second", "1000000000"], text=True
        )
        self.assertTrue(json.loads(output)["split_manifest_verified"])

    def test_rejects_leakage_and_changed_trace(self):
        for field in ("run_id", "prompts"):
            old = self.rows["validation"][field]
            self.rows["validation"][field] = self.rows["calibration"][field]
            self.write()
            with self.assertRaisesRegex(ValueError, "overlap"):
                verify_split(self.manifest, self.fit, self.test)
            self.rows["validation"][field] = old
        self.write()
        self.test.write_bytes(self.fit.read_bytes())
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify_split(self.manifest, self.fit, self.test)
        self.rows["validation"]["trace_sha256"] = self.rows["calibration"]["trace_sha256"]
        self.write()
        with self.assertRaisesRegex(ValueError, "overlap"):
            verify_split(self.manifest, self.fit, self.test)


class ValidationTest(unittest.TestCase):
    @staticmethod
    def row(vector, pos=0):
        return json.dumps({"request": "fixture", "position": pos, "logits": vector})

    def test_numeric_comparison_rejects_bad_alignment_and_argmax(self):
        reference = [self.row([2.0, 1.0])]
        self.assertEqual(compare_logits(reference, reference)["max_abs_error"], 0)
        self.assertAlmostEqual(compare_logits(reference, [self.row([2.0, 1.1])], abs_tol=0.11)
                               ["max_abs_error"], 0.1)
        for actual, reason in ((self.row([2.0, 1.1]), "exceeds"),
                               (self.row([1.0, 2.0]), "argmax"),
                               (self.row([2.0, float("nan")]), "nonfinite"),
                               (self.row([2.0, 1.0], pos=1), "position")):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                compare_logits(reference, [actual])

    def test_paired_overhead_uses_per_pair_ratios_and_checks_pair_count(self):
        data = [json.dumps({"pair": str(i), "off_ns": off, "on_ns": on})
                for i, (off, on) in enumerate(((100, 105), (200, 220), (400, 380)))]
        self.assertEqual(paired_overhead(data),
                         {"pairs": 3, "median_pct": 5, "min_pct": -5, "max_pct": 10})
        with self.assertRaisesRegex(ValueError, "three"):
            paired_overhead(data[:2])
        with self.assertRaisesRegex(ValueError, "unique"):
            paired_overhead([*data, data[0]])
