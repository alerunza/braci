# braci

**Local AI on the hardware we already own.**

braci investigates how to run useful chat and coding models locally with
existing software, no new hardware and no cloud inference dependency.

Phase 0 covers hardware discovery and upstream review. The first case study
uses a Ryzen 5 3600, a Radeon RX 5700 XT 8 GB and 32 GiB DDR4 on Omarchy.
No local inference benchmarks have run yet.

We will compare CPU and Vulkan with identical weights, measuring latency,
throughput, memory pressure and task correctness before changing precision.

- [Sanitized host inventory](results/inventory/2026-12-12.md)
- [Memory budget and experiment plan](docs/methodology.md)
- [Pinned sources and weight manifests](docs/sources.md)
- [Progress and unresolved questions](docs/progress.md)

Original project code is [MIT licensed](LICENSE). Third-party software and
models retain their own licenses.
