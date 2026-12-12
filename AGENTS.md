# braci — project context and agent instructions

**Project:** braci  
**Repository:** https://github.com/alerunza/braci (intended public repository)  
**Maintainer:** Alessandro Runza  
**Initial brief:** 2026-12-11  
**License for original project code:** MIT (recommended; verify repository LICENSE).  
**Status:** Phases 0, 1A (CPU control) and 1B (Vulkan control) are complete according to the 2026-12-12 recap. Phase 2A (large-model feasibility) is next; no original optimization has been validated yet. See [progress](docs/progress.md) for the latest decisions. Verify the current working tree before starting or repeating any experiment.
**Research direction revised:** 2026-12-12.

## Mission

Local AI on the hardware we already own.

braci is an independent, reproducible systems research and engineering project aimed at improving local language-model inference on existing consumer computers, including older and poorly supported hardware, without additional hardware purchases or reliance on cloud inference.

The long-term goal is not merely to run a large model on an old GPU, configure existing software, or publish benchmark numbers. Those activities establish the experimental foundation. The intended contribution is original, reusable software that addresses a measured inference bottleneck and improves a strong existing baseline under controlled conditions. Prefer a small, well-justified optimization to a new inference engine written from scratch. Reuse existing work before attempting original kernels or runtime modifications; do not mistake reuse for the original contribution.

A possible long-term architecture is an adaptive inference optimization system that coordinates CPU, GPU, RAM, VRAM and, where useful, storage. This is a research direction, not an implemented architecture or a claim that existing systems lack these capabilities. Let the evidence determine whether the best deliverable is a runtime patch, a scheduling or caching policy, a Vulkan kernel improvement, a reusable profiling tool with an original optimization algorithm, or another narrowly scoped solution.

Success has two distinct dimensions:

- **Practical:** usable local chat and coding agents, reasonable latency, preserved model quality, manageable memory and power use, and a recipe others can reproduce.
- **Research and engineering:** identify a concrete unresolved limitation, formulate a falsifiable hypothesis, implement an original intervention, compare it against relevant existing methods, and release reproducible evidence and original code. A negative result is scientifically useful, but must not be presented as a successful optimization.

The primary constraint is zero additional hardware cost. The first machine is a case study, not a universal hardware requirement. Cloud measurements are historical comparisons only; the local inference path must not depend on cloud compute. Codex is a development assistant, not a required component of the local runtime. Do not frame braci as an already implemented inference engine or claim novelty, universal applicability or a speed record without evidence.

## Research objective and first milestone

The first research milestone is a maintainer-approved, measurable improvement over the best reproducible **unmodified llama.cpp** configuration found for the same workload on the same machine. The initial proposed target is **at least 20% higher steady-state decode throughput**, or a separately predeclared equivalent improvement in a primary metric such as end-to-end latency if profiling identifies a different bottleneck. A 20% latency reduction and a 20% throughput increase are different metrics; do not switch between them after seeing results. The target is aspirational, not an expected or guaranteed outcome.

Acceptance conditions:

- Same hardware, exact model artifacts and quantization, workload, context configuration (at least 8,192 tokens), generation policy and comparable cache state.
- Compare against a tuned stock baseline, not an intentionally weak configuration; include the default configuration as an additional reference where useful.
- Preserve output correctness and practical model capability within a predeclared quality tolerance. Use task-based checks and, where feasible, numerical/logit comparisons for changes intended to be mathematically equivalent. Identical outputs are not always expected across backends.
- No additional hardware, uncontrolled swapping, OOM, instability, or unacceptable thermal behavior. Record peak RAM/VRAM, latency and resource trade-offs.
- No material increase in energy per generated token or energy per completed task for a performance-focused intervention, where valid measurement is available. Define the allowed tolerance before testing; distinguish GPU-only telemetry from whole-system energy. If energy cannot be measured, report this limitation rather than claiming energy parity.
- Repeated, reproducible results on held-out workloads, with uncertainty, failure cases and limitations. A single favorable prompt or a synthetic benchmark alone is insufficient.
- Original code and a clear mechanism explaining the improvement, with build/run instructions and a documented comparison to prior work. A configuration sweep or wrapper around existing flags alone does not satisfy this milestone.

