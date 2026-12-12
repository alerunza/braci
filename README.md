# braci

**Local AI on the hardware we already own.**

braci investigates how to run useful chat and coding models locally with
existing software, no new hardware and no cloud inference dependency.

The first case study uses a Ryzen 5 3600, a Radeon RX 5700 XT 8 GB and
32 GiB DDR4 on Omarchy. The first CPU runs use Qwen2.5-Coder-0.5B-Instruct
Q4_K_M as a small control. GPU inference and larger models remain untested.

We will compare CPU and Vulkan with identical weights, measuring latency,
throughput, memory pressure and task correctness before changing precision.

- [CPU results, reproduction steps and raw data guide](docs/cpu-baseline.md)
- [Sanitized host inventory](results/inventory/2026-12-12.md)
- [Memory budget and experiment plan](docs/methodology.md)
- [Pinned sources and weight manifests](docs/sources.md)
- [Progress and unresolved questions](docs/progress.md)

Original project code is [MIT licensed](LICENSE). Third-party software and
models retain their own licenses.
