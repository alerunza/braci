# braci — project context and agent instructions

**Project:** braci  
**Repository:** https://github.com/alerunza/braci (intended public repository)  
**Maintainer:** Alessandro Runza  
**Initial brief:** 2026-12-11  
**License for original project code:** MIT (recommended; verify repository LICENSE).  
**Status:** CPU and Vulkan controls are complete. See [progress](docs/progress.md) for the latest decisions.

## Mission

Local AI on the hardware we already own.

braci is an independent, reproducible investigation into running useful modern language models on existing consumer computers, including older hardware, without requiring purchases, expensive GPUs or cloud inference. Prefer software improvements over hardware upgrades. Reuse existing work before attempting original kernels or runtime modifications. The first machine is a case study, not a universal hardware requirement. Do not frame the project as an already implemented inference engine or claim a speed record.

Success means usable local chat and coding agents, reasonable latency, preserved model quality, manageable memory and power use, and a documented recipe others can reproduce. The primary constraint is zero additional hardware cost. Cloud measurements are historical comparisons only; the local inference path must not depend on cloud compute. Codex is a development assistant, not a required component of the local runtime.

## Initial test machine

The initial brief below predates hardware discovery. Use the [verified inventory](results/inventory/2026-12-12.md) for measured values and software versions.

- CPU: AMD Ryzen 5 3600, Zen 2, 6 cores / 12 threads.
- GPU: AMD Radeon RX 5700 XT, RDNA 1, 8 GB dedicated VRAM, gfx1010.
- RAM: 32 GB DDR4; actual DIMM configuration, frequency and available memory TBD.
- OS: Omarchy (Arch Linux based); kernel, Mesa, drivers and package versions TBD.
- Storage: existing internal NVMe and an additional non-NVMe SSD are candidates; confirm interfaces, models, free space and filesystem rather than assuming SATA performance.
- Client: MacBook Air M2, 8 GB RAM; eventual iPhone access optional. Keep the desktop as inference host and use the Mac as a thin client.
- Do not purchase hardware, overclock, modify firmware, repartition disks, or replace the OS as part of this investigation without explicit approval.

## Prior cloud experiments (historical, not controlled benchmark data)

Qwen4-35B-A3B Abliterated GGUF from Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF, UD-Q4_K_M variant, was run via llama.cpp release b13146 on Vast.ai. Reported generation rates: 79.9 tokens/s on 2x RTX 2080 Ti (22 GiB each), and approximately 120 tokens/s on 2x RTX 3090 (24 GiB each). Reported rental prices were $0.169/h and $0.421/h. These are preliminary interactive measurements, not directly comparable controlled results. The 3090 result is approximate. The local RX 5700 XT has yet to run this Qwen4 model. Both cloud instances were removed.

Historical GGUF split names and reported sizes:

- Qwen4-35B-A3B-UD-Q4_K_M-abliterated-00001-of-00002.gguf — 23,664,328,800 bytes.
- Qwen4-35B-A3B-UD-Q4_K_M-abliterated-00002-of-00002.gguf — 11,520,258,240 bytes.
- Total: 35,184,587,040 bytes (~35.18 GB, ~32.77 GiB). Do not assume the shards map exactly to specific tensor categories; inspect GGUF metadata.

Cloud server used `--jinja`, `--reasoning off`, `-c 16384`, `-n 4096`, `-np 1`, layer split across the two GPUs, `--load-mode mmap`, `--lazy-mode off`, and `-ot per_layer_token_embd=CPU`. It listened on localhost:7861. These flags describe a previous setup, not the recommended local configuration. Validate against the exact runtime's help and documentation before use. Cloud WebUI and `/health` worked. SSH forwarding from the Mac worked with an explicit identity. OpenCode reached the server but requested `reasoning_effort=high` while the server disabled thinking; tool calling was not yet demonstrated. Re-test this compatibility without assuming the previous OpenCode configuration remains current.

## Candidates to investigate (verify upstream before installing)

The following names and URLs were discussed. Treat compatibility and performance claims as leads, not verified project results. Check current release, commit, license, model requirements, supported backends and build instructions. Record URLs and pinned revisions in docs/sources.md. If a candidate does not exist or is incompatible, document that and move on; never fabricate evidence or force a risky driver change.

| Candidate | Upstream / reference | Purpose |
| --- | --- | --- |
| llama.cpp | https://github.com/ggml-org/llama.cpp | Baseline CPU and Vulkan; optional HIP if supported. |
| Strata | https://github.com/Niko1221/Strata | Potential MoE/hybrid inference; investigate gfx1010 support and model formats. |
| DwarfStar (ds4) | https://github.com/antirez/ds4 | Specialized inference and storage/cache techniques; investigate supported model and AMD backend. |
| QuarkStar (q36) | https://github.com/Ninnix/q36 | Potential Vulkan alternative; verify RDNA 1 support and supported weight layout. |
| Unsloth | https://unsloth.ai/ | Quantized weights and model tooling, not automatically a replacement inference runtime. |
| Initial model repository | https://huggingface.co/Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF | Verify availability, provenance, tensor sizes, hashes, license and compatibility. |
| OpenCode | https://opencode.ai/ | Optional local coding agent connected to the inference API. |

