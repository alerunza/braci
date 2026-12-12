# braci

**Local AI on the hardware we already own.**

braci investigates how to run useful chat and coding models locally with
existing software, no new hardware and no cloud inference dependency.

The first case study uses a Ryzen 5 3600, a Radeon RX 5700 XT 8 GB and
32 GiB DDR4 on Omarchy. With Qwen2.5-Coder-0.5B-Instruct Q4_K_M, Vulkan
reached 362.55 tokens/s in a synthetic generation test against 85.20 on
six CPU threads. Both placements failed the same two code retrieval tasks.
Larger models remain untested locally.

- [CPU and Vulkan comparison, limitations and raw data](docs/vulkan-baseline.md)
- [CPU results, reproduction steps and raw data guide](docs/cpu-baseline.md)
- [Sanitized host inventory](results/inventory/2026-12-12.md)
- [Memory budget and experiment plan](docs/methodology.md)
- [Pinned sources and weight manifests](docs/sources.md)
- [Progress and unresolved questions](docs/progress.md)

Original project code is [MIT licensed](LICENSE). Third-party software and
models retain their own licenses.
