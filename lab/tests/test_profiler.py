import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from lab.profiling.trace import read_events, summarize, validate
from lab.simulators.mct1 import read_mct1_pair, route_hash
from test_simulator import mct1_bytes


def lines(*records):
    return [json.dumps(record) for record in records]


class TimingTest(unittest.TestCase):
    def setUp(self):
        self.header = {"kind": "run", "version": 1, "source": "synthetic", "run_id": "test"}
        self.copy = {"kind": "copy", "id": 0, "direction": "h2d", "bytes": 128,
                     "clock": "gpu:cmd-0", "queue": "compute", "transfer": "copy-0",
                     "begin_ns": 10, "end_ns": 30, "duration_ns": 20}
        self.compute = {"kind": "compute", "id": 1, "clock": "gpu:cmd-0", "queue": "compute",
                        "begin_ns": 5, "end_ns": 18}
        self.untimed = {"kind": "copy_bytes", "id": 2, "direction": "h2d", "bytes": 64,
                        "reason": "timestamps_unsupported"}

    def test_summary_unions_intervals_and_keeps_untimed_bytes(self):
        coverage = {"kind": "coverage", "id": 4, "clock": "gpu:cmd-0", "dropped_compute": 3}
        another_compute = {**self.compute, "id": 3, "begin_ns": 12, "end_ns": 20}
        report = summarize(*read_events(lines(self.header, self.copy, self.compute, self.untimed,
                                              another_compute, coverage)))
        self.assertEqual(report["copy_bytes"]["h2d"], 192)
        self.assertEqual(report["timed_copy_bytes"]["h2d"], 128)
        self.assertEqual(report["overlap"], {"marker_overlap_ns": 10, "comparable_copy_ns": 20, "domains": 1})
        self.assertEqual(report["dropped_compute_markers"], 3)
        self.assertEqual(report["source"], "synthetic")

    def test_different_clock_domains_have_no_overlap_measurement(self):
        other = {**self.compute, "clock": "gpu:cmd-1"}
        report = summarize(*read_events(lines(self.header, self.copy, other)))
        self.assertIsNone(report["overlap"])

    def test_reject_inconsistent_measured_duration_and_copy_metadata(self):
        with self.assertRaisesRegex(ValueError, "invalid duration"):
            validate(lines(self.header, {**self.copy, "duration_ns": 10}))
        with self.assertRaisesRegex(ValueError, "untimed copy"):
            validate(lines(self.header, {**self.untimed, "reason": ""}))


class SimulatorIntegrationTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        directory = Path(work.name)
        self.mct1 = [directory / f"{name}.mct1" for name in ("fit", "held")]
        self.sidecars = [directory / f"{name}.jsonl" for name in ("fit", "held")]
        self.records = [(0, [0, 1, 0, 1]), (1, [1, 2])]
        for mct, sidecar, (layer, ids) in zip(self.mct1, self.sidecars, self.records, strict=True):
            mct.write_bytes(mct1_bytes([(layer, ids)]))
            self.write_sidecar(sidecar, layer, ids)

    def write_sidecar(self, path, layer, ids, *, lookup=0):
        header = {"kind": "run", "version": 1, "source": "synthetic", "run_id": "test", "component": "moe"}
        row = {"kind": "lookup", "id": 1, "layer": layer, "path": "host", "requests": 2,
               "misses": 2, "hits": 0, "cpu_misses": 0, "upload_bytes": 16,
               "routing": True, "lookup": lookup, "route_hash": route_hash(ids)}
        path.write_text("\n".join(lines(header, row)) + "\n")

    def test_simulator_cli_verifies_native_trace_pair(self):
        command = [sys.executable, "-B", "-m", "lab.simulators.moe_cache",
                   "--mct1", *self.mct1, "--moe-sidecars", *self.sidecars,
                   "--bandwidth-bytes-per-second", "1000000000", "--exact"]
        result = json.loads(subprocess.check_output(command))
        self.assertTrue(result["routing_sidecars_verified"])
        self.assertEqual(result["timing_source"], "modeled")
        replay = result["policies"]["optimal_calibration"]["evaluation"]
        self.assertEqual((replay["misses"], replay["transferred_bytes"]), (2, 16))

    def test_reject_routing_mismatch_with_same_counts(self):
        self.write_sidecar(self.sidecars[0], 0, [1, 0, 1, 0])
        with self.assertRaisesRegex(ValueError, "differ at lookup 0"):
            read_mct1_pair(*self.mct1, sidecars=self.sidecars)

    def test_reject_incorrect_lookup_ordinal(self):
        layer, ids = self.records[0]
        self.write_sidecar(self.sidecars[0], layer, ids, lookup=1)
        with self.assertRaisesRegex(ValueError, "differ at lookup 0"):
            read_mct1_pair(*self.mct1, sidecars=self.sidecars)
