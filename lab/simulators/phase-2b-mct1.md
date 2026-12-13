# Phase 2B MCT1 replay

Source run `20261212T221143Z-qwen4-trace` is pinned to braci
`02ce3ec2336ab1be458e6fede320ef606a0f669d` and llama.cpp
`441c2309d1ba6f28b2d493b23e308e68211c081c`. Read the existing
[trace](https://github.com/alerunza/braci/blob/02ce3ec2336ab1be458e6fede320ef606a0f669d/results/raw/20261212T221143Z-qwen4-trace/routing.mct)
and [capture notes](https://github.com/alerunza/braci/blob/02ce3ec2336ab1be458e6fede320ef606a0f669d/docs/phase-2b.md#native-expert-trace).

The importer read all 2,344 bytes. The header describes 41 layers and
one allocation group on device 0 with block 39 and 256 available experts.
All 51 records are top-8 lookups. The 408 selections contain 76 distinct
expert IDs. Tensor strides total 2,301,952 bytes per expert and 562 MiB per
group. At a requested 256 MiB budget, a cold full-trace LRU replay used
116 slots and reproduced the native log's 332 hits, 76 misses and
166.84 MiB of payload. This checks this import and case only.

## Exploratory split

Omit the first lookup, which corresponds to the prompt's selected output
position. Use the next 32 lookups for calibration and the final 18 for
evaluation. Both start with an empty cache. This is a chronological split
of one request, with no independent evaluation workload. The cost model
assumes 1 GB/s, zero overlap and zero resize cost. The table reports
simulated counts and reservations. It contains no measured timing.

| Budget | Proportional / frequency reservation | Marginal / exact reservation | Evaluation hits / misses, all policies |
| ---: | ---: | ---: | ---: |
| 0 MiB | 0 slots | 0 slots | 0 / 144 |
| 32 MiB | 14 slots | 14 slots | 46 / 98 |
| 64 MiB | 29 slots | 29 slots | 100 / 44 |
| 128 MiB | 58 slots | 52 slots | 102 / 42 |
| 256 MiB | 116 slots | 52 slots | 102 / 42 |

With one group, proportional and frequency both give it the entire
budget before rounding. Marginal and the exact calibration solution
stop at the same plateau for these budgets. All calibration gaps were
zero. At the two largest budgets, the 52-slot result reserves 114.16 MiB
and all policies model 92.20 MiB of evaluation upload payload. Moving the
split to 25 or 40 calibration lookups changes the high-budget reservation
to 49 or 56 slots. The single-group size is sensitive to the split.

## Evidence needed for a multi-group comparison

- Capture host lookups for at least two distinct allocation groups on the
  same GPU. Multiple blocks can share a group. Verify the header's group
  membership and that records cover every group under comparison.
- Use separate calibration and evaluation requests at matched placement
  and layout. Cover repeated cold and warm runs, multiple prompts and
  lengths, and label prefill, decode, lookup order and batch boundaries.
  This block's 51 routed output positions provide little prefill coverage.
- Record actual group reservations, scales and allocator overhead, the
  available device budget, and hit and miss counts. Capture same-run
  sidecars for copy payload and timestamps plus observable host waits.
  Cross-queue overlap or GPU dependency wait requires additional evidence
  in a comparable timing domain. Record reallocation and warm-cache
  migration costs only if a future experiment changes quotas at runtime.

The model uses simplified byte-limited LRU and counts payload rather than
hardware traffic. The native trace changes placement and can change the
lookup path. Neither the split nor the replay establishes performance
or validates a multi-group policy.

## Reproduce offline

From the lab root, use the importer and solver directly because the CLI
pair mode requires separate capture files.

```bash
trace=$(mktemp)
git show 02ce3ec2336ab1be458e6fede320ef606a0f669d:results/raw/20261212T221143Z-qwen4-trace/routing.mct > "$trace"
printf '%s  %s\n' 56c0e0c878ef47833c8f21a0b8611d173502f4dc60ac762b6187c65d798e50f4 "$trace" | sha256sum -c
python3 -B - "$trace" <<'PYTHON'
import sys
from lab.simulators.mct1 import read_mct1
from lab.simulators.moe_cache import Cost, Lookup, MIB, compare, replay_group

trace = read_mct1(sys.argv[1])
groups = [group.expert_sizes() for group in trace.layout]
lookups = [Lookup(*row) for row in trace.lookups]
size = groups[0][0]
cost = Cost(10**9)
full = replay_group(groups[0], lookups, (256 * MIB // size) * size, cost)
print("Full trace:", full.hits, full.misses, full.transferred_bytes)
for budget in (0, 32, 64, 128, 256):
    policies = compare(groups, lookups[1:33], lookups[33:], budget * MIB, cost, exact=True)
    for name, result in policies.items():
        row = result["evaluation"]
        print(budget, name, row["reserved_bytes"] // size, row["hits"], row["misses"],
              row["transferred_bytes"], result["calibration_gap_ns"])
PYTHON
```
