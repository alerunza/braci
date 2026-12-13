"""Allocate a shared memory budget among byte-limited LRU expert caches."""

import argparse
from collections import OrderedDict
from dataclasses import asdict, dataclass
from fractions import Fraction
import json
from math import gcd


MIB = 1024**2
NANOSECONDS = 10**9
MAX_CAPACITIES = 8192
MAX_EXACT_TRANSITIONS = 250_000


@dataclass(frozen=True)
class Lookup:
    group: int
    experts: tuple[int, ...]
    overlap_ns: int = 0


@dataclass(frozen=True)
class Cost:
    bandwidth_bytes_per_second: int
    resize_ns_per_mib: int = 0
    resize_fixed_ns: int = 0

    def __post_init__(self):
        if self.bandwidth_bytes_per_second <= 0:
            raise ValueError("bandwidth must be positive")
        if min(self.resize_ns_per_mib, self.resize_fixed_ns) < 0:
            raise ValueError("resize costs must be nonnegative")

    def transfer_ns(self, size):
        return ceil_div(size * NANOSECONDS, self.bandwidth_bytes_per_second)

    def resize_ns(self, capacity, previous):
        delta = abs(capacity - previous)
        if delta == 0:
            return 0
        # Round once per group. Include both shrinking and growing.
        return self.resize_fixed_ns + ceil_div(delta * self.resize_ns_per_mib, MIB)


@dataclass
class Replay:
    hits: int = 0
    misses: int = 0
    transferred_bytes: int = 0
    hidden_ns: int = 0
    wait_ns: int = 0


def ceil_div(numerator, denominator):
    return (numerator + denominator - 1) // denominator


def replay_group(sizes, route, capacity, cost):
    cache = OrderedDict()
    resident_bytes = 0
    result = Replay()
    for lookup in route:
        # Decide all hits against the cache before this lookup's fills.
        misses = []
        for expert in lookup.experts:
            if expert in cache:
                cache.move_to_end(expert)
                result.hits += 1
            else:
                misses.append(expert)
        copied = 0
        for expert in misses:
            size = sizes[expert]
            copied += size
            if size > capacity:
                continue
            while resident_bytes + size > capacity:
                _, evicted_bytes = cache.popitem(last=False)
                resident_bytes -= evicted_bytes
            cache[expert] = size
            resident_bytes += size
        elapsed = cost.transfer_ns(copied)
        hidden = min(elapsed, lookup.overlap_ns)
        result.misses += len(misses)
        result.transferred_bytes += copied
        result.hidden_ns += hidden
        result.wait_ns += elapsed - hidden
    return result


def group_lookups(groups, lookups):
    routes = [[] for _ in groups]
    for lookup in lookups:
        if not 0 <= lookup.group < len(groups) or lookup.overlap_ns < 0:
            raise ValueError("invalid lookup group or overlap")
        if (not lookup.experts or len(set(lookup.experts)) != len(lookup.experts)
                or any(not 0 <= i < len(groups[lookup.group]) for i in lookup.experts)):
            raise ValueError("invalid or duplicate expert in lookup")
        routes[lookup.group].append(lookup)
    return routes


def capacities(sizes, budget, previous):
    # All resident byte sums are multiples of this grid. The previous
    # capacity can also minimize transition cost inside a grid interval.
    step = gcd(*sizes)
    upper = min(sum(sizes), budget)
    grid = range(0, upper + 1, step)
    if len(grid) > MAX_CAPACITIES:
        raise ValueError("capacity grid too large; use coarser byte units")
    return sorted(set(grid) | ({previous} if previous <= upper else set()))


