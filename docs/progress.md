# Progress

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

Next, inspect first-shard Qwara Q4 metadata and estimate separate RAM and
VRAM requirements at 8K. Check the embedding table access path and staging
costs before requesting approval for any large download.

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