If the proposed target proves unrealistic, report the measured result, explain the limiting factor, and agree on a revised objective with the maintainer before changing success criteria. Do not manufacture an improvement to satisfy the milestone.

## Research process and candidate directions

Follow this order: establish feasibility and a strong baseline; inspect existing work; profile; select one bottleneck; formulate a hypothesis; implement the smallest testable intervention; evaluate against controls; publish what the evidence supports.

Potential directions (hypotheses to investigate, not claims of novelty):

| Direction | Question to investigate | Evidence needed before implementation |
| --- | --- | --- |
| Adaptive CPU/GPU scheduling | Can placement or scheduling that reacts to prefill/decode, workload or resource pressure improve latency or throughput after accounting for migration and synchronization costs? | Phase-level traces, transfer costs, existing scheduling policies and tuned static controls. |
| MoE expert management | Can workload-aware expert caching, placement or prefetching reduce stalls and transfers without changing model semantics? | Actual expert routing traces, cache hit/miss rates, working-set sizes, transfer overhead, and existing cache/prefetch policies. |
| Older AMD GPU optimization | Is a particular Vulkan operation, kernel, dispatch or memory path inefficient on RDNA 1, and can it be improved without regressing correctness? | Backend profiling, kernel timings, supported GPU features, upstream implementation and numerical checks. |
| Energy-aware inference | Can a policy improve tokens per joule or energy per successful task at an acceptable latency? | Credible power/energy sampling, thermal and clock data, comparable quality and existing energy-aware techniques. |
| Demand paging and storage-aware placement | Can a specific memory or I/O bottleneck be reduced when the model exceeds readily available memory? | Page faults, disk reads, working-set traces, cold/warm runs and comparison against existing mmap/streaming mechanisms. |

Do not implement all directions in parallel. Select a focused research question after profiling the large-model baseline. An adaptive policy must beat an appropriate static or existing adaptive policy after accounting for its own overhead. Do not assume MoE routing predictability, free CPU/GPU migration, or effective SSD streaming before measuring them.

### Prior-art and novelty gate

Before approving a new algorithm or runtime modification, inspect relevant primary sources: upstream repositories and source code, issues and pull requests, release notes, papers and their implementations. Start with llama.cpp and the candidate engines below; investigate relevant MoE and heterogeneous inference research (e.g. MoE-Infinity and Fiddler as search leads, not verified claims of compatibility or novelty). Include work on expert caching, prefetching, scheduling, memory placement, Vulkan kernels and energy optimization as relevant to the selected question.

Create a concise related-work matrix in `docs/related-work.md` when research begins: problem, approach, supported hardware/models, evidence, limitations, citation URL, date and pinned revision where possible, and overlap with the proposed contribution. Verify whether an equivalent implementation already exists, including unmerged upstream work. Describe the specific gap and why it matters on our machine. If the idea already exists, reproduce or compare it first, narrow the contribution, or select a different bottleneck. Never describe a technique as novel solely because it is new to us or absent from one runtime.

For each proposed intervention, write a short research proposal (e.g. `docs/research/`) with the observed problem, supporting traces, related work, hypothesis, baseline, mechanism, implementation scope, primary metric, quality and resource constraints, experimental design, acceptance/failure criteria and rollback plan. Obtain maintainer agreement before substantial implementation. Record rejected hypotheses and negative results. Keep upstream source revisions pinned; isolate changes and prefer small reviewable patches over vendoring full runtimes.

## Initial test machine