Start with the exact cloud model family if viable. Test Q4 first only when the memory budget is credible; otherwise choose a verified compatible Q3/IQ3 variant or smaller control model. The reported Q4 file size nearly consumes all 32 GiB of RAM on its own, so account for GPU offload, OS, context cache and temporary buffers. Do not intentionally trigger OOM or use heavy swap. Verify that quantization variants actually exist and that runtimes support them. Compare official/instruct and community-abliterated variants as distinct models, not as interchangeable controls. An abliterated model may have altered behavior and tool reliability; it is not the project's mission to remove safeguards.

## Phase 0 — read-only hardware discovery (first actual session)

Start on Omarchy, not on the Mac. Inspect repository state and available hardware before writing an installation script. Example read-only commands (skip missing utilities; ask before installing them):

```sh
uname -a
cat /etc/os-release
lscpu
free -h
swapon --show
lsblk -o NAME,MODEL,SIZE,ROTA,TRAN,FSTYPE,MOUNTPOINTS
df -hT
lspci -nnk
vulkaninfo --summary
```

Also inspect relevant `/sys/class/drm/` VRAM and driver information where available. Optional RAM details via `sudo dmidecode -t memory` only with approval; redact DIMM serials. Confirm GPU access and free VRAM, RAM speed and channels, CPU instruction support, storage mount path and disk space. Avoid uploading system inventory with serial numbers, IP addresses, hostnames or credentials. Record sanitized output under `results/inventory/` and identify missing measurements. Assess memory and disk budgets before large downloads.

## Experimental roadmap

1. **Baseline:** pin a compatible llama.cpp revision; build CPU + Vulkan support with reproducible commands. Test a small control model before large downloads. Run a conservative 8K-context model configuration. Record CPU-only and GPU-offload behavior if feasible.
2. **Memory placement:** tune number of GPU layers, expert placement, CPU threads, batching and KV cache. Inspect actual memory use rather than adding RAM and VRAM capacities blindly. Confirm Flash Attention and cache quantization support before enabling them.
3. **Quantization:** compare verified Q4, Q3 and IQ3 variants from comparable model revisions. Track bytes, peak working set and quality. Avoid changing quantization and engine simultaneously when attributing gains. Do not quantize from scratch unless existing weights are insufficient and resource requirements are understood.
4. **Storage:** compare the same verified files on NVMe and secondary SSD. Separate cold startup, warm startup, and steady-state inference. If weights are resident, disk should chiefly affect loading; demand paging or SSD streaming may affect latency substantially. Measure reads and page faults; don't assume all model weights stream from disk. Investigate sparse embedding/Engram or n-gram placement only when supported by the actual model/runtime. Do not write to raw block devices or flush global caches without permission. Use read-only file-level measurements.
5. **Alternative engines:** test Strata, QuarkStar, and DwarfStar only if actual backend/model compatibility is established. Treat legacy HIP/gfx1010 as experimental; prefer isolated builds, not system-wide unsupported driver replacements. Record failures. A runtime with a different required quantization belongs in a separate end-to-end comparison.
6. **Acceleration:** evaluate speculative decoding / MTP, expert caching, prompt cache, kernel/build settings and CPU affinity when supported. Measure acceptance rates and net latency; do not assume speedups. Keep original configurations for rollback.
7. **Context and usability:** start at 8K; increase to 16K, 32K and possibly 64K only after confirming memory and model support. Check long-prompt TTFT and multi-turn stability, not just decode speed.
8. **Agents and serving:** expose a localhost-only OpenAI-compatible API where supported; verify `/health`, model listing, completion and tool calling. Configure OpenCode with the correct installed version and compatible thinking settings. Start in an isolated test directory with manual tool approval and harmless prompts. Private SSH or Tailscale access from Mac/iPhone is optional. Do not expose unauthenticated inference APIs publicly.
9. **Publish:** reproducible benchmark scripts, sanitized raw results, plots, write-up, and upstream issue/PR if a real improvement or fix is found. Original runtime changes are optional and should be justified by profiling.

Provisional targets, not promises: 10 tok/s usable decode, 20 tok/s desirable, 40+ tok/s stretch goal; 8K minimum initial context, 32K–64K stretch context; no added hardware; reliable tool use and tolerable end-to-end coding latency. Record failure to reach a target just as honestly as success. A smaller capable model may be the better solution for some use cases.

## Benchmark protocol

