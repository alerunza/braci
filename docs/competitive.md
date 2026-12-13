# Phase 3 · Competitive baseline

## Stock reference for braci Allocator

**19.82 decode tokens/s** (18.37–20.03), 27.02 prefill tokens/s,
1.333 s to first token and 3.860 s per request. All 12 sequence checks
passed across four loads. The [frozen reference](../results/competitive/reference.json)
uses Qwen4 UD-Q4_K_M at 8192 configured tokens, one sequence, greedy
sampling, FP16 K/V, direct I/O, lazy loading, no host buffers or repacking,
no speculation, Flash Attention off and no MoE cache. Use `dense` with
`fourwide`, four threads for both phases, CPUs 0–11 allowed, 128/128
batch and microbatch, 41 requested layers and this CPU tensor override:

```text
blk\.([1-9]|[12][0-9]|3[0-7])\.ffn_.*_exps\.weight=CPU
```

Per-load medians were 19.90, 19.70, 19.80 and 19.86 tok/s. Six threads
at 128/128 reached 20.05 and 18.01 on the two matched loads. Twelve
threads at 64/64 ranged from 6.59 to 15.38. CPU affinity changed with
other settings between loads, so its independent effect is unresolved.
The four-thread choice favors repeatability. The 2.37× ratio to the
historical 8.37 tok/s control describes stock tuning on a short sequence.
It does not establish a general coding speedup or an original contribution.

### Coding checks

Three requests per row per arm. See the [control](../results/raw/20261213T112712Z-p3-base/),
[finalist](../results/raw/20261213T112238Z-p3-dense/) and [all groups](../results/competitive/summary.csv).
Times are medians. TTFT excludes context setup.

| Task | Input tokens | TTFT s, control → finalist | Wall s, control → finalist | Exact, control → finalist |
| --- | ---: | ---: | ---: | ---: |
| Fix a half-open interval | 154 | 6.14 → 2.75 | 6.87 → 3.07 | 3/3 → 3/3 |
| Find a backoff bug in a repository excerpt | 585 | 24.59 → 10.49 | 25.10 → 10.71 | 3/3 → 3/3 |
| Select one test with compact JSON | 124 | 5.75 → 2.47 | 8.15 → 3.71 | 3/3 → 0/3 |

**Keep the seven-layer control for strict compact JSON.** The finalist
added spaces (24 output tokens versus 19). Every parsed object matched,
but the exact formatting failure stands. No tool was executed. The
throughput reference does not pass the entire strict suite.

Across all completed loads, sampled peak RSS was 18.47 GiB, minimum
available RAM 5.59 GiB and peak global VRAM 5.75 GiB. System swap
remained at 28 KiB. CPU, GPU edge, junction, VRAM and NVMe peaked at
60.75, 56, 70, 54 and 37.85 °C. Two preflights blocked loading at
6.085 GiB of Vulkan budget (6.149 needed) and 23.966 GiB available RAM.
No claim about whole-system energy or full-context stability.

## What changed

The dominant lever was which weights reside on Vulkan. The original
seven-layer plan and the selective plan occupy **3561.75 and 3517.67 MiB**
of device model buffers respectively. The second keeps the routed
matrices of blocks 1–37 on CPU while moving most other work to Vulkan.
Block 0 remains on CPU. The output and the last two active expert blocks
remain on GPU. The reported 41/42 offload count includes special slots.
Stock graph reservation shows 917 → 138 prefill splits and 72 → 80
decode splits at batch 64. Counts alone do not measure stall time.

| Comparison | Median decode tok/s | Interpretation |
| --- | ---: | --- |
| Seven layers, six threads, 64/64 | 8.64 | Same-day control |
| Seven layers, four threads | 9.12 | Modest thread benefit |
| Seven layers, Flash Attention requested | 8.66 | K/V row fusion fell back at block 35 |
| Nine layers, routed blocks 33–34 on CPU | 8.16 | Static control for two cacheable blocks |
| Same, cache 128 / 256 MiB | 8.29 / 8.16 | Hit rates 74.12% / 83.00% |
| Same, 256 MiB, 50% CPU miss share | 8.54 | Overlapping ranges across three trials |
| Selective 41, six threads, 64/64 | 15.69 | Same CPU mask and batch as control, range 10.90–18.06 |