The following is the initial test machine, supplemented by the 2026-12-12 recap. Use the [verified inventory](results/inventory/2026-12-12.md) as the authoritative source for measured values and software versions; recheck variable resource budgets before experiments.

- CPU: AMD Ryzen 5 3600, Zen 2, 6 cores / 12 threads.
- GPU: AMD Radeon RX 5700 XT, RDNA 1, 8 GB dedicated VRAM, gfx1010.
- RAM: 32 GiB DDR4; the recap reports 4 × 8 GiB at 3,000 MT/s with both channels populated and approximately 26–27 GiB available during inventory.
- OS: Omarchy (Arch Linux based); Vulkan via Mesa RADV validated in the control benchmark. HIP inference remains unproven. See inventory for exact versions.
- Storage: Kingston A2000 250 GB NVMe, Kingston 480 GB SATA SSD and WD 1 TB HDD. The latter two are NTFS and were left unmounted during inventory; do not touch the Windows backup. Recheck free space, interfaces, mount paths and filesystem before any storage experiment.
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

## Phase 0 — read-only hardware discovery (completed reference procedure)

Run on Omarchy, not on the Mac. Phase 0 is complete; retain this procedure for reproducibility and targeted refreshes, not as a request to repeat the phase. Inspect repository state and available hardware before writing an installation script. Example read-only commands (skip missing utilities; ask before installing them):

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

Keep established phase identifiers. Substeps may be refined in `docs/progress.md` with the maintainer; do not rename completed experiments or overwrite their evidence.

| Phase | Objective | Status at revision |
| --- | --- | --- |
| 0 | Read-only inventory and resource constraints | Complete |
| 1A | CPU control model, thread sweep and correctness checks | Complete |
| 1B | Vulkan control and matched CPU reference | Complete |
| 2A | Qwen4 Q4 feasibility and allocation budget | Next |
| 2B | First stable local large-model inference and reproducible baseline | Planned |
| 3 | Tune stock runtime, compare applicable existing solutions and map prior art | Planned |
| 4 | Profile the best baseline and select one unresolved bottleneck | Planned |
| 5 | Formulate and approve a falsifiable research hypothesis | Planned |
| 6 | Implement an original, minimal optimization | Planned |
| 7 | Validate, ablate, compare and test generalization | Planned |
| 8 | Release reproducible code and report; consider upstream contribution | Planned |

### Completed controls and immediate next step

The 2026-12-12 recap reports a Qwen2.5-Coder-0.5B-Instruct Q4_K_M control, six CPU threads as the reference compromise, and a matched llama.cpp CPU/Vulkan comparison of 85.20 vs 362.55 decode tokens/s. These are control-model measurements, not large-model performance or an original braci speedup. Two multi-function C retrieval tasks failed on both CPU and Vulkan. Keep these limitations visible. Refer to `docs/cpu-baseline.md`, `docs/vulkan-baseline.md`, the inventory and raw results for the complete methodology and data; check the current commit state before publishing or repeating the work.

Phase 2A is the immediate priority. The complete Qwen4 artifact was not downloaded or executed locally as of the recap. Inspect the first shard's GGUF metadata and verify the second shard's reported embedding layout and the pinned runtime's demand-loading behavior. Model file size does not equal peak working set. Estimate CPU/GPU tensor placement, KV cache at 8K, temporary buffers, mapping/page residency, copies, disk requirements and operating-system headroom separately. The recap proposes an initial 3 GiB available RAM margin and 1 GiB margin within the relevant Vulkan memory budget; recheck these against actual allocations and maintain conservative stop conditions. Explain assumptions and unknowns, then obtain approval before downloading the complete model. If feasibility is not credible, use a verified smaller or lower-precision model as a distinct baseline rather than forcing an OOM.

### Experimental work packages

Use the following as a toolbox across phases 2–7, not a checklist to exhaust before doing original research.

