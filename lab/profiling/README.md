# MoE and Vulkan profiling

Source references are relative to the pinned llama.cpp revision
`441c2309d1ba6f28b2d493b23e308e68211c081c`.

| Signal | Existing source and proposed capture |
| --- | --- |
| Expert selection | `src/llama-graph.cpp:2522` builds top-k IDs. Reuse `LLAMA_MOE_CACHE_TRACE` and the MCT1 writer at `src/llama-moe-cache.cpp:1482–1517,1852–1859`. It records the lookup's layer, experts per token and ordered IDs. Use `scripts/moe-cache-tune.py:62` to read MCT1 offline. The flag disables in-graph lookup and only captures host lookups that reach the writer. It cannot provide an unchanged timing control or a complete routing census. |
| Cache hits and misses | Reuse the host planner's `n_hit`, `fills` and `cpu` counts at `src/llama-moe-cache.cpp:1860–1872,1921–1945`. Counters count distinct experts per lookup, while MCT1 preserves repeated selections. GPU in-graph counters are read at :1682–1684. Upstream documents that path for CUDA. Treat large-batch cache copy counters at :1771–1805 as tensor-view counts. Keep them separate from lookup counts. |
| Bytes transferred | Tag expert payload requests at `src/llama-moe-cache.cpp:1885–1928` and the large-batch callback at `src/llama-context.cpp:3272–3291`. Record copy-region sizes at Vulkan command recording, including the staging fallback at `ggml/src/ggml-vulkan/ggml-vulkan.cpp:15585–15640` and buffer helpers at `ggml-vulkan-buffers.cpp:530–600,759–775` in the same directory. Separate H2D, D2D, routing readback, scales and slot-map updates. A mapped CPU write may use no Vulkan copy command. Copy-region bytes represent payload, with physical PCIe traffic outside this measurement. |
| Transfer latency | Bracket recorded copy commands with timestamp queries on the queue doing the copy. Reuse Vulkan query pool lifetime and tick conversion conventions around `ggml-vulkan.cpp:16743,17153–17194`. Track CPU staging time and submit-to-completion separately when those boundaries can be measured. Preserve the synchronous fallback as a separate path. |
| GPU dependency wait | Correlate timeline semaphore signals and waits at `ggml-vulkan.cpp:7007–7042` with producer and consumer ranges. Capture the compute queue's last independent progress point and the start of dependent work. Attribute the gap to a transfer only if the dependency and queue conditions support it, and report it as an upper bound because it can include scheduling and barriers. Leave the attribution unavailable if those conditions cannot be established. `ggml_vk_synchronize` at :15776 measures CPU blocking around fences. |
| Copy and compute overlap | Record intervals with queue and device identity. Inspect actual queue selection at `ggml-vulkan.cpp:6027–6041`. Correlate only intervals in a common timestamp domain. Intersect the union of copy intervals with the union of compute intervals to avoid double counting, and report coverage over the copy interval union. This reports measured interval overlap. It cannot establish independent engine utilization. |

For a future capture, first use separate routing and diagnostic timing runs.
`GGML_VK_PERF_LOGGER` provides compute timing landmarks.
`GGML_VK_PERF_LOGGER_CONCURRENT` groups operations, and both modes wait for a
fence before reading queries. Use neither timing run as the throughput control.
Where cross-queue comparability is established, unwrap counter ticks using
each queue family's `timestampValidBits` and convert with `timestampPeriod`.
A queue with zero valid bits has no device timing. Keep unverified queue
domains separate. Only correlate CPU and GPU clocks after calibration with
reported uncertainty. For asynchronous profiling, drain queries at an
existing completion boundary and record overhead against a trace-disabled run.

## Trace contract

Keep upstream MCT1 unchanged for routing and use a UTF-8 JSON Lines sidecar
for cache counters and intervals. The first object has `kind: "run"`,
`version: 1`, a nonempty `run_id` and `source` of `synthetic` or
`measured`. Events have a unique nonnegative integer `id` within the run.
Fields may be extended. Omit a timing event if its interval is unavailable.

| Event kind | Required fields |
| --- | --- |
| `lookup` | `layer`, `path` (`host`, `in_graph`, or `large_batch`), `requests`, `hits`, `misses`, `cpu_misses`, `upload_bytes`. These count distinct requests and logical bytes planned for upload. Emit only for a lookup with those counters available. |
| `copy` | `clock`, `queue`, `begin_ns`, `end_ns`, `bytes`, `direction` (`h2d`, `d2d`, `d2h`), `transfer` correlation key. Multiple regions may carry the same key. |
| `compute` | `clock`, `queue`, `begin_ns`, `end_ns`. |
| `host_wait` | Host `clock`, `begin_ns`, `end_ns`. |
| `gpu_dependency_gap` | `clock`, `queue`, `begin_ns`, `end_ns`, `dependency` correlation key. For transfer dependencies use the corresponding `transfer` value. |

All time values are nonnegative integer nanoseconds relative to their
clock domain. Intervals are half-open. `host` denotes a monotonic CPU clock.
GPU domain names begin with `gpu:` and must identify an independently
comparable timeline within the run. Only compare intervals with an identical
clock label. Keep MCT1 and the sidecar under the same run ID only when captured
in the same execution. Separate captures cannot supply event-level joins.
