# Phase 1B · Ryzen 5 3600 and Radeon RX 5700 XT

The [CPU control](cpu-baseline.md) led to a six-thread reference. This
experiment compares two placements in a single Vulkan-enabled llama.cpp
build. The weights, prompts, sampling settings and CPU affinity stay fixed.
The [verified Qwen2.5-Coder-0.5B-Instruct Q4_K_M file](sources.md) is small
enough for full offload. Larger models may split work across devices.

## Results on 2026-12-12

The [CPU run](../results/raw/20261212T105101Z-vk-cpu-reference/) and
[Vulkan run](../results/raw/20261212T105208Z-vulkan-reference/) ran back
to back in that order. Each timing or rate reports the median and range of three
samples. Speedups divide the two medians. PP measures prompt processing.
TG measures sequential generation without a preceding prompt.

| Workload | CPU tok/s | Vulkan tok/s | Vulkan / CPU |
| --- | ---: | ---: | ---: |
| PP512 | 382.22 (381.31–385.55) | 8228.48 (8213.36–8237.33) | 21.53× |
| PP2048 | 313.11 (310.97–314.00) | 6983.91 (6907.50–6992.32) | 22.30× |
| TG128 | 85.20 (84.93–85.68) | 362.55 (359.82–369.08) | 4.26× |

| Prompt | CPU first byte (ms) | Vulkan first byte (ms) | CPU correct | Vulkan correct |
| --- | ---: | ---: | ---: | ---: |
| warm | 361.22 (354.64–364.65) | 349.60 (349.46–354.66) | 3/3 | 3/3 |
| isolated | 411.98 (406.48–431.05) | 353.75 (351.66–354.25) | 3/3 | 3/3 |
| lookup-512 | 1600.81 (1596.17–1600.86) | 390.64 (388.47–400.92) | 0/3 | 0/3 |
| lookup-2048 | 6911.57 (6778.03–6933.40) | 627.58 (626.36–628.53) | 0/3 | 0/3 |

Both placements returned `42` for arithmetic and `731` for the isolated
function. With other functions in the listing, both returned `100` at 512
tokens and `170` at 2048 tokens. The correct answer stayed `731`. Even
the largest reduction in response time produced a wrong answer every time.
These four prompts cannot establish general quality equivalence.

For the 2048-token listing, median time through process exit fell from
7015.21 to 672.80 ms. For the short arithmetic prompt the first launch
took **351.33 ms on CPU and 811.85 ms on Vulkan** to produce a first byte.
Both answered correctly. The table separates the three subsequent launches
(`warm`). Startup costs matter for short tasks. Cache state, background load
and fixed execution order limit the comparison.

The [preliminary CPU run](../results/raw/20261212T002850Z-vk-cpu-reference/)
has a gap of about 35,839 seconds between the end of the first 2048-token
lookup and the start of the second. We excluded the entire session and
repeated the CPU run immediately before Vulkan. All three sessions remain
available, including incorrect answers.

### Placement and resource use