1. **Baseline and memory placement:** pin compatible llama.cpp revision; preserve the CPU and Vulkan control builds. Run a conservative 8K-context model configuration. Tune GPU layers, expert placement, CPU threads, batching and KV cache. Inspect actual memory use rather than adding RAM and VRAM capacities blindly. Confirm Flash Attention and cache quantization support before enabling them.
2. **Quantization:** compare verified Q4, Q3 and IQ3 variants from comparable model revisions. Track bytes, peak working set and quality. Avoid changing quantization and engine simultaneously when attributing gains. Do not quantize from scratch unless existing weights are insufficient and resource requirements are understood. A lower-precision configuration is a separate practical trade-off, not evidence of a same-quality runtime speedup.
3. **Storage:** compare the same verified files on NVMe and secondary SSD only with approval to use the latter. Separate cold startup, warm startup and steady-state inference. If weights are resident, disk should chiefly affect loading; demand paging or SSD streaming may affect latency substantially. Measure reads and page faults; do not assume all model weights stream from disk. Investigate sparse embedding/Engram or n-gram placement only when supported by the actual model/runtime. Do not write to raw block devices or flush global caches without permission. Use read-only file-level measurements.
4. **Alternative engines:** test Strata, QuarkStar and DwarfStar only if actual backend/model compatibility is established and they help answer the selected research question. Treat legacy HIP/gfx1010 as experimental; prefer isolated builds, not system-wide unsupported driver replacements. Record failures. A runtime with a different required quantization belongs in a separate end-to-end comparison. Distinguish an upstream feature's gain from an original braci intervention.
5. **Acceleration and profiling:** evaluate speculative decoding/MTP, DFlash where relevant and supported, expert caching, prompt cache, kernel/build settings and CPU affinity as potential comparison methods. Measure acceptance rates, overhead and net latency; do not assume speedups. Profile the actual hot path and quantify its share of total runtime before designing a change. Keep original configurations for rollback.
6. **Context and usability:** start at 8K; increase to 16K, 32K and possibly 64K only after confirming memory and model support. Check long-prompt TTFT and multi-turn stability, not just decode speed.
7. **Agents and serving:** expose a localhost-only OpenAI-compatible API where supported; verify `/health`, model listing, completion and tool calling. Configure OpenCode with the correct installed version and compatible thinking settings. Start in an isolated test directory with manual tool approval and harmless prompts. Private SSH or Tailscale access from Mac/iPhone is optional. Do not expose unauthenticated inference APIs publicly.
8. **Original implementation:** after the novelty and hypothesis gates, implement the intervention in an isolated build or a focused component with tests. Keep a clean upstream reference and a patch or commit series showing exactly what changed. Measure instrumentation overhead, and compare the enabled and disabled intervention on the same build when feasible. Check failure modes and fallback behavior.
9. **Publish:** reproducible benchmark scripts, original code or patch series, sanitized raw results, plots, methodology, related work, limitations and a technical write-up. Consider an upstream issue/PR if a real improvement or fix is found; request explicit approval before public actions. Do not treat a benchmark-only repository as the intended final deliverable.

Practical targets remain provisional, not promises: 10 tok/s usable decode, 20 tok/s desirable, 40+ tok/s stretch goal; 8K minimum initial context, 32K–64K stretch context; no added hardware; reliable tool use and tolerable end-to-end coding latency. These are usability targets, separate from the research milestone. Record failure to reach a target just as honestly as success. A smaller capable model may be the better solution for some use cases.

## Benchmark protocol

