# braci

**Local AI on the hardware we already own.**

braci is a systems research project on local language-model inference.
We want useful chat and coding on existing computers without buying hardware
or depending on cloud inference. Our engineering goal is to release a small,
reusable software change that addresses a measured bottleneck and improves
on the best reproducible unmodified llama.cpp configuration we find.

The first case study uses a Ryzen 5 3600, a Radeon RX 5700 XT 8 GB and
32 GiB DDR4 on Omarchy. With Qwen2.5-Coder-0.5B-Instruct Q4_K_M, stock Vulkan
reached 362.55 tokens/s in a synthetic generation test against 85.20 on
six CPU threads. Both placements failed the same two code retrieval tasks.
These controls establish the measurement procedure. No original optimization
has been proposed for approval or validated.

**Current phase · 2A.** We inspected both Qwen4 Q4 weight directories.
A metadata-only Vulkan simulation favors eight requested GPU layers for
an initial fit check. Both Q4 files passed size and SHA-256 verification.
Startup still requires a fresh memory check. No local Qwen4 inference has run. The proposed research
target is a 20% gain in steady-state generation over tuned stock software,
subject to maintainer agreement and quality, resource and energy checks.

- [Research roadmap and decision criteria](docs/roadmap.md)
- [Phase 2A · Qwen4 memory budget and blockers](docs/phase-2a.md)
- [Related work and open comparisons](docs/related-work.md)
- [CPU and Vulkan comparison, limitations and raw data](docs/vulkan-baseline.md)
- [CPU results, reproduction steps and raw data guide](docs/cpu-baseline.md)
- [Sanitized host inventory](results/inventory/2026-12-12.md)
- [Measurement and validation protocol](docs/methodology.md)
- [Pinned sources and weight manifests](docs/sources.md)
- [Progress and unresolved questions](docs/progress.md)

Original project code is [MIT licensed](LICENSE). Third-party software and
models retain their own licenses.
