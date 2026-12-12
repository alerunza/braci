# braci lab

This worktree was created from braci commit `4520166` on
`lab/moe-profiling`. The runtime reference is the existing clean llama.cpp
checkout at `441c2309d1ba6f28b2d493b23e308e68211c081c`.

- [profiling/](profiling/README.md) records the source audit, versioned
  trace contract, validator and synthetic fixture.
- [simulators/](simulators/README.md) defines the byte-budget model,
  allocation policies, exact baseline and MCT1 import.
- [tests/](tests) verifies trace parsing, replay and allocation using the
  Python standard library.
- [patches/](patches/README.md) records how to isolate future runtime changes.

From the worktree root:

```sh
python3 -B -m unittest discover -s lab/tests -v
python3 -B -m lab.profiling.trace lab/profiling/synthetic.jsonl
python3 -B -m lab.simulators.moe_cache --budget-mib 4
```

On 2026-12-12, the pinned source audit and eight Python tests completed
without running the model or compiling the runtime. Phase 2A CSV context
totals and requested GPU-layer sizes were checked offline. The Phase 2A
commit was held because the other Codex session still owned its writer.
The next lab step is to review the capture points after Phase 2B establishes
a stable baseline and before changing runtime code.

The original eight tests passed before the simulator revision. The current
suite has 19 tests. The byte-budget solver was checked against exhaustive
enumeration on small synthetic cases. The MCT1 importer was validated
using generated binary input. No Qwen4 routing or timing data was used.

The profiler patch adds native MoE counters, Vulkan copy markers, host wait
scopes, and opt-in dispatch markers. The lab passed 25 Python tests, a
GPU-free C++ recorder test using mock Vulkan queries, and a syntax check
of the MoE source. Syntax-only checks including Vulkan-Hpp exceeded the
450 MB compiler cap. The full Vulkan translation unit and GPU behavior
remain to be verified in the isolated build after Phase 2B. No inference
or throughput measurements were collected.
