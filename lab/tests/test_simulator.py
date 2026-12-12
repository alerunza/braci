from itertools import product
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from lab.simulators.mct1 import read_mct1, read_mct1_pair
from lab.simulators.moe_cache import (
    MIB, Cost, Lookup, compare, marginal_allocation, optimal_allocation,
    replay_group, synthetic_workload,
)


class ReplayTest(unittest.TestCase):
    def test_lru_recency_and_group_separation(self):
        requests = [Lookup(i, (expert,)) for i, expert in
                    [(0, 0), (0, 1), (0, 0), (1, 0), (0, 2), (0, 0), (0, 1)]]
        policies = compare([(1, 1, 1), (1,)], requests, requests, 3,
                           Cost(10**9), previous=[2, 1])
        self.assertEqual(policies["proportional"]["evaluation"]["misses"], 5)

    def test_oversize_expert_preserves_residency(self):
        route = [Lookup(0, (i,)) for i in (0, 1, 0)]
        result = replay_group((2, 3), route, 2, Cost(10**9))
        self.assertEqual((result.hits, result.misses, result.transferred_bytes), (1, 2, 5))

    def test_hits_are_decided_before_fills_and_overlap_applies_once(self):
        route = [Lookup(0, (0,), 100), Lookup(0, (1, 0, 2), 3)]
        result = replay_group((2, 3, 4), route, 4, Cost(10**9))
        self.assertEqual((result.hits, result.misses, result.transferred_bytes), (1, 3, 9))
        self.assertEqual((result.hidden_ns, result.wait_ns), (5, 4))

    def test_fractional_transfer_time_rounds_up(self):
        result = replay_group((1,), [Lookup(0, (0,))], 0, Cost(3 * 10**9))
        self.assertEqual(result.wait_ns, 1)


class AllocationTest(unittest.TestCase):
    def test_policies_choose_distinct_capacities(self):
        result = compare(*synthetic_workload(), 4 * MIB, Cost(10**9), exact=True)
        for policy, expected in {
            "proportional": [1, 2], "frequency": [2, 2],
            "marginal": [0, 4], "optimal_calibration": [0, 4],
        }.items():
            self.assertEqual(result[policy]["evaluation"]["capacity_bytes"],
                             [n * MIB for n in expected])

    def test_overlap_changes_marginal_choice(self):
        route = [Lookup(0, (0,), 2)] * 4 + [Lookup(1, (0,))] * 2
        result = compare([(1,), (1,)], route, route, 1, Cost(10**9))
        self.assertEqual(result["marginal"]["evaluation"]["capacity_bytes"], [0, 1])

    def test_resize_cost_keeps_previous_allocation(self):
        route = [Lookup(1, (0,))] * 4
        free = compare([(MIB,), (MIB,)], route, route, MIB, Cost(10**9),
                       previous=[MIB, 0], exact=True)
        costly = compare([(MIB,), (MIB,)], route, route, MIB, Cost(10**9, 2 * MIB),
                         previous=[MIB, 0], exact=True)
        self.assertEqual(free["optimal_calibration"]["evaluation"]["capacity_bytes"], [0, MIB])
        for policy in ("marginal", "optimal_calibration"):
            self.assertEqual(costly[policy]["evaluation"]["capacity_bytes"], [MIB, 0])
        downsizing = compare([(MIB,)], [], [], 0, Cost(10**9, 100, 25),
                             previous=[MIB], exact=True)
        self.assertEqual(downsizing["optimal_calibration"]["evaluation"]["resize_ns"], 125)

    def test_marginal_can_cross_plateau_and_lose_to_optimum(self):
        curves = [{0: 10, 1: 10, 2: 3}, {0: 10, 3: 0}]
        self.assertEqual(marginal_allocation(curves, 3), [2, 0])
        self.assertEqual(optimal_allocation(curves, 3), [0, 3])

    def test_exact_matches_exhaustive_byte_grid(self):
        groups = [(1, 2), (2, 3)]
        routes = [[Lookup(0, (0,)), Lookup(0, (1,), 1)] * 3,
                  [Lookup(1, (1, 0), 2), Lookup(1, (0,))] * 2]
        past = [1, 4]
        cost = Cost(10**9, MIB, 1)
        for budget in range(9):
            objectives = [
                sum(replay_group(s, r, c, cost).wait_ns + cost.resize_ns(c, p)
                    for s, r, c, p in zip(groups, routes, caps, past, strict=True))
                for caps in product(range(4), range(6)) if sum(caps) <= budget
            ]
            result = compare(groups, sum(routes, []), [], budget, cost,
                             previous=past, exact=True)
            optimum = result["optimal_calibration"]["calibration_objective_ns"]
            self.assertEqual(optimum, min(objectives), budget)
            for row in result.values():
                self.assertGreaterEqual(row["calibration_objective_ns"], optimum)
                self.assertLessEqual(row["evaluation"]["reserved_bytes"], budget)

    def test_cold_held_out_replay_and_zero_budget(self):
        groups = [(1,)]
        training = [Lookup(0, (0,))] * 4
        held_out = [Lookup(0, (0,))] * 2
        for budget in (0, 1):
            result = compare(groups, training, held_out, budget, Cost(10**9), exact=True)
            self.assertEqual(result["optimal_calibration"]["evaluation"]["misses"], 2 - budget)

    def test_empty_and_invalid_inputs(self):
        result = compare([], [], [], 0, Cost(10**9), exact=True)
        self.assertEqual(result["optimal_calibration"]["evaluation"]["objective_ns"], 0)
        for lookup in [Lookup(1, (0,)), Lookup(0, (0, 0)), Lookup(0, (1,)), Lookup(0, (0,), -1)]:
            with self.assertRaises(ValueError):
                compare([(1,)], [lookup], [], 1, Cost(10**9))
        with self.assertRaisesRegex(ValueError, "grid too large"):
            compare([(1, 10_000)], [], [], 10_000, Cost(10**9))
        with self.assertRaisesRegex(ValueError, "exact solver limit"):
            optimal_allocation([{i: 500 - i for i in range(501)}] * 2, 500)


