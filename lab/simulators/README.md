# braci Simulator

Run from the root of the lab worktree with Python:

```sh
python3 -B -m lab.simulators.moe_cache --budget-mib 4
python3 -B -m unittest discover -s lab/tests -v
```

The built-in workload is synthetic. The CLI reports modeled costs and
avoids throughput estimates. Both calibration and evaluation start cold.
All policies use the same lookup stream, cache semantics and cost model.

## Allocation problem

A group shares an LRU cache across its experts. Expert e in group g occupies
s(g,e) positive bytes. Choose one capacity c(g) per group from an admissible
set, subject to the sum of c(g) being at most the device budget B. The set
uses integer multiples of the greatest common divisor of that group's
expert sizes up to its full footprint and B. It also includes the previous
capacity if it fits. This discretization defines the feasible choices
for all policies and the exact solver.

Each lookup contains distinct expert keys. Determine hits before admitting
misses. Touch the hits, then admit eligible misses in input order and evict
least recently used experts as needed. An expert larger than its quota
still incurs a transfer and leaves resident entries untouched. The quota
models persistent cache space. Temporary buffers used to serve misses
are outside this budget.

For each lookup, D is the sum of missing expert bytes, T is the rounded-up
duration D divided by assumed transfer bandwidth, and O is the supplied
independent compute window. The exposed wait is max(0, T minus O). The
compute window applies once to all transfers for the lookup. The model
treats those transfers as serial and performs no overlap across lookups.

Minimize the sum of exposed waits and one resize charge per changed group.
The resize charge combines a fixed cost and a cost proportional to the
absolute difference from the previous byte quota. Set previous capacities
with `--previous-bytes` in group order. Resize cost models a single
transition. Both replay sequences still start with an empty cache and
the model does not simulate migration or warm-state retention.

## Policies

| Policy | Capacity choice on calibration |
| --- | --- |
| Proportional | Divide the budget by full expert footprint shares, then round each quota down. This matches the proportional principle in stock llama.cpp. |
| Frequency | Divide the budget by shares of distinct expert requests across lookups, then round each quota down. |
| Marginal | Repeatedly buy the feasible capacity increase with the highest positive objective reduction per MiB. Consider larger increases so the heuristic can cross plateaus. |
| Exact | Solve the discrete multiple-choice knapsack with dominance pruning. This gives the calibration minimum within the admissible capacities. |

The proportional and frequency policies can leave spare capacity after
rounding. The marginal policy uses calibration wait and resize cost, and
its choices can be suboptimal. Each report shows its absolute calibration
gap when the exact solver runs. Held-out scores are reported independently.
The exact search has a transition limit. The admissible capacity grid
also has a size limit to bound replay work.

## Import Qwen4 routing

Pass two distinct MCT1 captures from the pinned llama.cpp version:

```sh
python3 -B -m lab.simulators.moe_cache --budget-mib 4 \
  --mct1 "$calibration_trace" "$evaluation_trace" \
  --bandwidth-bytes-per-second "$assumed_bandwidth"
```

The reader follows the pinned upstream format. It preserves lookup
boundaries and layer identity, and deduplicates selected IDs within each
lookup. Both captures must have matching layouts and one device. For
small imports, add `--exact` to compute calibration gaps. MCT1 supplies
routing and tensor sizes. Bandwidth is an explicit modeling input.
Imported lookups default to zero overlap because MCT1 has no timestamps.
The Python `Lookup` type accepts a per-lookup overlap window for future
timing inputs. The experimental input path has been tested with
synthetically generated MCT1 bytes.

Optionally pass `--moe-sidecars "$calibration_jsonl" "$evaluation_jsonl"`
with `--mct1` to validate the lookup counts, layer identities, ordinals and
ordered routing fingerprints. See the [profiler contract](../profiling/README.md).
The simulator still reports modeled timing and uses zero overlap on MCT1
imports. Observed marker intervals are diagnostic data and do not supply
independent compute windows for a different allocation.

The model omits stock eviction, alignment, allocator overhead, minimum
top-k capacity, CPU fallback, and queue and transfer contention.
Upstream `scripts/moe-cache-tune.py` already replays MCT1 with its own
stock-oriented cache model. The lab compares allocation policies against
one shared simplified model.

## Phase 4 dispatch and trace separation

`lab.simulators.dispatch` scores preassigned CPU and GPU misses for one
lookup. Costs are input nanoseconds. It bounds hidden uploads by work on
resident GPU experts and bounds CPU/GPU overlap separately. Activation
and merge costs are explicit. Tests use synthetic inputs exclusively.
The estimator has no cache mutation or policy search.

For Phase 4 experiments, freeze capture files and the prompt split before
fitting. Pass `--split-manifest split.json` with `--mct1 CALIBRATION VALIDATION`.
A version 1 manifest contains `version: 1` and entries `calibration`
and `validation`. Each entry has a `run_id`, a `trace_sha256` for the
MCT1 file, and a `prompts` array of SHA-256 digests of the exact rendered
prompt bytes. Log those digests at capture time. The checker verifies
both trace hashes and rejects shared runs, identical trace content and
shared prompts. It cannot independently verify prompt hashes against
MCT1. Keep paraphrases or prompts from the same template family in one
partition when designing the split. Fit coefficients, select candidates
and set acceptance criteria using calibration only. Use validation once
for the frozen choices and retain all outcomes.
