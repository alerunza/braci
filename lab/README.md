# braci lab

This branch contains two experimental tools for studying MoE expert cache
allocation with a pinned llama.cpp runtime.

- [braci Simulator](simulators/README.md) compares allocation policies
  under a byte budget and provides an exact reference for small cases.
- [braci Profiler](profiling/README.md) adds opt-in cache counters,
  Vulkan copy markers and host wait scopes alongside native MCT1 routing.
- [Runtime patch and license](patches/README.md) identify the exact upstream
  revision and document the attribution.

Run lightweight offline checks from the repository root.

```sh
python3 -B -m unittest discover -s lab/tests -v
python3 -B -m lab.profiling.trace lab/profiling/synthetic.jsonl
python3 -B -m lab.simulators.moe_cache --budget-mib 4
```

The [Phase 2B MCT1 replay](simulators/phase-2b-mct1.md) checks the importer
against real routing from one block. Policy results use modeled costs.

The profiler passed offline Python tests, a GPU-free C++ test with mock
Vulkan queries and a syntax check of the MoE source. See the [post-Phase 3
validation plan](profiling/validation-plan.md) for the pending Vulkan build
and real inference checks. Profiler overhead remains unmeasured.

The [Phase 4 preparation](profiling/phase-4-preparation.md) records the
Vulkan review, stock fallback behavior and evidence needed to compare
dispatch costs. Offline validation includes synthetic dispatch cases
and a manifest check for separate calibration and validation traces.
