# Progress

## 2026-12-13 · Phase 3 competitive baseline

The [interactive log excerpt](../results/raw/20261213T110738Z-interactive/events.txt)
shows 1893 tokens at 8.24 tok/s, then 2048 at 8.18 tok/s on task 1476,
consistent with the configured output limit. The later cancellation was
task 4188 in prefill. The server was healthy with zero service memory
stalls and no OOM. Stopped the idle user unit before tuning.

[Results and reproduction](competitive.md) cover eight untraced loads
(96/104 exact requests), one separate trace and two blocked preflights.
All eight exact failures were JSON whitespace differences. The frozen
Allocator throughput reference is stock llama.cpp 441c2309d1ba, selective
41-layer placement, four threads on mask 0–11, batch 128/128, no MoE
cache. Median decode was 19.82 tok/s over 12 matched sequence requests.
Keep the seven-layer control for strict compact output. The 37-block
trace reproduced 515 hits, 14285 misses and 27919220736 uploaded bytes
in stock replay. The 128 MiB cache could not retain the working set.

Resumption used offline checks only. The original Phase 2B evidence
and runtime are unchanged. Phase 4 has not started.

## 2026-12-13 · Interactive server safety stop and recovery

At 10:28:22 UTC the session supervisor terminated llama-server after
system-wide full memory pressure exceeded 200 ms in 20 sample intervals
(about two seconds). The last response finished 32.15 seconds earlier
at 156 tokens. At shutdown the host had 6.50 GiB available RAM, 5.36 GiB
global VRAM used and unchanged swap usage of 4 KiB. No OOM kill, GPU
reset or server crash was recorded. Vulkan buffer size warnings belonged
to the previous process during its planned shutdown. The original
samples do not identify which workload caused the pressure spike.

Two recovery launches stopped before inference because system swap rose
from 4 to 24 KiB and then to 28 KiB. The latter had service swap blocked.
The first GGUF had 9.5 GiB cached after the second stop. For the next
launch the local helper used POSIX_FADV_DONTNEED on both weight files
before startup and on the first shard during loading only. No global
cache purge was performed. The successful load took 28.2 seconds. These
observations do not isolate the effect of the cache advice.

The interactive supervisor now accepts up to 28 KiB of pre-existing
system swap after a five-second stability check. The transient unit uses
`MemorySwapMax=0`. Any swap growth or new swap-out, low RAM or VRAM,
excessive pressure or temperature still triggers a stop. A bounded
diagnostic window records both service and system pressure on failure.
The chat retained 8192 context tokens and a 2048-token output default.
The same 156-token check passed again. No direct link to the new output
limit was observed. Long conversations remain unverified.

Private journal extracts, launcher snapshots, checksums and recovery
checks are under `~/ai/cache/braci/diagnostics/20261213T102822Z/`.
Keep these host-specific files outside version control. The Phase 2B
benchmark, its 4 KiB entry limit and all recorded results are unchanged.

## 2026-12-13 · Interactive chat generation limit

Reproduced the 128-token cutoff directly via `/v1/chat/completions`
without a client token limit. Changed only `-n 128` to `-n 2048` in
the external chat supervisor `~/ai/cache/braci/serve-2b.py` and ran
`systemctl --user restart braci-qwen4.service`. Compared process
arguments before and after restart. The 8192-token context, resource
guards and Phase 2B benchmark configuration remain unchanged.

On the same build and weights described below, both checks used the
Phase 2B sequence prompt with the upper bound changed from 20 to 55.
The first request stopped at 128 tokens (`length`). The second returned
the complete expected sequence in 156 tokens (`stop`). The slot reported
`n_predict=2048`. This checks the default limit and successful generation
beyond 128 tokens. Full-length output and long conversations remain untested.

## 2026-12-13 · Local interactive check before Phase 3

Rechecked both [Phase 2B](phase-2b.md) GGUF hashes. Built the missing
`llama-server` executable with `cmake --build ~/ai/engines/build-vulkan-441c2309d1ba -j 2 --target llama-server`.
The original llama.cpp, ggml, Vulkan and server implementation libraries
retained their SHA-256 hashes. The build omitted embedded assets, so
`--path` served the official llama-ui b13171 distribution locally
(archive SHA-256 `8525cdeb1f53da0e4169c08741d1681771071531cfc8381f3080fae7a045b03c`).

