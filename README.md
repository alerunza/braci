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

**Phase 3 · Competitive baseline.** Selective tensor placement with stock
llama.cpp reached 19.82 decode tokens/s on the same short sequence
(12 requests across four loads). Two coding checks passed. The tool
selection returned the expected JSON object with extra whitespace,
failing the compact format requirement. Keep the original control for
that requirement.

**Phase 2B · First Qwen4 baseline.** Stock llama.cpp loaded the verified
UD-Q4_K_M model with an 8,192-token context and seven requested GPU layers.
Three launches returned 15/15 correct answers on short checks. Across nine
repetitions of a 36-token prompt with 50 output tokens, median generation
was 8.37 tokens/s. Full-context stability and quality remain open.
The proposed research target is a 20% gain over tuned stock software,
subject to maintainer agreement and quality, resource and energy checks.

- [Phase 3 · Stock reference, coding checks and expert traffic](docs/competitive.md)
- [Phase 2B · Measurements, failed load and native MoE trace](docs/phase-2b.md)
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
