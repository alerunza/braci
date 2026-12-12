# Phase 2B · First local Qwen4 Q4 inference

2026-12-12 UTC. Ryzen 5 3600, RX 5700 XT, 32 GiB DDR4, Linux
7.3.6-17-omarchy, RADV NAVI10. See [inventory](../results/inventory/2026-12-12.md),
[pinned weights and build](sources.md) and [Phase 2A estimates](phase-2a.md).
This is a stock feasibility baseline. No performance intervention was tested.

## Results

**Three separate direct-I/O launches, 15/15 exact answers.** The first
two tasks in each process checked arithmetic (42) and a three-function C
lookup (731). The final three requests repeated an exact sequence from
1 through 20. This is a short deterministic smoke test with three distinct
prompts. The sequence is predictable and does not establish reasoning,
coding, long-context or tool-use quality.

| Run and raw files (UTC) | Load s | Median prefill tok/s | Median decode tok/s | Median TTFT s |
| --- | ---: | ---: | ---: | ---: |
| [22:10:06](../results/raw/20261212T221006Z-qwen4-baseline/) | 29.67 | 15.99 | 8.41 | 2.252 |
| [22:13:21](../results/raw/20261212T221321Z-qwen4-baseline/) | 27.25 | 13.90 | 8.24 | 2.591 |
| [22:14:54](../results/raw/20261212T221454Z-qwen4-baseline/) | 27.03 | 13.91 | 8.51 | 2.589 |

Rates and TTFT use only the 36-input, 50-output sequence. The nine
requests share three model loads. Treat the observations as clustered.
The first two shorter checks are in the raw files. Their outputs are too
short for useful decode rate estimates.

| Metric | Median | Range | Sample |
| --- | ---: | ---: | --- |
| Model load, s | 27.25 | 27.03–29.67 | 3 processes |
| Prefill, tok/s | 14.48 | 13.52–16.38 | 9 requests |
| Decode, tok/s | 8.37 | 7.95–8.55 | 9 requests |
| TTFT after context setup, s | 2.487 | 2.198–2.663 | 9 requests |
| Request through EOG, s | 8.424 | 8.097–8.905 | 9 requests |
| Process peak RSS, GiB | 18.44 | 18.44–18.44 | 3 processes |
| Minimum system RAM available, GiB | 6.70 | 6.64–6.74 | 3 processes |
| Peak global VRAM, GiB | 5.31 | 5.18–5.31 | 3 processes |
| Peak DRM resident VRAM, GiB | 3.75 | 3.75–3.75 | 3 processes |
| Major faults | 184 | 167–215 | 3 processes |
| Minor faults | 6,979,683 | 6,979,642–6,979,683 | 3 processes |
| Whole NVMe reads, GiB | 23.22 | 23.20–23.45 | 3 processes |
| Sampled child reads, GiB | 23.20 | 23.20–23.22 | 3 processes |

Peak system swap stayed at its initial 4 KiB in all successful runs.
Maximum temperatures across baseline processes were CPU 56 °C, GPU edge
58 °C, junction 71 °C, GPU memory 58 °C and NVMe 39.85 °C. These readings
include the loading phase. The first arithmetic token took approximately
28.69–31.37 s including library initialization, load and first context setup.
The median decode rate is below the provisional 10 tok/s usability target.
The evidence supports short-run feasibility only.

## Configuration and stop conditions

The desktop initially had 25.57 GiB available RAM, zero swap used and
6.22 GiB of main Vulkan budget. The eight-layer candidate needed a proposed
6.4 GiB budget. We instead requested seven layers. This shifts about
0.60 GiB to RAM. For the estimated 18.21 GiB host and 3.74 GiB GPU plan,
we required 24 GiB available host RAM and 5.85 GiB on both the main Vulkan
heap and the global VRAM counter. This leaves over 1 GiB on each side
after the reserves and the Phase 2A two-copy staging allowance.

- The [guard](../scripts/run-qwen4.py) samples at approximately 100 ms.
  It stops the child below 3 GiB MemAvailable, below a 1 GiB device
  reserve, on swap growth, over 200 ms of system-wide full memory stalls
  in 20 sampling intervals, or after 240 seconds. The GPU check uses both
  global free VRAM and initial Vulkan budget minus global usage growth.
  This proxy cannot continuously query the child's actual Vulkan budget.
- Test cutoffs in °C are CPU Tctl 85, GPU edge 85, junction 100, memory
  95 and NVMe 70. These are experimental guard settings. Sampling may
  miss brief excursions. No system settings or global caches were changed.
- The [first load](../results/raw/20261212T220855Z-qwen4-baseline/)
  used load mode `none` immediately after file verification. At 14.42 s
  full memory stalls reached 202.742 ms over 20 intervals and system
  swap rose from 0 to 4 KiB in the same sample. The guard killed the
  child before inference. The final status records memory stalls. The
  process took 15.75 s including cleanup. Attribution of the swap page
  to a particular process is unknown.
