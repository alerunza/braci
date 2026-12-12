# First experiments on Navi 10

Proposed protocol, pending review. [Inventory](../results/inventory/2026-12-12.md)
and [upstream evidence](sources.md) are the inputs. No local speed or quality
results exist yet. The initial question is whether selected reads of a large
embedding table can preserve Q4 quality at usable latency on this host.

## What fits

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

**First Q4 hypothesis.** Use file-backed mapping (`--load-mode mmap`) and
`--lazy-mode on` for the table in part 2. Linux can bring pages into memory
when touched, cache them and reclaim clean pages under pressure. Reading a
subset of rows leaves the stored values unchanged. Frequent misses could still
make generation slow. The historical cloud run disabled lazy loading.

If all of part 1 were resident in RAM, the two samples would leave **4.04–5.22 GiB**
before table pages, context, compute buffers, copies and any other growth.
This is a screening calculation. Even a sparse mixture of experts can touch
many different weights across tokens. Inspect the first shard's tensor types,
layer sizes and architecture metadata before predicting a working set.

## Sequence and decision points

1. **CPU control.** After approval, use the pinned llama.cpp revision and
   the official Qwen2.5-Coder 0.5B Q4_K_M file (491400064 bytes). Verify the
   SHA-256, load at 8192 tokens, one sequence, six threads, no GPU offload.
   Check for coherent output and a known-answer prompt. Record baseline memory
   and timing. This small control tests the pipeline only.
2. **Vulkan control.** Resolve the two missing header packages after review.
   Rebuild the same revision with Vulkan, list devices and verify the actual
   RADV selection. Repeat the CPU case in that binary, then offload the
   control fully. Check logs, VRAM and task outputs for fallback or errors.
   Keep the faster stable configuration for each workload. A small dense
   model cannot predict speed for the larger MoE.
3. **Q4 feasibility.** Before approving large downloads, inspect part 1 metadata
   and estimate CPU and GPU weights, lazy pages, cache, temporary and staging
   allocations separately at 8K. Use the runtime's sizing facilities if
   available. Start with a conservative placement and short prompt only after
   both budgets pass. Verify the table's lazy-read log, observed page faults,
   disk reads and latency. Skip forced full residency if unsafe.
4. **Tune one variable at a time.** Sweep offload in small steps within the
   measured budget. Then compare 4, 6 and 12 threads, batch sizes and expert
   placement separately. Keep Q4 if feasible. If it fails the memory or latency
   criteria, check backend coverage for Q3_K_XL first, then IQ3 or a smaller
   capable control. Repeat quality checks before accepting any tradeoff.
5. **Follow the evidence.** Only compare disks if reads affect performance
   and the secondary SSD can be used with permission. Keep identical file
   hashes and report filesystem/encryption differences. Consider generic
   QuarkStar Vulkan or isolated Strata HIP as separate comparisons. Increase
   context to 16K and beyond only after 8K is stable. Defer local API,
   tool calling and OpenCode integration.

Proposed initial guardrails, subject to review. Plan for at least 3 GiB
MemAvailable and 1 GiB spare on the main local Vulkan heap after estimated
peaks. For example, 6.49 GiB minus 1 GiB leaves 5.49 GiB for **all** new
allocations on that heap. Recheck immediately before each run. Skip a run if
peak allocations cannot be bounded credibly. Stop on shrinking margins, swap
growth, sustained paging stalls, driver errors or loss of desktop responsiveness.

## Build outline for later review

From the pinned source checkout, use distinct build trees with GNU Make.
These commands have not been executed. Capture actual compiler versions,
CMake cache, flags, binary version, help and device listing with each build.

```bash
cmake -S . -B build-cpu -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release \
  -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF \
  -DGGML_NATIVE=ON -DGGML_CPU=ON -DGGML_VULKAN=OFF -DGGML_HIP=OFF
cmake --build build-cpu --target llama-cli llama-bench -j 4
build-cpu/bin/llama-cli --help
build-cpu/bin/llama-bench --help
```

For the second build use `build-vulkan` and `-DGGML_VULKAN=ON`.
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