def mct1_bytes(records, tensor_size=8):
    header = struct.pack("<3I", 2, 2, 1)
    group = struct.pack("<5I2d3QIQ", 0, 3, 2, 0, 1, 1, 1, 48, 48, 16, 1, tensor_size)
    data = b"".join(struct.pack(f"<3i{len(ids)}i", layer, 2, len(ids), *ids)
                    for layer, ids in records)
    return b"MCT1" + header + group + data


class ImportTest(unittest.TestCase):
    def setUp(self):
        self.work = TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.calibration = Path(self.work.name) / "train.mct1"
        self.evaluation = Path(self.work.name) / "held-out.mct1"

    def test_import_uses_layer_identity_and_deduplicates_each_lookup(self):
        self.calibration.write_bytes(mct1_bytes([(0, [0, 1, 0, 1]), (1, [0, 1])]))
        self.evaluation.write_bytes(mct1_bytes([(1, [2, 0])]))
        sizes, calibration, evaluation = read_mct1_pair(self.calibration, self.evaluation)
        self.assertEqual(sizes, [(8,) * 6])
        self.assertEqual(calibration, [(0, (0, 1)), (0, (3, 4))])
        self.assertEqual(evaluation, [(0, (5, 3))])

    def test_reject_same_capture_and_layout_mismatch(self):
        self.calibration.write_bytes(mct1_bytes([(0, [0, 1])]))
        self.evaluation.write_bytes(mct1_bytes([(0, [0, 1])], tensor_size=9))
        with self.assertRaisesRegex(ValueError, "separate MCT1"):
            read_mct1_pair(self.calibration, self.calibration)
        with self.assertRaisesRegex(ValueError, "layouts differ"):
            read_mct1_pair(self.calibration, self.evaluation)

    def test_reject_truncation_empty_and_invalid_ids(self):
        for data, error in [
            (mct1_bytes([(0, [0, 1])])[:-1], "truncated"),
            (mct1_bytes([]), "no lookup"),
            (mct1_bytes([(0, [0, -1])]), "invalid expert"),
            (mct1_bytes([(0, [0])]), "invalid lookup"),
            (b"BAD!", "invalid MCT1 magic"),
        ]:
            with self.subTest(error=error):
                self.calibration.write_bytes(data)
                with self.assertRaisesRegex(ValueError, error):
                    read_mct1(self.calibration)
