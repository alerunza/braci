# Experimental method

The [roadmap](roadmap.md) separates local usability from the research
milestone. The [CPU](cpu-baseline.md) and [Vulkan](vulkan-baseline.md)
controls remain historical measurements. See the [Phase 2A analysis](phase-2a.md)
for sizing and the [Phase 2B trial](phase-2b.md) for the monitored load decision.

## Phase 0 screening estimates

| Resource | Phase 0 evidence | Implication |
| --- | --- | --- |
| RAM | 31.25 GiB OS-visible, 26.07–27.26 GiB available in two samples | Budget from fresh MemAvailable. zram compresses pages in RAM and costs CPU time |
| GPU | 6.72–7.04 GiB global headroom, 6.49 GiB main Vulkan heap budget at one instant | Leave room for the desktop, context state and work buffers. Check individual allocations too |
| NVMe | 199.03 GiB available, PCIe 3.0 ×2 | One Q4 copy leaves about 166.26 GiB before other writes. Random page faults may affect latency |
| Host transfers | PCIe 3.0 ×16 upstream, 256 MiB CPU-visible VRAM window | Compare a few fixed layer placements. Track transfers and fallback to host memory where observable |

Two populated 64-bit channels at 3000 MT/s imply a theoretical 48 GB/s
aggregate DDR peak (2 × 8 bytes × 3 billion transfers/s). Actual bandwidth
and cache reuse are unknown. Decode may saturate memory before all 12 threads
help. Prompt processing may favor more parallelism. Measure each separately.

| Qwara variant | Part 1 GiB | Total GiB including the shared 10.73 GiB table |
| --- | ---: | ---: |
| UD-Q4_K_M | 22.04 | 32.77 |
| UD-Q3_K_XL | 18.03 | 28.76 |
| UD-IQ3_S | 17.03 | 27.76 |
| UD-IQ3_XXS | 16.03 | 26.76 |

Full Q4 residency on the CPU exceeds the sampled available memory by
5.51–6.69 GiB before context or scratch space. A GPU copy can still need
host staging and mapped pages. Adding RAM and VRAM would hide these costs.

Phase 0 suggested lazy loading the shared table. Phase 2A confirmed that
selected-row prefetch is already implemented upstream. The size of part 1
still matters during startup. Check actual allocations before inference.

## From feasibility to a baseline

- Keep at least 3 GiB of available RAM and 1 GiB of main Vulkan heap budget
  as proposed reserves. Recheck both before each run. Skip a run if peak
  allocations cannot be bounded credibly. Stop on shrinking margins, swap
  growth, sustained paging stalls, driver errors or loss of responsiveness.
- Start at 8K with one sequence. Verify the exact artifacts, startup logs,
  placement, cache types, initial short answer and stability before tuning.
  Keep a lower-precision model or a different engine-specific weight layout
  in a separate comparison. Distinguish official and modified variants.
- Tune one variable at a time within a declared search budget. Consider
  GPU layers, expert placement, 4/6/12 threads, batching and KV placement.
  Verify support before testing Flash Attention, cache quantization or
  speculative decoding. Measure acceptance rates and net cost where relevant.
- Compare disks only if reads matter, with identical hashes and explicit
  approval for secondary storage. Leave backups untouched. Increase context
  beyond 8K only when stable. Defer localhost serving, tool calls and
  isolated coding-agent trials until the model passes basic checks.

## Build isolation

The [build script](../scripts/build-llama.sh) pins the checkout, compiler
options and targets. Keep the CMake cache and compile commands with the build
outside the repository. Record the compiler and binary versions, check the
installed help and list available devices before each experiment.

To reproduce the second build use `bash scripts/build-llama.sh vulkan`. This sets
`-DGGML_VULKAN=ON` and uses a separate build directory.
Check `llama-cli --list-devices` and the installed help before selecting
`--device none -ngl 0` or the Vulkan device. Set context explicitly with
`-c 8192`. Log effective settings, including any automatic fit adjustments.

## Measurement protocol

- Fix model revision, hashes, prompt bytes and template, seed, sampler,
  reasoning mode, output cap, batch, cache types, context, threads and offload.
  Keep automatic optimizations fixed or document changes. Compare 512 and
  2048 prompt tokens with 128 generated tokens first. Reserve room for the
  template and output. An 8192-token prompt plus output needs a larger context.
- Separate load time, prompt processing (prefill), token generation (decode),
  request-to-first-token and end-to-end wall time. Report benchmark depth
  separately from configured chat context. Use a timed streaming client for
  first-token latency once serving is available. Record unavailable metrics.
- Keep the initial run separate. Label cache state unknown unless verified.
  Hashing files can warm the cache. Use at least three warm repetitions where
  feasible, report median and range, and keep failures. Never drop global caches.
- Capture peak RSS, minimum MemAvailable, swap deltas, per-process disk reads
  and major faults, VRAM and GTT peaks, utilization, clocks, thermals and GPU
  power where readable. Record sample interval. GPU power cannot establish
  whole-system energy. Record background activity and allocation errors.
- Keep sanitized logs and JSONL rows keyed by run ID and timestamp, with exact
  command, versions, settings, counts, units, outcome and exclusion reasons.
  Use fixed chat, retrieval and unit-tested coding tasks. Report correctness
  alongside speed. Keep historical cloud observations separate. A provisional
  10 tokens/s decode target alone does not establish usability.

## Evaluating an original intervention

1. **Freeze the comparison.** Separate tuning prompts from held-out evaluation
   tasks before searching. Record the stock revision, default if safe,
   search space, trial budget, commands, selection rule and all exclusions.
   Freeze the best eligible stock setup for each workload. Compare applicable
   competing methods, the modified build and a disabled-feature control.
2. **Agree on a primary outcome.** Before evaluation, pin the same machine,
   weight hashes, quantization, workload, context of at least 8,192 tokens,
   generation policy and comparable cache state. Define timing boundaries
   and aggregation across tasks. The proposed decode criterion is
   `modified tokens/s ÷ tuned stock tokens/s ≥ 1.20`. A 20% latency reduction
   would instead require `modified time ÷ stock time ≤ 0.80`. Choose one
   outcome with the maintainer before testing. Keep secondary metrics visible.
3. **Set limits in advance.** Specify correctness and capability tolerances,
   task checks, numerical or logit comparisons where appropriate, memory
   and thermal limits, and allowed energy regression. Reject unstable,
   swapping or out-of-memory trials as successful configurations and retain
   the evidence. Use fresh coding tasks with unit tests and retrieval checks
   alongside synthetic diagnostics. The published C controls are known cases.
4. **Control variation.** Predeclare sample counts, stopping and exclusion
   rules, a suitable uncertainty interval and the decision rule. Interleave
   or randomize paired runs where feasible. Record load, clocks, power
   settings and temperatures. Report counts, median and range, separating
   run-to-run and workload variation. Increase final repetitions if the
   exploratory variance requires it. Measure profiler overhead separately.
5. **Account for the whole task.** Include policy work, initialization,
   transfers, synchronization and fallback in end-to-end timings. Integrate
   power over the same declared window and normalize joules by generated
   tokens or successful tasks. Report failures and sensor scope. GPU watts
   alone cannot establish whole-system energy parity. Mark unavailable
   energy comparisons as unknown.
6. **Keep the chain of evidence.** Link the approved proposal to the patch,
   upstream base, build, run IDs and decision. Include ablations, unfavorable
   workloads, regressions and rollbacks. Seek independent checks on another
   model or machine where feasible and limit claims to measured conditions.
