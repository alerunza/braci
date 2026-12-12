# Runtime patches

The reference source and both control builds live under
`${AI_ROOT:-$HOME/ai}/engines`. Review the profiler proposal after the
Phase 2B baseline. The separate `braci/moe-profiler` runtime branch is
checked out under `$ai_root/engines/llama.cpp-braci-profiler` (where
`ai_root=${AI_ROOT:-"$HOME/ai"}`) at
`441c2309d1ba6f28b2d493b23e308e68211c081c`.

[0001-add-braci-profiler.patch](0001-add-braci-profiler.patch) adds the
opt-in profiler. To verify applicability from a clean checkout of the
pinned base, use `git apply --check /path/to/0001-add-braci-profiler.patch`.
Keep any future experimental build under
`$ai_root/engines/build-vulkan-braci-profiler`. See the
[profiler documentation](../profiling/README.md) for capture and offline
validation. Upstream `tests/test-moe-cache-ops.cpp` remains the control
for cache operation correctness when an isolated build is available.
