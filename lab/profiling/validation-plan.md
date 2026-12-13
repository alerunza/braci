# Profiler validation after Phase 3

Wait for the stock tuning work to finish and record its selected baseline
and resource limits. Build and validate the profiler in the existing
llama.cpp worktree on `braci/moe-profiler` at
`9ea290c0562d76ae3beb800b0b9551c0871693e4`. Its parent is upstream
`441c2309d1ba6f28b2d493b23e308e68211c081c`. Use a new build directory
and retain the Phase 3 stock build.

1. **Compile and run focused tests.** Verify the pinned base and patch.
   Reuse the stock Vulkan compiler, SDK and performance-relevant CMake
   options from the Phase 3 build manifest. Enable `LLAMA_BUILD_TESTS`
   for the experimental build. Build only `llama`, `ggml-vulkan` and
   the cache test with bounded parallelism. Include the SDK header
   location when the stock build required a non-default path.
   Run the Python suite and the [GPU-free native recorder test](README.md#offline-verification).

   ```sh
   # Set engine_worktree, isolated_build and vulkan_headers from the manifest.
   cmake -S "$engine_worktree" -B "$isolated_build" \
     -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DGGML_CCACHE=OFF \
     -DVulkan_INCLUDE_DIR="$vulkan_headers" \
     -DLLAMA_BUILD_TESTS=ON -DLLAMA_BUILD_EXAMPLES=OFF \
     -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_SERVER=OFF
   cmake --build "$isolated_build" --target llama ggml-vulkan test-moe-cache-ops --parallel 2
   ctest --test-dir "$isolated_build" -R '^test-moe-cache-ops$' --output-on-failure --no-tests=error
   ```

2. **Check a short controlled workload.** Link the existing Phase 2B
   diagnostic client against the isolated libraries for a small, approved
   smoke run. Use the matched stock configuration and candidate cache
   placement, with the same weights, prompt, context, seed and limits.
   Compare stock with patched profiling off for output and resource
   regressions. Confirm profiler files are absent when disabled. Then
   compare native tracing alone with native tracing plus profiler so both
   routing runs use the same host lookup path. Verify MCT1 and JSONL pairing,
   lookup arithmetic, matching routing where deterministic, and copy bytes
   and timestamp coverage. Include one observed transfer path with timing
   unavailable, if supported by the test setup. Record the path and reason
   without requiring cross-queue overlap or GPU stall attribution.
3. **Measure diagnostic overhead separately.** After correctness passes,
   alternate repeated short runs on the same patched build with profiling
   off and on. Match cache and routing flags across paired runs. Measure
   the optional compute markers separately. Record wall time, prefill,
   decode, available RAM, VRAM and swap under the Phase 3 stop conditions.
   Keep the output and trace coverage with the result. Treat this as
   instrumentation validation and reserve optimization evaluation for a
   separately approved experiment.

## Additional gates from the Phase 4 review

- Run a diagnostic build with Vulkan validation if the validation layer is
  already available. Treat query lifetime, reset, invalid stage or
  pending-command-buffer messages as failures. Exercise repeated command
  buffer reuse and cache uploads. Cover compute-queue copies and a
  separate transfer queue if selected and supported. Keep the serialized
  plus separate-transfer combination outside the initial smoke test.
- For numerical validation, feed the same fixed token prefixes into
  stock, patched-off and patched-on builds with the same placement.
  Save selected output-position logits from `llama_get_logits_ith` as
  JSONL with `request`, zero-based `position` and `logits` in vocabulary
  order. Start with exact comparison. If stock repeatability requires a
  tolerance, declare it using stock controls before profiling. Fail on
  missing rows, nonfinite values, changed argmax or excess error. Check
  generated output separately with the saved task expectations.
- For overhead, alternate off/on and on/off for at least three matched
  pairs per mode. Use equal prompt and output token counts and cache
  state. Record wall time as the primary overhead metric. Run one
  comparison of native MCT1 alone versus native MCT1 plus braci, with
  compute markers off. Run a separate comparison with markers enabled.
  Use one JSONL file per comparison with unique `pair`, `off_ns` and
  `on_ns` fields. Record coverage and any failed or excluded runs.
  Predeclare the overhead tolerance before collecting data.

```sh
python3 -B -m lab.profiling.validation logits stock.jsonl patched-on.jsonl
python3 -B -m lab.profiling.validation overhead matched-wall-pairs.jsonl
```

See the [source review](phase-4-preparation.md) for timestamp limitations
and the stock fallback policy. No runtime build, inference or benchmark
was run for this plan.
