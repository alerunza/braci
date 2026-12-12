# braci Profiler

The [runtime patch](../patches/0001-add-braci-profiler.patch) targets
llama.cpp `441c2309d1ba6f28b2d493b23e308e68211c081c`. The two JSONL
streams have separate event IDs. Use one process and one MoE cache context
per capture and give each execution its own directory and filename prefix.
Keep the native MCT1 file with its matching MoE sidecar.

## Current limitations

The MoE source passed a syntax check and the Vulkan recorder passed a
GPU-free test with mock queries. Full Vulkan compilation and validation
during real inference are pending. The profiler's runtime overhead has
yet to be measured.

## Capture controls

Set these variables only when a diagnostic execution is authorized.

```sh
export BRACI_PROFILE="$capture_dir/braci"
export LLAMA_MOE_CACHE_TRACE="$capture_dir/routing.mct1"
# Optional, adds dispatch markers to estimate marker interval coverage.
export BRACI_PROFILE_COMPUTE=1
```

With a cache-enabled inference configuration, the native MCT1 writer
captures the original ordered routing IDs on the host cache path.
As upstream documents in `docs/moe-cache.md`, the native routing flag
disables the in-graph cache lookup. Use a fresh filename for MCT1. The
JSONL sink also requires a fresh prefix and refuses to replace an
existing file. Unset the three variables for the timing control.
`GGML_VK_PERF_LOGGER` remains available for a separate diagnostic run.
It adds fence waits, so leave it off for this capture if preserving the
normal submission path matters.

| Stream or signal | Capture and interpretation |
| --- | --- |
| `braci.moe.jsonl` | Host cache lookups reuse the native planner's hit, fill and CPU miss counts. Requests count distinct experts per lookup. Logical planned upload bytes include expert scales. The MCT1 identity fields pair each lookup with the original routing record. |
| `braci.vk.jsonl` | Vulkan H2D cache bank fills and same-device D2D copies from cache banks are counted at command recording. H2D includes pinned and synchronous staging paths. Byte counts are Vulkan copy payload sizes. CPU memory writes, slot-map updates, routing readback copies and transfers outside these bank copy paths are outside coverage. |
| Transfer timestamps | Timestamp query pairs bracket recorded copies where the queue supports timestamps and the device enabled host query reset. Convert ticks through `timestampPeriod`. A duration is elapsed time between the markers. It can include pipeline effects. Timings unavailable due to capability, query pressure, query allocation or missing results still produce byte records. Wrapped or unordered pairs are excluded. [Vulkan timestamp queries](https://docs.vulkan.org/spec/latest/chapters/queries.html#queries-timestamps) |
| Host waits | The MoE stream times the required routing read and synchronization together. The Vulkan stream times the required synchronization on the cache staging fallback. These are host-side elapsed intervals on the execution path. They can include other queued work, staging, and diagnostic collection. GPU dependency stall time and attribution are unavailable in this patch. |
| Overlap | Optional dispatch markers allow intersection of copy and compute marker intervals within a single command buffer. The summary uses interval unions, shows coverage and omits the metric when the streams lack a common domain. Marker overlap describes those intervals, with hardware concurrency and cross-queue overlap left unmeasured. The capture uses separate domains across command buffers and queues. [Vulkan timestamp sample](https://docs.vulkan.org/samples/latest/samples/api/timestamp_queries/README.html) |

Vulkan query pools are lazy, reusable, and bounded to 64 pairs per command
buffer, with up to 16 optional compute pairs. Results are read without a
query wait at existing command-buffer completion and recycle points.
The patch adds no fences, submissions or waits. Diagnostic overhead
includes markers, result handling and buffered writes. Its size requires
a future trace-disabled and trace-enabled comparison on hardware.

## Trace contract

The UTF-8 JSON Lines header has `kind: "run"`, `version: 1`,
`run_id`, `source` (`measured` or `synthetic`) and, for the patched
runtime, `component` (`moe` or `vk`). The capture directory identifies
the execution. Each event has a unique nonnegative integer `id` within
its file. Fields may be extended. Times are integer nanoseconds in
half-open intervals. `host` refers to a monotonic CPU clock and
`gpu:cmd-N` refers to a single command buffer's timestamp origin.

| Event | Fields |
| --- | --- |
| `lookup` | `layer`, `path`, `requests`, `hits`, `misses`, `cpu_misses`, `upload_bytes`. Runtime events add `lookup` (zero-based MCT1 ordinal when `routing` is true), `routing` and `route_hash`. The fingerprint starts at `0xcbf29ce484222325`. For each ordered unsigned expert ID XOR then multiply by `0x100000001b3` modulo 2^64. |
| `copy` | `clock`, `queue`, `begin_ns`, `end_ns`, `duration_ns` (runtime), `bytes`, `direction` and `transfer`. |
| `copy_bytes` | `bytes`, `direction`, `reason`. The timing fields are absent. Count these bytes separately from timed coverage and once in total bytes. |
| `compute` | `clock`, `queue`, `begin_ns` and `end_ns`. A sampled dispatch marker pair. |
| `host_wait` | Host `clock`, `begin_ns`, `end_ns`, runtime `scope` and optional MoE `lookup` ordinal. |
| `coverage` | GPU `clock` and `dropped_compute` count for a command buffer with capped or unavailable optional dispatch markers. |

The reader also accepts the existing synthetic `gpu_dependency_gap`
event. The runtime patch emits no such event.

## Offline verification

```sh
python3 -B -m unittest discover -s lab/tests -v
python3 -B -m lab.profiling.trace "$capture_dir/braci.vk.jsonl" --summary
```

The [simulator](../simulators/README.md) can validate a sidecar for each
MCT1 capture with `--moe-sidecars`. Validation checks ordinal, layer,
distinct request count and ordered routing fingerprint. The simulated LRU
scores and modeled timing remain separate from observed data.

The native test compiles a small standalone program with Vulkan headers
and mocked Vulkan calls. It requires no GPU or Vulkan library link.

```sh
c++ -std=c++17 -Wall -Wextra -Werror \
  -I"$engine_worktree/ggml/src/ggml-vulkan" -isystem "$vulkan_headers" \
  lab/tests/test-profiler-native.cpp -o "$scratch/test-profiler-native"
env -u BRACI_PROFILE "$scratch/test-profiler-native"
BRACI_PROFILE="$scratch/test" "$scratch/test-profiler-native"
python3 -B -m lab.profiling.trace "$scratch/test.vk.jsonl" --summary
```