The [Flash Attention probe](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-context.cpp#L707-L719)
controls a separate K/V row path. The log shows the general flag enabled
and the specific fusion disabled. No all-GPU Flash Attention claim.
With seven layers, the single 154-token patch screen gave TTFT of
6.48 / 6.45 / 4.38 seconds for batch/microbatch 64/64, 128/64 and 128/128.

### Cache capacity on the selected placement

[Matched run](../results/raw/20261213T112441Z-p3-dense/), four threads,
128/128, three correct sequences per setting. The static plan reached
**19.86 tok/s**. A 128 MiB cache had just 65 slots across 37 blocks
and 296 selections per step. Uploading every miss cut throughput to
**6.20 tok/s**. The [separate MCT1 trace](../results/raw/20261213T112619Z-p3-dense/routing.mct)
covers 50 steps, 1850 block lookups and 14800 selections. The
[stock replay](../results/competitive/replay.csv) reproduces 515 hits
(3.48%), 14285 misses and 26625.84 MiB uploaded. Large prompt batches
bypass these counters. The untraced median post-first-token window
was 8.057 s, about 3.47 GB/s of expert payload including compute time.
A 95% CPU share after cache fill recovered **18.49 tok/s**. Only 24
blocks retained slots then, so hit rates have different denominators.
The 873.62 MiB recorded in that arm differs slightly from the replay
estimate. No simulated row substitutes for a measurement.

## Bandwidth and attribution

[Isolated checks](../results/raw/20261213T111627Z-transfers/) measured
38.30 / 37.34 GB/s of sequential read payload at four / six threads.
Synchronous pageable host-to-Vulkan copies delivered 6.31 GB/s for
2,301,952-byte chunks and 7.49 GB/s for 64 MiB (median of five measured runs
per case after warmup). The check validates a checksum and reads back the
last upload. These payload rates include software overhead. Neither a
DRAM controller PMU nor a GPU pcie_bw counter was available to attribute
bus traffic during inference. The reported 16 GT/s ×16 link is not a
throughput measurement.

For the two-block test, stock logs show 454.43 / 298.56 / 276.61 MiB
uploaded across 50 small-batch steps (128, 256, 256 with CPU share).
The smaller transfer volume did not translate into a consistent gain.
The [stock tuner](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/scripts/moe-cache-tune.py)
was used for trace replay. Its full server sweep starts at 10% of all
expert weights before applying the prediction cap, exceeding this
placement's safe spare VRAM. Replay covers recorded lookups only.
For the Phase 2B block 39 trace, 51 steps at 256 MiB give 166.84 MiB
in agreement with the native counter. No simulated speed is reported.

## Selection rules

Use the [Phase 2B](phase-2b.md) model, pinned stock engine and timing
definitions. Rank candidates by median decode rate on the exact sequence
(36 input, 50 generated tokens). Compare only correct, uncapped completions
without safety stops. Use a three-repeat minimum for a finalist's
coding checks. Prefer simpler placement within 3% unless coding latency
improves without a correctness regression. Keep task-specific TTFT and
decode separate. This is exploratory selection on one host. The short
sequence is a control for Allocator, not a held-out test of an optimization.

1. Screen physical threads and Flash Attention on seven layers. Check
   logical and physical batching with a Python patch. Contrast unrestricted
   SMT siblings with the six physical cores.
2. Hold the placement fixed while testing cache off, two sizes and a
   CPU share on misses. Check a more aggressive dense-layer placement
   if the fit and live budget permit. Keep routing diagnostics separate.
3. Recheck the leading configuration on a fresh load with exact Python
   repair and targeted test selection (JSON only, no command execution).
   Keep the same code checks on the control. Report failures.

Use fresh contexts over a shared model within each process. Vary order
within a load and retain all repetitions. A cap, missing response or
safety stop invalidates that candidate for promotion. Do not equate
requests within one process with independent model loads.

## Reproduction on the inventory host

Use the [Phase 2B](phase-2b.md) Vulkan build and verified GGUF shards.
Build the stock fit target once if missing. Run only one job at a time.
The sweep verifier hashes both shards once. Later invocations require the
same size, inode and modification time. Reverify after any change.

```bash
cmake --build ~/ai/engines/build-vulkan-441c2309d1ba -j 2 --target llama-fit-params
python3 -B scripts/competitive.py --verify
systemd-run --user --scope -q -p MemorySwapMax=0 bash scripts/transfer-check.sh
systemd-run --user --scope -q -p MemorySwapMax=0 python3 -B scripts/competitive.py \
  --cpus 0-11 dense fourwide/math fourwide/seq four/seq fourwide/fix fourwide/tool \
  fourwide/review four/seq fourwide/seq fourwide/tool fourwide/review fourwide/fix \
  fourwide/seq four/seq fourwide/review fourwide/fix fourwide/tool
```

Offline checks of the archived evidence require no model load.

```bash
python3 -B scripts/check-competitive.py results/raw/*-p3-*
python3 -B scripts/competitive-traffic.py results/raw/*qwen4-trace results/raw/20261213T112619Z-p3-dense
python3 -B scripts/competitive-reference.py
python3 -B scripts/competitive-report.py results/raw/*-p3-*
```

[Launcher](../scripts/competitive.py) profiles specify thread count for both
passes, batch, microbatch, requested Flash Attention, cache MiB and CPU
miss share. Each run's `run.json` includes the layout, ordered jobs and CPU
mask in `cli`, plus stock fit commands and outputs, input strings, generated
text and exact-match results. Reproduce another run by replacing the
arguments after `competitive.py` with `--cpus MASK LAYOUT JOBS...`. Add
`--trace` only for an instrumented run. The [client](../scripts/competitive.cpp)
uses the Phase 2B API directly, creates a new context per request and
splits longer prompts into batches. No server, sampling randomness,
model changes or modified engine code. The pinned checkout and shared
libraries were checked before the sweep.

The supervisor requires 24 GiB available RAM and at least 5.85 GiB on
both VRAM estimates, adding the positive change in the stock fit sum
relative to seven layers. It retains the 3/1 GiB RAM/VRAM reserves,
temperature and stall stops, 240 s timeout per load including requests,
and [interactive recovery](progress.md) swap rules. In particular,
the already occupied 28 KiB of system zram is allowed at entry, versus
4 KiB in the original benchmark. Service swap is forbidden, new system
swap activity stops the run. Only clean model pages are advised away
before loading and on shard one every 0.7 seconds during loading.

`client.txt` records model setup/load ms and per-request index, monotonic
start/end ns, prompt/output counts, EOG flag, initialization, prefill,
TTFT, decode and wall ms, then UTF-8 output in hex. `runtime.txt.gz`
is sanitized stock stderr. `samples.jsonl.gz` uses the Phase 2B units
with monotonic ns, cumulative swap-out pages and process major faults
(`faults`). The CSV report repeats process-wide sample extrema on each
row. Its accepted flag checks run completion, absence of tracing and
exact answers for that group. Sample count and cross-task validation
are separate selection requirements.
