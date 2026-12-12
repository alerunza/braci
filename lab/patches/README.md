# Runtime patches

The reference source and both control builds live under
`${AI_ROOT:-$HOME/ai}/engines`. Review the profiler proposal after the
Phase 2B baseline. The separate `braci/moe-profiler` runtime branch is
checked out under `$ai_root/engines/llama.cpp-braci-profiler` (where
`ai_root=${AI_ROOT:-"$HOME/ai"}`) at
`441c2309d1ba6f28b2d493b23e308e68211c081c`.

Keep any future experimental build under
`$ai_root/engines/build-vulkan-braci-profiler`. Store reviewable patches here
with their exact upstream base and validation commands. Start with
upstream `tests/test-moe-cache-ops.cpp` for cache operation correctness and
add checks for any changed behavior. Compare profiling enabled and disabled
before drawing timing conclusions. No runtime patch is needed for the
current synthetic lab.
