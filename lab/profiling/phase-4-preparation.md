# Phase 4 preparation

Preliminary Phase 3 rates reported by the maintainer were approximately
19.80 tok/s for stock llama.cpp, 6.20 tok/s for the cache with GPU-only
miss handling, and 18.49 tok/s for predominantly CPU fallback. These
aggregates motivate separating placement, transfer and dispatch costs.
They do not identify which span dominates or establish matched controls.

## Vulkan patch review

- Query pools are lazy and per command buffer. Timestamp recording
  requires valid queue timestamp bits and enabled host query reset.
  Readback uses 64-bit results with availability and no query wait.
  Pool reuse depends on upstream completion and command buffer ownership
  at fence, timeline event and command pool cleanup sites. Verify the
  normal compute path and any separate transfer queue under validation.
  [Host query reset](https://docs.vulkan.org/refpages/latest/refpages/source/vkResetQueryPool.html)
  [Query result availability](https://docs.vulkan.org/refpages/latest/refpages/source/vkGetQueryPoolResults.html)
- Hold the combination of `GGML_VK_SERIALIZE_SUBMISSIONS` and an active
  separate transfer queue out of the initial hardware test. In the pinned
  synchronize path the serialized branch skips the trailing transfer
  timeline wait. A compute fence alone does not demonstrate completion
  when a transfer-only submission is pending. Reproduce or rule out
  this lifetime case under validation before interpreting those captures.
  The patch adds no queue waits to compensate for it.
- Timestamp stage pairs are markers. A write orders a prefix of earlier
  work and implementations may use a later stage. For this reason the
  intervals can include pipeline effects, command ordering and stalls.
  The patch uses command-buffer-local origins and drops unavailable or
  unordered pairs. Do not treat marker duration as isolated service
  time, marker intersection as proof of engine concurrency, or host
  elapsed time as GPU idle time. Audit that availability is checked
  before using any tick value in a future native revision.
  [Timestamp write semantics](https://docs.vulkan.org/refpages/latest/refpages/source/vkCmdWriteTimestamp.html)

The GPU-free test now covers discarded recordings, capped query pairs,
wrap, unavailability and byte-only fallback. It does not exercise driver
synchronization. The [hardware plan](validation-plan.md) names the pending
checks. The runtime patch and both existing builds were left unchanged.

## Stock behavior at the pinned revision

Tensor placement and runtime cache dispatch are separate knobs.
`--cpu-moe`, `--n-cpu-moe` and tensor overrides place weights on the host.
`--moe-cache-mib` caches eligible host weights on the device. It groups
layers by device and compatible tensor layout. It uses ClassLRU, with
recency within frequency classes, and allocates group capacity
proportionally on each device. [Stock cache implementation](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp)

`--moe-cache-cpu-share` applies to eligible host-lookup misses once the
cache group is full. A fixed-point carry tracks the requested share.
The planner chooses low recent-frequency misses for CPU work, subject
to per-token zero-slot availability. Other misses fill the device cache.
The graph merges CPU and device expert outputs. Large batches can bypass
the normal fill path and copy existing cache hits without evicting
decode entries. The in-graph path requires backend support and is
disabled by routing trace or CPU share. Its eligibility must be
confirmed on the selected backend.
[Argument definitions](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/common/arg.cpp#L2760-L2785)
[Lookup and merge](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1960-L2120)

The native tuner already replays ClassLRU with cache sizes and CPU shares
and fits an aggregate model for upload, CPU work, splitting and overlap.
Use those policies as controls. The braci prototype scores supplied
assignments for one lookup with explicit GPU compute, CPU compute,
upload, activation, merge and bounded overlap costs. It does not
replicate the stock planner or tuner. GPU fill may change future
residency, which the one-lookup estimate leaves outside its scope.
[Stock tuner](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/scripts/moe-cache-tune.py)

Before fitting a model, collect matched observations by group, phase
and batch, including resident GPU work, CPU expert work, host staging
and copy path, dependent GPU work and merge costs. Capture bytes,
placement and cache state. Keep overlap limits at zero when independence
or timing comparability is unavailable. Use the same fixed assignment
at calibration and validation when checking predicted cost against
observed latency. No timings have been fitted or inferred from the
preliminary rates.
