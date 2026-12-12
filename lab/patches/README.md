# Runtime patches

[0001-add-braci-profiler.patch](0001-add-braci-profiler.patch) adds the
opt-in profiler to the pinned llama.cpp base. The following metadata
identifies the exact source and experimental change.

| Item | Revision |
| --- | --- |
| llama.cpp base | [`441c2309d1ba6f28b2d493b23e308e68211c081c`](https://github.com/ggml-org/llama.cpp/commit/441c2309d1ba6f28b2d493b23e308e68211c081c) |
| Local patch commit | `9ea290c0562d76ae3beb800b0b9551c0871693e4` |

From a clean checkout of the base, verify applicability with
`git apply --check /path/to/0001-add-braci-profiler.patch`. Keep any
experimental build separate from the stock control builds. See the
[profiler documentation](../profiling/README.md) for capture and offline
validation. Upstream `tests/test-moe-cache-ops.cpp` remains the control
for cache operation correctness when an isolated build is available.

The patch includes context from llama.cpp and builds on the MoE cache,
MCT1 routing writer and Vulkan backend maintained by the ggml authors
and llama.cpp contributors. The simulator's MCT1 importer follows the
upstream format and reader. The pinned upstream [MIT license and copyright
notice](LICENSE.llama.cpp) accompany the patch. Original braci code is
covered by the [braci MIT license](../../LICENSE).