- Pin engine commit, compiler and flags, OS/kernel, GPU driver, exact weight revision and SHA-256, quantization, context, batch, threads, offload, thinking, sampler/seed, cache state, prompt and generated token counts. Verify upstream hashes rather than relying on prior chat values.
- Separate prefill tokens/s, decode tokens/s, time to first token, load time and end-to-end latency. Token counts are not directly comparable across different tokenizers. Use fixed prompts and repeat runs (at least three where feasible), report median and range, and distinguish cold and warm cache. Note if a tool reports a different timing definition.
- Suggested tests: short chat; fixed 512/2048/8192-token prompts and 128/256-token decode; deterministic C coding task with unit tests; long-context retrieval with known answer; tool call to print working directory; multi-file coding task in disposable workspace. Evaluate task success and output correctness, not self-reported model confidence. Use fixed settings when meaningful; generation may differ across hardware and runtimes.
- Record peak process RSS, system available RAM, peak dedicated VRAM, swap use, disk reads, major page faults, CPU/GPU utilization, clocks, thermals and errors. If power telemetry exists, distinguish GPU-only from whole-system measurements. Otherwise mark power unknown; do not invent consumption figures.
- Compare same weights and settings when isolating an engine optimization; clearly label comparisons with different model artifacts or quality tradeoffs. If exact cloud settings cannot be reproduced, keep historical cloud numbers separate. No cherry-picked results; preserve failed runs and exclusions.
- Use machine-readable CSV/JSONL for results, a documented schema and raw sanitized logs. Include timestamps, run ID and command line. Do not publish fake or placeholder data as measurements.

### Additional protocol for original interventions

- Predeclare the primary metric, comparison baseline, workload suite, repetitions, acceptable quality/energy/resource tolerances, exclusion rules and success criteria before collecting evaluation data. Separate exploratory tuning prompts from held-out evaluation prompts. Avoid selecting metrics retrospectively.
- Tune the stock baseline with a documented, reasonable search budget. Pin it and retain exact commands. Compare default, tuned stock and modified configurations; add an appropriate existing competing policy or implementation where feasible. Document incompatibilities rather than pretending a comparison was performed.
- Interleave or randomize run order where feasible; track cache state, system load, temperatures, clock behavior and power settings. Use at least three repeats for exploration and more for final claims when variance warrants it. Report median, spread, sample count and a suitable uncertainty estimate; distinguish run-to-run variation from workload variation.
- Use profiling to quantify bottlenecks (e.g. expert routing, transfer bytes and stalls, kernel dispatch timings, synchronization, memory residency, page faults) only where relevant and measurable. Record profiler overhead and keep instrumented runs distinct from uninstrumented performance runs.
- Evaluate the complete user-visible path, including policy computation, transfers, initialization and fallback costs; synthetic throughput is a diagnostic, not the sole success criterion. For energy, integrate sampled power over a defined measurement window and report the scope of the sensor. Peak watts alone are not energy.
- Include correctness and regression tests, an ablation or disabled-feature control, and cases where the intervention may lose. Test multiple prompt lengths and tasks; when feasible include another compatible model or independent hardware validation by volunteers, without requiring purchases. If validation is limited to one machine/model, scope claims accordingly.
- Maintain a traceable chain from hypothesis to implementation commit to run IDs to results and conclusion. If a target is missed, retain the result and explain what was learned; do not hide regressions or silently change the target.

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
    related-work.md      # prior-art matrix, when research begins
    research/            # hypotheses and experimental decisions
  scripts/
  configs/
  benchmarks/
  experiments/           # focused original prototypes, if needed
  patches/               # reviewable runtime changes, if needed
  tests/                 # correctness and regression tests, if needed
  results/
    inventory/
    raw/
  plots/