The [Vulkan trace](../results/raw/20261212T105208Z-vulkan-reference/threads-6.txt)
assigns layers 0 through 24 to Vulkan0. All 14 GPU processes reported 25/25
offloaded, compared with 0/25 for the CPU control. A separate message says
`23 repeating layers`. The [logging code](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model.cpp#L2138-L2151)
caps the count at 24 before subtracting one for the output layer.
The benchmark process also accumulated at least 2.30 s of DRM compute time.

The [8192-token context log](../results/raw/20261212T105208Z-vulkan-reference/initial.txt)
reports Vulkan buffers of 373.71 MiB for weights, 96.00 MiB for the KV cache
and 320.26 MiB for computation. A further 89.26 MiB of weights stayed in a
CPU mapping. The trace identifies `token_embd.weight` as the one tensor
that used CPU memory because its preferred `Vulkan_Host` buffer was
unavailable for that tensor. Full layer placement still involves host memory.

| Metric across 14 processes per placement | CPU | Vulkan |
| --- | ---: | ---: |
| Highest process RSS (MiB) | 761.04 | 593.25 |
| Lowest system available RAM (GiB) | 24.22 | 24.13 |
| Highest global VRAM in use (GiB) | 1.14 | 1.91 |
| Highest observed resident VRAM per DRM client (MiB) | unavailable | 801.48 |
| Highest swap use (MiB) | 0 | 0 |
| Total major page faults | 0 | 289 |
| Highest GPU edge / junction temperature (°C) | 49 / 49 | 62 / 93 |
| Highest sample of GPU average power (W) | 29 | 229 |

Both sessions recorded zero input blocks and zero sampled read bytes.
The faults alone cannot establish disk traffic. GPU busy reached 99% during
the Vulkan benchmark. The short run leaves sustained cooling and clock
stability open. Check both again before longer tests.

**Decision.** Keep Vulkan as the first GPU backend for the next experiment.
This dense control fits easily. A larger mixture of experts may need CPU
work and transfers on every token. Inspect the Q4 tensor layout and budget
both memories at 8K before requesting a large download. No Qwen4 rate can
be inferred from this run.

## Reproduction on the reference host

The [hardware inventory](../results/inventory/2026-12-12.md) still applies.
Linux 7.3.6-17-omarchy, amdgpu, Mesa RADV 26.3.1-arch1.3, Vulkan 1.4.363,
shaderc 2026.4-1, SPIRV-Tools and glslang 1:1.4.363.0-1. CPU toolchain and
engine commit match Phase 1A. Use `vulkaninfo --summary` and check for RADV
on the intended physical GPU first. The runner assumes this host's single
AMD GPU and the CPU IDs in [the configuration](../configs/cpu-baseline.json).

The device listing from the compiled llama-bench identified Vulkan0 as
AMD Radeon RX 5700 XT (RADV NAVI10) with 8192 MiB total and 6863 MiB free
at that instant. It reported FP16 enabled, a wave size of 32, no accelerated
integer dot product and no matrix cores. The build emitted a GCC `-Wnonnull`
warning in an inlined vector copy while compiling the upstream Vulkan backend.
The installed toolchain also warned about deprecated enum and filesystem usage.

Start at the repository root with the verified control from Phase 1A.
Review the two build scripts before running them. The header step is
specific to this Arch-based host. Skip it if equivalent development
files are already installed. No system installation is needed here.

```bash
export AI_ROOT="$HOME/ai"
export XDG_CACHE_HOME="$AI_ROOT/cache"
bash scripts/fetch-vulkan-headers.sh
bash scripts/build-llama.sh vulkan
bin="$AI_ROOT/engines/build-vulkan-441c2309d1ba/bin"
"$bin/llama-completion" --version
"$bin/llama-cli" --list-devices
"$bin/llama-completion" --help
"$bin/llama-bench" --help
python3 -B scripts/benchmark.py reference --backend vk-cpu
python3 -B scripts/benchmark.py reference --backend vulkan
```

Use the two newly printed directory names in CPU then GPU order with
`python3 -B scripts/summarize.py results/raw/CPU_SESSION results/raw/GPU_SESSION`.
The original CPU-only build remains available through `bash scripts/build-llama.sh cpu`.

### Placement and timings

- The `vk-cpu` profile requests `-dev none -ngl 0`. The `vulkan` profile
  requests `-dev Vulkan0 -ngl 25` for 24 transformer blocks and the output
  layer. Both use a 512-token batch and microbatch, FP16 key/value cache,
  memory mapping, lazy mode off and Flash Attention off.
- The [benchmark tool](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/tools/llama-bench/llama-bench.cpp#L1547-L1568)
  lists registered backends. Seeing Vulkan in that field alone is insufficient.
  The runner checks the actual offload count in stderr and the selected device
  in the synthetic results. It enables identical extra logging on both sides.
- Each session starts with the short arithmetic question, followed by three
  repeats, the six-thread synthetic tests, two C listings and a single-function
  check. Only the completion processes allocate an 8192-token context. Their
  seed argument is 42, sampling is greedy and the output limit is 128 tokens.
  Each starts afresh. First-byte times include model initialization, transfers
  and any pipeline setup. They do not measure a persistent chat server.
- Each synthetic case has its own internal warm-up. Input processing and
  generation are independent tests with depth zero. The timed token loops
  exclude startup. Use the [benchmark timer](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/tools/llama-bench/llama-bench.cpp#L2471-L2501)
  samples in `bench.jsonl`. Some verbose context counters print zero elapsed
  time and infinite throughput. They are excluded from the calculations.
  See the [definitions and schema](cpu-baseline.md).
  Full-file hashing can warm the filesystem cache. Mesa shader caches were
  left intact. No controlled cold start or cache eviction was attempted.

### Resource counters

The Vulkan main heap budget before compilation was 7039942656 bytes
(6.56 GiB). The GPU run requires at least 2 GiB free by amdgpu counters
at launch. The monitor stops the process below 1 GiB of global VRAM
headroom. The Phase 1A RAM, swap and timeout checks still apply.

`initial_vram_bytes`, `total_vram_bytes` and `peak_mem_info_vram_used`
are global amdgpu readings. Desktop applications affect them. Where Linux
exposes per-client DRM counters, the monitor records maximum observed VRAM
and GTT use in KiB across the child's file descriptors. It keeps the highest
observed cumulative compute and graphics engine times in ns. It does not sum
duplicate descriptors. Missing counters are unknown. Sampling at roughly
100 ms can miss short spikes. GPU power and temperatures are device telemetry.
No whole-system power comparison was made.