- Subsequent runs used stock `LLAMA_LOAD_MODE_DIRECT_IO`. After each
  SHA-256 check the launcher advised the kernel that clean pages of
  that model file were no longer needed via `POSIX_FADV_DONTNEED`.
  These two changes aim to reduce simultaneous file cache and allocated
  weights. Their individual effects are unresolved. The launcher accepts
  up to the existing 4 KiB of system swap at entry and still aborts on
  any growth during the trial. Hashing and compilation precede monitoring.

The [C++ client](../scripts/qwen4-run.cpp) links the Phase 1B libraries
at llama.cpp `441c2309d1ba6f28b2d493b23e308e68211c081c`. Both files
opened with direct I/O at 4,096-byte alignment. Logs confirm lazy reads
and prefetch for the 10,986.57 MiB PLE mapping, 7/42 offload, 18,429.45
MiB CPU weights and 3,561.75 MiB Vulkan weights. Output and NextN slot
accounting follows the [placement analysis](phase-2a.md). The context
was **8,192 tokens configured**. Actual prompts used 26–62 tokens.
No full-context stress, long retrieval or sustained chat was tested.

Use six threads restricted to logical CPUs 0–5, one sequence, batch and
microbatch 64, host model buffers bypassed, repacking off, FP16 K/V,
Flash Attention off, no warmup or speculation. The baseline uses no MoE
cache. Each request creates a fresh context over the same loaded model.
We supplied explicit chat tokens with an empty closed thinking block,
greedy sampling (no random seed required) and a 128-token cap.
The logs show 219.64 MiB Vulkan compute and 5.59 MiB host compute,
versus 219.64 and 4.27 MiB in sizing. The 263.09 MiB context estimate
agrees with the logged KV, index and recurrent buffers.

## Native expert trace

[Separate diagnostic](../results/raw/20261212T221143Z-qwen4-trace/)
with a [native MCT1 file](../results/raw/20261212T221143Z-qwen4-trace/routing.mct).
Setting `LLAMA_MOE_CACHE_TRACE` requires an active [MoE cache](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-context.cpp#L608-L610)
with [eligible host experts](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1063-L1097).
We moved only block 39 routed weights to CPU, requested 256 MiB cache
(254.66 MiB logged) and set CPU miss share to zero. This changes placement
and tracing disables in-graph lookup. Exclude these timings from the baseline.

The [writer](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1482-L1518)
produced 2,344 bytes. We verified 51 lookups × 8 distinct IDs in range
per lookup, 408 selections, 76 unique experts overall. The runtime
reports 332 hits, 76 misses and 166.84 MiB uploaded. The final block
[crops the prompt to requested output positions](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L536-L560).
One prompt output and 50 generated tokens fed back through the model
explain the 51 records, including the step predicting end of generation.
The sequence was correct. This sample covers one block and one short task.
It cannot estimate whole-model locality or the performance of a cache policy.

## Reproduction and data definitions

Use the verified model directory, existing Phase 1B libraries, g++ 16.2.1
and Python 3.14.10. RADV and Mesa packages were 1:26.3.1-3. Run only on
this monitored host with the required counters. The launcher compiles a
temporary client and verifies both weight digests before each invocation.
Headless vulkaninfo warned about missing display and runtime directory
variables. It returned the heap counters successfully. The client saw a
single RX 5700 XT. No display surface was needed.

```bash
python3 -B scripts/run-qwen4.py baseline
python3 -B scripts/run-qwen4.py trace
python3 -B scripts/summarize-qwen4.py results/raw/20261212T*-qwen4-*
```

The first two commands each start one monitored load. Inspect each result
before repeating. The third reads existing records only. The initial
aborted buffered configuration is preserved as evidence and is not the
default reproduction path.

Each run directory contains the following files.

- `run.json` captures the exact input strings, hashes, client arguments,
  raw client messages, per-request results and process totals. The first
  failed run predates the explicit `load_mode` field. Its stderr confirms
  `none`. Client answer bytes are hex-encoded in the raw messages.
- `runtime.txt` contains llama.cpp stderr with normalized whitespace
  and local paths replaced. `routing.mct` exists only for the diagnostic.
- `samples.jsonl` contains system counters and sampled process values.
  Elapsed time is in ms. Frequencies are in kHz for CPUs and Hz for GPU.
  Temperature is in millidegrees Celsius, GPU-only power in microwatts.
  `full_us` is the cumulative Linux memory PSI full counter. System
  `nvme_sectors` counts 512-byte read sectors on nvme0n1. System totals
  include other applications. `read_bytes` is the child's sampled Linux
  I/O counter. Neither identifies a specific tensor. Hash checks precede
  both I/O measurement windows.
- `wait4` supplies maximum RSS, process CPU time, block input count and
  minor and major faults. DRM resident VRAM is the largest sampled
  per-client value. Global VRAM includes the desktop. Peak readings for
  different sensors need not coincide. No whole-system energy measurement.

Model load spans the library load call. Context initialization includes
batch and sampler creation. TTFT starts just before tokenization and ends
after the first greedy selection. Prefill times the prompt batch through
synchronization. Decode counts generated tokens after the first divided
by elapsed time from first to last non-EOG selection, including host
handling and synchronization. Request wall time includes the final
end-of-generation check. All use a monotonic clock. No server, network,
terminal rendering or subprocess startup is included in TTFT.