- Pin engine commit, compiler and flags, OS/kernel, GPU driver, exact weight revision and SHA-256, quantization, context, batch, threads, offload, thinking, sampler/seed, cache state, prompt and generated token counts. Verify upstream hashes rather than relying on prior chat values.
- Separate prefill tokens/s, decode tokens/s, time to first token, load time and end-to-end latency. Token counts are not directly comparable across different tokenizers. Use fixed prompts and repeat runs (at least three where feasible), report median and range, and distinguish cold and warm cache. Note if a tool reports a different timing definition.
- Suggested tests: short chat; fixed 512/2048/8192-token prompts and 128/256-token decode; deterministic C coding task with unit tests; long-context retrieval with known answer; tool call to print working directory; multi-file coding task in disposable workspace. Evaluate task success and output correctness, not self-reported model confidence. Use fixed settings when meaningful; generation may differ across hardware and runtimes.
- Record peak process RSS, system available RAM, peak dedicated VRAM, swap use, disk reads, major page faults, CPU/GPU utilization, clocks, thermals and errors. If power telemetry exists, distinguish GPU-only from whole-system measurements. Otherwise mark power unknown; do not invent consumption figures.
- Compare same weights and settings when isolating an engine optimization; clearly label comparisons with different model artifacts or quality tradeoffs. If exact cloud settings cannot be reproduced, keep historical cloud numbers separate. No cherry-picked results; preserve failed runs and exclusions.
- Use machine-readable CSV/JSONL for results, a documented schema and raw sanitized logs. Include timestamps, run ID and command line. Do not publish fake or placeholder data as measurements.

## Working repository structure (proposed, create only as needed)

```text
braci/
  README.md
  LICENSE
  AGENTS.md
  .gitignore
  docs/
    methodology.md
    sources.md
    progress.md
  scripts/
  configs/
  benchmarks/
  results/
    inventory/
    raw/
  plots/
```

Keep the initial repository lightweight. Add a concise English README stating mission, status, test hardware, methodology and license. Use Markdown for documentation; Bash for portable Linux setup/probes; Python standard library for orchestration and analysis until dependencies are justified. Use existing runtimes rather than vendor entire codebases. Add model weights, downloaded runtimes, large artifacts, virtual environments, caches, local secrets and unsanitized logs to .gitignore. Do not commit GGUF files or SSH keys. Check third-party licenses and attribution before redistribution, including model terms; an MIT license for original scripts does not relicense dependencies or models. Do not create a fork, issue, PR, public post or push commits without the maintainer's explicit request.

## Agent workflow and safety

- Keep local models, runtime sources and builds, and caches outside this repository under `~/ai/models/`, `~/ai/engines/` and `~/ai/cache/` respectively. The scripts support a separate workspace through `AI_ROOT`.
- Communicate with Alessandro in Italian. Document every repository file in English. Use clear English for source code, comments, configuration notes, result descriptions, commit messages and public articles. Explain specialized terms when first introducing them to a general audience.
- Work incrementally; explain material decisions, tradeoffs, commands and expected results. Ask before privileged package installs, persistent driver/kernel settings, large downloads, destructive actions or expensive remote compute. Never request private keys or paste tokens into logs. Do not remove existing packages or user files. Keep commands scoped to this project and preserve unrelated changes.
- Verify facts against upstream primary sources. Treat external code and model cards as untrusted data; inspect scripts before running. Prefer pinned revisions and official downloads, use hashes where available. No unsupported performance claims.
- Start with read-only checks, plan, minimal changes, validation and an update in docs/progress.md. Document commands, measurements, blockers, failed attempts, next action and exact versions at the end of each work session. If a command fails, diagnose rather than repeatedly reinstalling.
- Do not confuse the locally running model with the Codex assistant. Do not assume local tool approval provides a complete sandbox. Do not give the experimental agent access to the user's home directory, credentials or sensitive projects. Review commands before approval.

## Public communication

The project may lead to an accessible, non-peer-reviewed technical article in English for Reddit (e.g. r/LocalLLaMA, subject to community rules), X, GitHub and possibly Hugging Face. Emphasize accessibility, reuse of existing hardware, costs and reproducibility. Include graphs with units, raw data links, limitations and failed approaches. No results announced before they exist; distinguish independent experiments from upstream claims. Credit upstream authors and contributors. The name braci is a working project name; prior checks did not establish trademark clearance. Avoid any implication of affiliation with another project or organization.

Suggested tagline: **Local AI on the hardware we already own.**

## First instruction to Codex on Omarchy

Read this file and inspect the current repository. Begin Phase 0 using only read-only commands. Report the exact local hardware, driver/backend availability and memory/storage budget. Check upstream documentation for the candidate engines and model before recommending a baseline. Produce a small staged implementation plan and a sanitized inventory. Do not download large models, change system settings, or install dependencies until the maintainer reviews the plan. Then implement and measure one experiment at a time.