The transient user service `braci-qwen4.service` ran the session-local
`python3 -B -u ~/ai/cache/braci/serve-2b.py` supervisor. It reused the
Phase 2B preflight and resource stops, applying the 240 s timeout only
to startup. Server settings included `--offline --host 127.0.0.1 --port 8080
--cors-origins localhost --ui --metrics`, one 8192-token slot, seven
GPU layers, six threads on CPUs 0–5, direct I/O, lazy loading, F16 KV,
64-token batches and microbatches, greedy sampling and a 128-token
default output limit. Prompt caching and Flash Attention were disabled.

The embedded template added 13 system tokens even with reasoning off.
The first arithmetic response included unwanted reasoning text. A local
`--chat-template-file` copy skipped that added system block for text
chat with reasoning off and no tools. The two short prompts rendered
byte-for-byte as in `scripts/run-qwen4.py`. The chat API then returned
exactly `42` and `731`. Verified HTTP 200 for health, UI and entry scripts,
model listing and metrics, HTTP 403 for a foreign origin, and a single
loopback listener. Monitor revision `3bfa963` read live rates with
`python3 -B -m monitor.braci_monitor --port 8080 --card card1 --once`
from the separate monitor worktree. Stop with
`systemctl --user stop braci-qwen4.service`. These checks do not establish
long-chat stability or revise baseline throughput. Await user feedback
before Phase 3.

## 2026-12-12 · Phase 2B short-run baseline

Reverified both complete Q4 files with `bash scripts/fetch-qwen4.sh`.
Reproduced the Phase 2A sizing CSV with an exact diff and published
Phase 2A as `1c24940`. Kept the lab worktree separate.

[Phase 2B](phase-2b.md) records the exact versions, commands, run IDs,
raw counters, guard thresholds and timing definitions. With less GPU
budget than the proposed eight-layer threshold, selected seven layers.
The buffered load was aborted for memory stalls and swap growth. Three
subsequent stock direct-I/O launches at 8K capacity passed 15/15 short
checks without further swap growth. Median sequence decode reached
8.37 tok/s, below the provisional 10 tok/s target. The separate block 39
MCT1 diagnostic captured 51 lookups. Its output also matched exactly.

The headless Vulkan probe warned about unavailable display variables
but returned the required heap data. Verified guard conditions with
synthetic counter inputs and rejected malformed MCT1 records. No runtime
or hardware changes. Next, define a bounded Phase 3 stock tuning protocol
before varying placement. Keep cache trace runs separate from speed tests.

## 2026-12-12 · Phase 2A Q4 acquisition

