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

The simulator and importer were checked on synthetic inputs. The profiler
passed the offline Python tests, a GPU-free C++ test with mock Vulkan
queries and a syntax check of the MoE source. The full Vulkan build and
validation during real inference are pending. There are no measured
performance or profiler overhead results for this branch.