def weighted_allocation(options, weights, budget):
    weight_sum = sum(weights)
    if not weight_sum:
        return [0] * len(options)
    return [
        max(cap for cap in choices if cap <= budget * weight // weight_sum)
        for choices, weight in zip(options, weights, strict=True)
    ]


def marginal_allocation(curves, budget):
    """Choose positive upgrades by avoided cost per additional byte."""
    capacities_now = [0] * len(curves)
    while budget:
        best = None
        for group, curve in enumerate(curves):
            current = capacities_now[group]
            for capacity, objective in curve.items():
                delta = capacity - current
                saving = curve[current] - objective
                if 0 < delta <= budget and saving > 0:
                    candidate = (Fraction(saving, delta), -group, -capacity)
                    if best is None or candidate > best:
                        best = candidate
        if best is None:
            break
        _, group, capacity = best
        group, capacity = -group, -capacity
        budget -= capacity - capacities_now[group]
        capacities_now[group] = capacity
    return capacities_now


def optimal_allocation(curves, budget):
    """Exact multiple-choice knapsack with dominance pruning."""
    frontier = {0: (0, ())}
    transitions = 0
    for curve in curves:
        transitions += len(frontier) * len(curve)
        if transitions > MAX_EXACT_TRANSITIONS:
            raise ValueError("exact solver limit exceeded; use a smaller case")
        candidates = {}
        for used, (total, path) in frontier.items():
            for capacity, objective in curve.items():
                new_used = used + capacity
                if new_used <= budget:
                    state = (total + objective, (*path, capacity))
                    if new_used not in candidates or state < candidates[new_used]:
                        candidates[new_used] = state
        frontier = {}
        best_cost = float("inf")
        for used, state in sorted(candidates.items()):
            if state[0] < best_cost:
                frontier[used] = state
                best_cost = state[0]
    _, (_, path) = min(frontier.items(), key=lambda item: (item[1][0], item[0]))
    return list(path)


def score(groups, routes, allocation, previous, cost):
    rows = [replay_group(sizes, route, capacity, cost)
            for sizes, route, capacity in zip(groups, routes, allocation, strict=True)]
    resize = sum(cost.resize_ns(c, p) for c, p in zip(allocation, previous, strict=True))
    totals = {field: sum(getattr(row, field) for row in rows) for field in Replay.__annotations__}
    return {
        **totals,
        "capacity_bytes": allocation,
        "reserved_bytes": sum(allocation),
        "resize_ns": resize,
        "objective_ns": totals["wait_ns"] + resize,
    }


def compare(groups, calibration, evaluation, budget, cost, *, previous=None, exact=False):
    if budget < 0 or any(not sizes or min(sizes) <= 0 for sizes in groups):
        raise ValueError("invalid budget or expert sizes")
    if previous is None:
        previous = [0] * len(groups)
    if len(previous) != len(groups) or any(
        not 0 <= p <= sum(sizes) for p, sizes in zip(previous, groups, strict=True)
    ):
        raise ValueError("invalid previous capacities")
    training = group_lookups(groups, calibration)
    held_out = group_lookups(groups, evaluation)
    choices = [capacities(sizes, budget, p) for sizes, p in zip(groups, previous, strict=True)]
    curves = [
        {cap: replay_group(sizes, route, cap, cost).wait_ns + cost.resize_ns(cap, p)
         for cap in options}
        for sizes, route, options, p in zip(groups, training, choices, previous, strict=True)
    ]
    policies = {
        "proportional": weighted_allocation(choices, list(map(sum, groups)), budget),
        "frequency": weighted_allocation(
            choices, [sum(len(lookup.experts) for lookup in route) for route in training], budget
        ),
        "marginal": marginal_allocation(curves, budget),
    }
    if exact:
        policies["optimal_calibration"] = optimal_allocation(curves, budget)
    reports = {}
    for name, allocation in policies.items():
        calibration_ns = sum(curve[cap] for curve, cap in zip(curves, allocation, strict=True))
        reports[name] = {
            "calibration_objective_ns": calibration_ns,
            "evaluation": score(groups, held_out, allocation, previous, cost),
        }
    if exact:
        optimum = reports["optimal_calibration"]["calibration_objective_ns"]
        for report in reports.values():
            report["calibration_gap_ns"] = report["calibration_objective_ns"] - optimum
    return reports


def synthetic_workload():
    groups = [(MIB, 2 * MIB, MIB), (2 * MIB, 2 * MIB, 2 * MIB)]
    calibration = [Lookup(0, (i,), 1_000_000) for i in (0, 0, 1, 0, 1, 0)]
    calibration += [Lookup(1, (i,)) for i in (1, 2, 1, 2, 1, 2)]
    evaluation = [Lookup(0, (0, 1), 1_000_000), Lookup(1, (2, 1))]
    evaluation += [Lookup(1, (i,)) for i in (2, 1, 0, 2, 1)]
    return groups, calibration, evaluation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget-mib", type=int, default=4)
    parser.add_argument("--bandwidth-bytes-per-second", type=int)
    parser.add_argument("--resize-ns-per-mib", type=int, default=0)
    parser.add_argument("--resize-fixed-ns", type=int, default=0)
    parser.add_argument("--previous-bytes", type=int, nargs="+")
    parser.add_argument("--exact", action="store_true", help="also solve imported small cases exactly")
    parser.add_argument("--mct1", nargs=2, metavar=("CALIBRATION", "EVALUATION"))
    parser.add_argument("--moe-sidecars", nargs=2, metavar=("CALIBRATION_JSONL", "EVALUATION_JSONL"))
    parser.add_argument("--split-manifest", help="verify distinct runs and prompt hashes for an MCT1 pair")
    args = parser.parse_args()
    try:
        if (args.moe_sidecars or args.split_manifest) and not args.mct1:
            raise ValueError("--moe-sidecars and --split-manifest require --mct1")
        if args.mct1:
            from lab.simulators.mct1 import read_mct1_pair

            if args.bandwidth_bytes_per_second is None:
                raise ValueError("MCT1 needs an explicit --bandwidth-bytes-per-second")
            if args.split_manifest:
                from lab.simulators.split import verify_split

                verify_split(args.split_manifest, *args.mct1)
            groups, training, held_out = read_mct1_pair(*args.mct1, sidecars=args.moe_sidecars)
            calibration = [Lookup(*row) for row in training]
            evaluation = [Lookup(*row) for row in held_out]
            source = "mct1_routing"
        else:
            groups, calibration, evaluation = synthetic_workload()
            source = "synthetic"
        bandwidth = args.bandwidth_bytes_per_second
        cost = Cost(NANOSECONDS if bandwidth is None else bandwidth,
                    args.resize_ns_per_mib, args.resize_fixed_ns)
        budget = args.budget_mib * MIB
        policies = compare(groups, calibration, evaluation, budget, cost,
                           previous=args.previous_bytes, exact=args.exact or not args.mct1)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps({"routing_source": source, "timing_source": "modeled",
                      "routing_sidecars_verified": args.moe_sidecars is not None,
                      "split_manifest_verified": args.split_manifest is not None,
                      "budget_bytes": budget, "cost": asdict(cost),
                      "previous_capacity_bytes": args.previous_bytes or [0] * len(groups),
                      "policies": policies}, indent=2))


if __name__ == "__main__":
    main()