Approved download at revision `987ba302abee8db97868336d394f06eb517776a1`.
Rechecked the [manifest](sources.md#weight-manifests) and Btrfs free space
(199,305,773,056 bytes). Ran `bash scripts/fetch-qwen4.sh` from 21:19:39
to 22:00:41 UTC using curl 8.23.0 and GNU sha256sum 9.12. Both [local
shards](phase-2a.md#verified-download) passed byte count and full SHA-256
checks. Python 3.14.10 independently rehashed the final files against the
revision-specific API and both prefixes against the directory inventory.
Total 35,184,587,040 bytes. No partial files remain.

At 22:01:10 UTC, `df -B1` showed 163,959,017,472 bytes available.
The [resource probes](phase-2a.md#reproduction) showed 26,998,848 KiB
MemAvailable, no swap in use and 6,727,950,336 bytes of main Vulkan budget
(6.27 GiB). This fell below the proposed 6.4 GiB GPU threshold. Recheck
both margins before any monitored load. No model execution or system changes.

## 2026-12-12 · Phase 2A graph sizing

Started at `4520166` with a clean tree. Rechecked the [Phase 2A probes](phase-2a.md#reproduction)
at 15:28 UTC. Available host memory was 21.78 GiB with no swap in use.
Main Vulkan budget was 6.42 GiB. The GGUF directory inventory reproduced
byte for byte. Verified stock llama.cpp at `441c2309d1ba6f28b2d493b23e308e68211c081c`.

- With Python 3.14.10 and g++ 16.2.1, linked an isolated diagnostic
  against the unchanged Phase 1B libraries. The initial link missed
  `ggml_backend_buft_name`. Explicitly linking `libggml-base` fixed it.
  The root cgroup had no memory.max file. No cgroup allowance was inferred.
- Ran `python3 -B scripts/size-qwen4.py` using sealed directory-only
  descriptors and stock no-allocation sizing. Expanded the initial three
  placements to nine plans including host buffer and repacking controls.
  Repeated the [final CSV](../results/inventory/2026-12-12-qwen4-sizing.csv)
  with an exact diff. All context totals matched 263.09375 MiB.
- [Eight requested GPU layers](phase-2a.md#graph-sizing-without-weights)
  balance host and device slack. The two-copy stress scenario leaves
  only 0.118 GiB above the host reserve before unmodeled growth.
  Require fresh headroom before any load. These are plans, not peaks.
- No complete model, inference, package installation, runtime modification
  or system changes. Await explicit acquisition approval, then verify both
  full hashes. Keep Phase 2B separate.

## 2026-12-12 · Related work during Phase 2A

Started at `845dfb2`. [The source audit](related-work.md) pins Betelgeuse,
BELLS, RDNA boosts, agentionai, PolyStrata and stock llama.cpp. Compared
benchmark drivers, reports, implementations, licenses and open or closed
upstream work. The reported 195.33 tokens/s came from speculative code
completion with legacy KV. Evidence on the RX 5700 XT includes Qwen4
HIP runs with different artifacts. No matching Qwara Q4 Vulkan run was
identified.

Used Git 2.56.1 (`git status -sb`, `git rev-parse HEAD`, `git grep`) and
Python 3.14.10 (`urllib.request`, `json`, `hashlib`) to inspect public
GitHub trees, selected raw files and issue data. Checked file paths, Git
blob identities for the selected fork sources, links and `git diff --check`.
See [review scope and reproduction](related-work.md#review-scope-and-reproduction).
The agentionai latest-release lookup returned HTTP 404. Used its pinned
branch tip. Public reports have not been independently reproduced here.

The Q4 directory shows three routed weight sizes. Stock splits expert
cache space by weight bytes. Whether a different split could reduce
exposed waits remains unmeasured. No engine changes, new builds, model
downloads or inference. Keep the [Phase 2A hold](phase-2a.md#next-decision)
and assess non-eager startup, staging and graph memory next.

## 2026-12-12 · Phase 2A in progress

Verified `main` and GitHub `main` at `3590aab` before work. Phase 1B is
published. The revised AGENTS.md was already modified locally. Preserved
the inventory and all CPU and Vulkan evidence without repeating those runs.

The [new roadmap](roadmap.md) distinguishes practical use from the proposed
research milestone. The control speedup belongs to stock Vulkan. We still
need a tuned large-model baseline, a measured bottleneck, a [prior-work
review](related-work.md) and an approved proposal before implementing a change.
The [evaluation protocol](methodology.md) covers held-out tasks, controls,
quality, energy, uncertainty, negative results and rollback.

- [Phase 2A evidence and reproduction](phase-2a.md) records bounded HTTP
  requests, the initial short read, the exact runtime revision, resource
  probes and placement calculations. [Both GGUF directories](../results/inventory/2026-12-12-qwen4-q4.json)
  reconcile to the manifest. The second file holds a single IQ4_NL table.
  Selected-row prefetch is already part of the pinned runtime.
- The snapshot gave 23.07 GiB available RAM and a 6.07 GiB main Vulkan
  budget. A populated first mapping could miss the proposed RAM reserve.
  Seven requested GPU layers are a sizing candidate only. Estimated 8K
  context data occupy 263.09 MiB before allocator and compute overhead.
- No complete weights, system changes, new builds, Qwen4 execution or
  original optimization. The stock sizing tool checks full file lengths.
- Reproduced the JSON byte for byte and independently recalculated the
  five placement rows. An initial exact row-count check overlooked 498
  padding rows. Verified that all 16 head ranges fit, following the upstream
  rule. Mock responses confirmed rejection of full responses, unexpected
  ranges and mismatched prefix hashes.

Next, review non-eager startup, staging and scratch allowances. Seek approval
before acquiring both shards for hash verification and sizing. Defer the
first inference until startup and execution fit with conservative margins.

## 2026-12-12 · Phase 1B

Started at `e207603`. The [Vulkan report](vulkan-baseline.md) links the raw
sessions, reproduction commands, tool versions, memory use and timing caveats.

- Verified two [header archives](sources.md#vulkan-build-inputs) and extracted
  their build files and licenses under `~/ai/cache`. Built llama.cpp separately
  under `~/ai/engines`. The original CPU tools retained their checksums.
  No system packages, driver settings or model files changed.
- Kept a preliminary CPU session with a long interruption. Repeated the
  six-thread CPU run and immediately tested Vulkan in the same build.
  Confirmed RADV layer placement, compute activity and zero swap use.
- Median synthetic generation increased from 85.20 to 362.55 tokens/s.
  Both placements passed arithmetic and isolated C lookup. Both failed
  retrieval in the 512- and 2048-token listings on every repeat.

The next question at the end of Phase 1B was whether Qwara Q4 could fit
at 8K with separate RAM and VRAM budgets.

## 2026-12-12 · Phase 1A

Started at `7da2c9f`. The maintainer approved the local CPU control and an
external workspace. The [experiment report](cpu-baseline.md) contains the
commands, effective versions, raw data, warnings, affinity correction and
interpretation. The [source notes](sources.md) explain the model size label.

- Verified the pinned llama.cpp checkout and Qwen control SHA-256. Built
  locally in `~/ai/engines` with the existing toolchain. Stored the GGUF
  in `~/ai/models` and local diagnostics and caches in `~/ai/cache`.
  No system packages, GPU settings or services changed.
- Recorded 54 CPU timing samples across six thread counts. Six threads led
  both prompt tests. Four gave the highest median generation rate. Keep
  six as the reference for a comparable Vulkan control.
- Arithmetic and the isolated C check passed. Both C retrieval prompts
  failed consistently, including after explicit batch affinity. Kept all
  preliminary runs. Phase 1A covered CPU inference only.

## 2026-12-12 · Phase 0

Started on a clean `main` at `b274cdddc1fb4c0eee759c793d2a2b0e58738084`.
Read AGENTS.md and verified the MIT license. Only repository documentation
and ignore rules changed. No sudo, system changes, installs, mounts, model
downloads, builds or benchmarks. Remote inspection used public documentation,
metadata and one 256-byte range request.

- [Host inventory, commands and package versions](../results/inventory/2026-12-12.md).
  Confirmed the expanded Btrfs size equals the decrypted mapping. The two
  NTFS drives remain unmounted. RAM channel population and configured MT/s
  were available through udev without dmidecode.
- [Reviewed revisions and artifact hashes](sources.md). The Q4 second shard
  holds a single IQ4_NL embedding table. Check actual lazy reads and page
  faults before considering a precision change.
- [Experiment order and memory criteria](methodology.md). CPU and Vulkan
  are the initial candidates. No package or build decision has been approved.
- Reviewed the repository for English documentation and made English a
  requirement for future files and commit messages in AGENTS.md.

### Limitations and recovery

- The sandbox hid DRM, KFD and the decrypted device. Its Btrfs query reported
  a missing device. Repeating the read-only probes on the host showed zero
  missing bytes. Detailed Btrfs chunk information remained restricted.
- Vulkan and HSA enumerated the correct GPU on the host. Vulkan development
  headers are missing. HIP tools and libraries were not found in the checked
  locations. No compute or model execution has been demonstrated.
- The Qwara file tree was inaccessible through the web reader and sandbox
  DNS blocked the model API. Direct read-only host requests to the public
  API and the pinned range URL succeeded. Release endpoints for ds4 and
  q36 returned 404, so the review uses source commits.

### Decision pending at the end of Phase 0

Review the CPU-only control first. It requires the pinned llama.cpp source,
a local build and one 491400064-byte Qwen control file. Check the build
and binary help before running. Seek separate approval for missing development
packages and large models. Leave HIP, alternate storage and system settings
unchanged. No local throughput estimates have been made.