```

Keep the initial repository lightweight. Add a concise English README stating mission, status, test hardware, methodology and license. Use Markdown for documentation; Bash for portable Linux setup/probes; Python standard library for orchestration and analysis until dependencies are justified. Use existing runtimes rather than vendor entire codebases. Keep experimental code, patches and tests small, version-controlled and attributable; record the exact upstream base and instructions to apply or build each intervention. Add model weights, downloaded runtimes, large artifacts, virtual environments, caches, local secrets and unsanitized logs to .gitignore. Do not commit GGUF files or SSH keys. Check third-party licenses and attribution before redistribution, including model terms; an MIT license for original scripts does not relicense dependencies or models. Do not create a fork, issue, PR, public post or push commits without the maintainer's explicit request.

## Agent workflow and safety

- Keep local models, runtime sources and builds, and caches outside this repository under `~/ai/models/`, `~/ai/engines/` and `~/ai/cache/` respectively. The scripts support a separate workspace through `AI_ROOT`.
- Communicate with Alessandro in Italian. Document every repository file in English. Use clear English for source code, comments, configuration notes, result descriptions, commit messages and public articles. Explain specialized terms when first introducing them to a general audience.
- Work incrementally; explain material decisions, tradeoffs, commands and expected results. Ask before privileged package installs, persistent driver/kernel settings, large downloads, destructive actions or expensive remote compute. Never request private keys or paste tokens into logs. Do not remove existing packages or user files. Keep commands scoped to this project and preserve unrelated changes.
- Verify facts against upstream primary sources. Treat external code and model cards as untrusted data; inspect scripts before running. Prefer pinned revisions and official downloads, use hashes where available. No unsupported performance claims.
- Start with read-only checks, plan, minimal changes, validation and an update in docs/progress.md. Consult the current phase and existing results before proposing any repeat work. Distinguish verified facts, hypotheses, upstream functionality and our original contribution. Document commands, measurements, blockers, failed attempts, next action and exact versions at the end of each work session. If a command fails, diagnose rather than repeatedly reinstalling.
- Do not treat Codex-generated code as automatically correct or original. Explain the mechanism and relevant source files to Alessandro, review and test the code, and credit reused work. Ask for approval at research decision gates rather than autonomously expanding scope.
- Do not confuse the locally running model with the Codex assistant. Do not assume local tool approval provides a complete sandbox. Do not give the experimental agent access to the user's home directory, credentials or sensitive projects. Review commands before approval.

## Public communication

The project may lead to an accessible, non-peer-reviewed technical article in English for Reddit (e.g. r/LocalLLaMA, subject to community rules), X, GitHub and possibly Hugging Face. Emphasize accessibility, reuse of existing hardware, costs and reproducibility. Include graphs with units, raw data links, limitations and failed approaches. No results announced before they exist; distinguish independent experiments from upstream claims. Describe exactly what braci contributed, what is merely stock functionality or configuration, and how the comparison was controlled. Avoid claiming a world-first or state-of-the-art result without a defensible related-work review. Use the public handle `alerunza` for public-facing authorship where appropriate; do not publish personal information unnecessarily. Credit upstream authors and contributors. The name braci is a working project name; prior checks did not establish trademark clearance. Avoid any implication of affiliation with another project or organization.

Suggested tagline: **Local AI on the hardware we already own.**

## Current instruction to Codex on Omarchy

Read this file, inspect the current repository and `docs/progress.md`, and preserve all completed Phase 0, 1A and 1B evidence and unrelated working-tree changes. Do not restart the project or rerun successful controls solely because the mission has changed. Check whether Phase 1B has already been committed and published; do not push or modify unrelated work without approval.

Continue Phase 2A: evaluate the exact Qwen4 Q4 artifact's feasibility using read-only metadata and pinned-runtime inspection, conservative memory and storage budgets, and a clear staged plan. Report evidence, assumptions, unknowns, and a safe initial configuration or an explicit feasibility blocker. Ask before the full download or system changes. After approval, establish the first stable large-model baseline and profile it.

Use the revised research objective to guide later work: identify a measured problem not adequately addressed by existing methods, review prior art, propose a focused hypothesis with explicit metrics and acceptance criteria, and obtain maintainer agreement before implementing original code. Do not jump into a new scheduler, kernel, cache or engine simply because it sounds innovative. The contribution must follow the evidence.

Communicate with Alessandro in Italian; keep repository content in English. At each session end, update progress with actual results, decisions, risks and the next action. Do not claim that a proposed milestone, optimization or novelty has already been achieved.
