# Related work

## What the evidence changes for braci

**Review date · 2026-12-12.** The 195.33 tokens/s result is a short,
speculative code completion on NVIDIA. The experiment with attention
history in RAM used a different configuration. The closest Qwen4 evidence
for a single RX 5700 XT comes from **HIP**. None of the four reviewed trees
provided a verified Qwara UD-Q4_K_M + Vulkan + gfx1010 result in the
material located here. This leaves an experimental question open.

**Decision.** Keep [Phase 2A](phase-2a.md), the stock runtime and the
[roadmap](roadmap.md). First measure where the target actually waits.
The strongest comparisons are already more demanding than static offload.
Stock llama.cpp has a dynamic expert cache, a routing trace and a cache
simulator. Betelgeuse already considers draft confidence and switching
cost. These mechanisms alone would be insufficient claims of originality.

- [What the RTX 3060 result measures](#what-the-rtx-3060-result-measures)
- [Backend and source audit](#backend-and-source-audit)
- [RX 5700 XT evidence](#rx-5700-xt-evidence)
- [Ranked research questions](#ranked-research-questions)
- [Earlier candidates and papers](#earlier-candidates-and-papers)

### Revisions and licensing

Read-only review of public GitHub trees, selected code, release notes,
benchmark drivers, reports, issues and pull requests. Pinned file links
identify the source inspected. No external build, script or model was run.
Rates below are author or community reports unless explicitly labeled local.

| Repository | Reviewed branch and commit | Release check | Licensing evidence |
| --- | --- | --- | --- |
| [Betelgeuse-AI/Betelgeuse](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/README.md) | main · `ea1ab9d93f8bd603f36e9159850d0fd7743a7071` | [v0.10.0](https://github.com/Betelgeuse-AI/Betelgeuse/releases/tag/v0.10.0) at `c4a4d2fb0e77171046e83e90717ae90d179ae30a`. [Diff to reviewed tip](https://github.com/Betelgeuse-AI/Betelgeuse/compare/c4a4d2fb0e77171046e83e90717ae90d179ae30a...ea1ab9d93f8bd603f36e9159850d0fd7743a7071) changes README and two LoRA scripts | [MIT](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/LICENSE), separate [BasinKV Apache-2.0](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tools/qsa-host/LICENSE.BasinKV) and [Inkling Strata MIT](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tools/inkling2/LICENSE.Strata) notices |
| [DGuckert/llama.cpp-BELLS](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/README.md) | bells-next · `3e7b51576dc86a36a965446366c1970f98a39c4e` | [v1.1.0](https://github.com/DGuckert/llama.cpp-BELLS/releases/tag/v1.1.0) resolves to the same commit | [MIT](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/LICENSE) |
| [stew675/llama-cpp-rdna-boosts](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/README.md) | main · `6f8fea6cd01025572d1dc4480323d3092692e1c4` | [r493 manifest](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/release.json), base `8e821c729`, tag `v19-8e821c729-r493` at `82150883ad3559467cee4d66cbfd221cd1df59a2`. Only the worklog differs at the reviewed tip | [MIT](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/LICENSE) with [NOTICE](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/NOTICE). Two radiance-derived chunked Gated DeltaNet kernels retain [Apache-2.0](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/third_party/radiance/LICENSE) and attribution |
| [agentionai/llama.cpp](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/README.md) | main · `dc255f2a4b6e4211b555b0c05260b2523281f314` | GitHub latest-release endpoint returned 404. Benchmark rows predate the tip | [MIT](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/LICENSE). Check [ROCmFPx origins](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/README.md#L610-L621) and imported shader notices before reuse |

Licenses describe repository files. Verify terms for each borrowed component,
model and draft checkpoint separately. No third-party implementation is
redistributed here.

## What the RTX 3060 result measures

The [hardware page](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/docs/hardware.md#L3-L16) identifies a 12 GB RTX 3060
(SM86), i5-12400, 16 GB single-channel DDR4 and CUDA 13.3. Generic backend
support does not establish support for all specialized paths. The
[summary table](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/docs/benchmarks.md#L3-L21) combines several experiments.

| Result in tokens/s | Actual experiment | What it establishes |
| --- | --- | --- |
| 195.33 peak, **190.03 median**, 181.51–195.33 | [Q3.21](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.21-gsq-optimisation.md), adaptive batched DFlash2, code, 4,096 MiB expert cache, legacy KV | Post-change samples 195.33, 181.51 and 190.03. Before the dispatch change the reported value was already 189.82 |
| 69.07 and 66.19 | Same note, ordinary generation on code, speculation off | Two observations, before 63.94. No paired speedup estimate with uncertainty |
| 149.08, 148.58 and 140.94 | Same note, speculative prose | Prompt choice matters. No representative task distribution |
| 2,325.3 and 2,308.4 | 16K **prefill**, phase microbatch 4,096. At 2,048 the report gives 2,176.9 | A separate input-processing test. Larger batches cut transfers and launches but consumed headroom |
| 128.90 | [Q3.20](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.20-gsq-rco-peak.md) and [Q3.21](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.21-gsq-optimisation.md), host-backed BasinKV, 512K capacity, about 8K populated, 2,560 MiB experts, 64 MiB hot KV | A clean earlier run. Later runs with swapping are flagged. Capacity alone says little about populated latency |
| 1,602–2,033 warm | [Q3.25](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.25-gsq-basin-prefill.md), 8K BasinKV prefill, phase threshold and microbatch both 4,096 | Only 93 MiB free in that row. This fails the proposed braci device margin |

### Reconstructing the protocol

1. **Weights.** [Q3.20](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.20-gsq-rco-peak.md#L1-L22)
   and the [driver](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tests/release-qualification/repro-gsq.py#L1-L27)
   identify GSQ-RCO IQ3_XXS with mixed expert types. The GSQ second shard
   was missing. They supplied a UD-IQ4_XS embedding table via `--ple`.
   [Q3.21](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.21-gsq-optimisation.md#L1-L5) explicitly limits the
   interpretation to throughput. The draft path names MXFP4. The
   [release notes](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/RELEASE_NOTES-0.10.0.md#L7-L11) advertise Sagittarius-A.
   Exact run hashes tying those artifacts together were not established.
   The recommended UD-IQ4_XS has separate historical results of 63.34
   ordinary and 151.48 speculative. Our Qwara UD-Q4_K_M is a third case.
2. **Workload.** The script repeats a supplied Python quicksort example
   twice. It requests 128 output tokens, temperature zero, seed 42 and
   no prompt reuse. [Launch settings](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tests/release-qualification/repro-gsq.py#L53-L84)
   include one sequence, six threads, 512 batch and microbatch, Flash
   Attention, Q4_0 K/V, lazy reads, host expert overrides and a separate
   draft with BF16 K/V and maximum width seven. The script requests
   `-ngl 99 --n-cpu-moe 25`, overrides block 25 up/down and PLE to CPU,
   sets `--load-mode none --lazy-mode on` and enables
   `BEL_EXPERIMENTAL_DFLASH2_BATCH=1` for speculation. Its [CLI defaults](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tests/release-qualification/repro-gsq.py#L177-L184)
   use 2,800 MiB for decode. Reconstructing the table requires an explicit
   4,096 MiB argument. Batched verification checks
   several guesses from one request together. It is not multi-user throughput.
3. **Timing.** [The driver](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tests/release-qualification/repro-gsq.py#L115-L125)
   reads server `predicted_per_second`. In [decode mode](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tests/release-qualification/repro-gsq.py#L150-L175)
   it starts a 4,096-token server for ordinary code, then a different server
   for speculative prose followed by code. That order can warm expert and
   runtime caches asymmetrically. The separate Basin path requests 32
   tokens by default while Q3.20 describes 96. Preserve this discrepancy.
   The reported peak is neither a sustained session measurement nor
   end-to-end task latency.
4. **Attribution.** The three speculative code values average 188.96.
   Reported sampling is too sparse to isolate a threshold effect. The
   [matched ordinary comparison](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.23-gsq-correctness-single-row.md#L6-L18)
   moves from 14.54 to 14.47 ms/token when GSQ cache grows from 2,800 to
   4,096 MiB. Cache capacity alone cannot explain the peak. The
   [hybrid study](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.19-hybrid-scheduler.md#L43-L68)
   reports little gain from CPU sharing and could not confirm the routing
   predictor was active in that profile. Do not attribute the peak to it.
5. **Correctness.** [Q3.22](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.22-gsq-iq3-kernels.md)
   reports corruption after a tempting microbenchmark win. [Q3.23](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.23-gsq-correctness-single-row.md#L46-L60)
   narrows the failure to the IQ3_S up projection and [the CUDA guard](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/ggml/src/ggml-cuda/mmq-few.cu#L1925-L1935)
   excludes routed widths 2–6. The [qualification matrix](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/docs/final-qualification-matrix.md#L20-L36)
   covers rejection and token parity on selected paths. The peak series
   predates the later guard. We lack a run-by-run link between peak timings,
   exact binaries, acceptance traces, output validation and wall energy.
   Parity on a few sequences cannot certify quality across quantizations.

## Backend and source audit

### What is already in the braci baseline

The [local inventory](../results/inventory/2026-12-12.md) reports RADV
NAVI10 on a discrete 8 GiB GPU. Vulkan exposes integer dot products but
reports no acceleration for signed 8-bit or packed signed 4×8. No
cooperative matrix extension was reported. The [local runtime log](../results/raw/20261212T105208Z-vulkan-reference/threads-6.txt)
confirms warp size 32, FP16 enabled, no ReBAR, no BF16 or FP4, integer
dot disabled and no matrix cores. The [Vulkan capability check](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/src/ggml-vulkan/ggml-vulkan.cpp#L5316-L5324)
requires packed signed or mixed acceleration here. Individual buffers and allocations
are limited to just under 4 GiB. Our [Phase 2A budget](phase-2a.md) leaves
5.07 GiB for **all** new device allocations after the reserve. A direct
copy of a 4,096 MiB cache preset would leave about 1.07 GiB for everything
else, even if split into legal allocations.

The [MIT baseline](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/LICENSE) is ggml-org/llama.cpp
`441c2309d1ba6f28b2d493b23e308e68211c081c`. Read the paths separately.

- [Cache eligibility](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1063-L1097) requires a GPU
  layer with its routed experts on the host. Groups reflect tensor layout.
  Ordinary layer offload alone does not demonstrate a working expert cache.
  [ClassLRU](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L45-L50) already combines frequency
  and recency. [Tracing](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1163) and the existing
  [offline tuner](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/scripts/moe-cache-tune.py#L1-L12) are first controls.
  The [stock guide](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/docs/moe-cache.md) distinguishes small decode
  batches from large uploads. The cache defaults to zero. The tuner runs
  two capacities × three CPU shares and replays IDs. Replay estimates
  misses but cannot measure queue stalls.
- **Specific gap to test.** [The stock allocation rule](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1161-L1191)
  divides a device budget in proportion to each group's host weight bytes.
  It does not use group-specific wait times. If fewer than one token's
  experts fit, the group can be skipped entirely. Enabling the route trace
  also disables in-graph lookup. Separate instrumented diagnosis from
  uninstrumented timing and confirm which path ran.
- [Device lookup](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1563-L1598) probes host buffer
  compatibility and assign, book and fill operators. The [CUDA registry](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/src/ggml-cuda/internal-ops.cu#L667-L669)
  has these operators. No corresponding registration was found under
  `ggml/src/ggml-vulkan` at this pin. The [host path](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1880-L1910)
  can issue asynchronous fills. [Graph construction](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-moe-cache.cpp#L1973-L2000)
  checks support for indexed expert multiplication. Confirm active groups,
  transfer sizes, fallback and actual compute placement on device before
  attributing a speed difference to a cache.
- Stock has [DFlash2 machinery](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/common/speculative.cpp#L1660-L1750) and
  [Qwen4 model code](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L345-L357). Check the exact
  tokenizer, draft conversion, target hidden states and rollback. Open
  [PR 33695](https://github.com/ggml-org/llama.cpp/pull/33695) addresses
  Qwen4-specific integration (reviewed head `a659fb2e6456dc0390f723425e8516f10fdd5a1f`).
  Having both model names in the tree is insufficient evidence of compatibility.

### Betelgeuse

**Speculation.** A [draft network](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/src/models/dflash2.cpp) proposes several
tokens from target features. The [proposal logic](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/common/speculative.cpp#L1630-L1748)
and [server cost model](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tools/server/server-context.cpp#L1757-L1859)
model how far the accepted prefix is likely to extend. It multiplies draft
confidences and applies a depth correction to estimate prefix survival. Summing survival probabilities
plus the target token gives expected progress. The server weighs this against
remaining time by width and the cost of switching, with ordinary decoding
as an option. Include draft time when measuring the complete cycle.
It updates timings within bounds around initial values. Reusing these bounds
could reject valid Navi 10 measurements. The policy is portable. The
[verification path](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tools/server/server-context.cpp#L2638-L2665) must
also restore recurrent state on rejection. Test forced rejection at every
position, EOS, subsequent turns and greedy logits against a target-only run.
A draft that evicts experts can cost more than it saves.

**Experts and prefill.** [Cache policy](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/src/llama-moe-cache.cpp#L30-L35)
shares the ClassLRU design with stock. [Predicted fills](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/src/llama-moe-cache.cpp#L298-L366)
enter at low priority. The [optional oracle](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/src/llama-moe-cache.cpp#L1212-L1264)
is a separate choice. On the GSQ workload the authors report a crash
from indexing devices by layout group instead of device. Their [fix](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.20-gsq-rco-peak.md#L15-L21)
is a reminder to test multiple layouts even with one GPU. [Copy hooks](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/src/llama-moe-cache.cpp#L806-L823)
use [CUDA streams and events](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/ggml/src/ggml-cuda/ggml-cuda.cu#L3208-L3265).
A Vulkan implementation would need bounded host staging, synchronization
before consumption and before slot reuse, and evidence of actual overlap.
Two queues alone cannot establish that copies hide behind compute.
[Q3.21 profiling](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/research/qwen4/q3.21-gsq-optimisation.md#L6-L39)
shows why this matters. At microbatch 2,048, mixed formats raised launches
from 25,120 (historical UD) to 40,515. Doubling the GSQ
microbatch halved streamed data from 53.98 to 26.99 GiB and transfers from
600 to 300. Dispatch and dequantization were also material. CUPTI time covers
GPU activity and cannot be summed with overlapped host work.

**Attention history.** [Qwen4 integration](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/src/models/qwen4exp.cpp#L930-L945)
explicitly gates host KV on CUDA. The [row store](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tools/qsa-host/README.md)
and [kernels](https://github.com/Betelgeuse-AI/Betelgeuse/blob/ea1ab9d93f8bd603f36e9159850d0fd7743a7071/tools/qsa-host/qsa-host-store.cu#L86-L192) retain quantized
K/V history in RAM, a hot block pool on device and optional disk overflow.
The default uses pageable history and explicit copies through staging.
Selected rows are gathered for Flash Attention. The indexer and recurrent
state remain separate. The path assumes one KV stream and a specific Qwen4
layout. Q4_0 and NVFP4 have different arithmetic. A Vulkan port would need
packing, selection, lifetime tracking, dirty writeback and invalidation
tests. Context shifting and state serialization are restricted upstream.

Keep four costs distinct. Experts are reused model weights. The 10.73 GiB
PLE table is immutable and sparsely read by n-gram index. KV history grows
with context. Prefix reuse skips computation for repeated inputs. At 8K
the [local estimate](phase-2a.md) for ordinary K and V is only 160 MiB
out of 263.09 MiB of hybrid state. Moving those rows cannot recover
gigabytes at this length and would add traffic to a shared link.

### DGuckert BELLS

[Supported builds and benchmarks](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/README.md#L48-L88) include Vulkan,
HIP and CUDA build instructions. The quoted Qwen3.6-35B Q4 comparison
(32.5 to 60.9 tokens/s) uses a 12 GB RTX 3060, 32 GB DDR4 and a CPU-expert
baseline. The A10G comparison with Strata combines MTP, staging and
requantized dense weights. Neither isolates the benefit over tuned stock
on Navi 10. [Qwen4 source](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/models/qwen4exp.cpp) exists, but Qwen4
is absent from the [tested and tuned list](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/README.md#L130-L141).

- [Backend selection](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/llama-context.cpp#L673-L703) and an optional
  [second backend](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/llama-context.cpp#L753-L771) provide a concrete
  path to test. [Slot eviction](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/llama-bells.cpp#L258-L318) protects
  current and anticipated use. [Prefetch](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/llama-bells.cpp#L3107-L3269)
  and [copy ordering](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/llama-bells.cpp#L1717-L1751) use ggml primitives.
  Inspect [Vulkan uploads](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/ggml/src/ggml-vulkan/ggml-vulkan.cpp#L13225-L13290)
  and [events](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/ggml/src/ggml-vulkan/ggml-vulkan.cpp#L15998) for actual
  overlap. The [secondary victim cache](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/README.md#L145-L158) requires an
  idle second GPU. Cache requantization changes the numerical comparison.
- [Prompt staging](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/src/llama-bells.cpp#L1041-L1069) checks the same
  gate/up/down tensor presence, shapes and types across participating
  layers. It can return false. The [gather hook](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/ggml/src/ggml-cuda/ggml-cuda.cu#L6054-L6088)
  is CUDA-specific in this tree. Budget for [host gathering](https://github.com/DGuckert/llama.cpp-BELLS/blob/3e7b51576dc86a36a965446366c1970f98a39c4e/README.md#L246-L252)
  on Vulkan. Two staging sets also require a second backend and events.
- **Local cross-check.** Summing the routed matrices in each trunk block of
  the [Qwara directory](../results/inventory/2026-12-12-qwen4-q4.json)
  gives 448 MiB for blocks 0–7, 464 MiB for 8–31 and 562 MiB for 32–39.
  Divide by 256 to get 1.750, 1.8125 and 2.1953125 MiB per expert,
  respectively. A single uniform staging layout cannot cover all three
  unchanged. Check which blocks actually participate, any repacking and
  fallback logs. This constraint applies to prompt staging alone. Equal
  byte totals within a group would still require a type and shape check.

### stew675 RDNA boosts

This is a [patch stack with a hardware matrix](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/README.md#L105-L139),
primarily for HIP via ggml-cuda. The matrix emphasizes gfx12 and gfx11
with some gfx1030 coverage. The name RDNA does not imply a gfx1010 build.
[Block 0006](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/0006-rdna-boosts-block-0006-the-MoE-family-MMB-quantized.patch#L369-L378) distinguishes hardware without WMMA.
The [maintenance notes](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/README.md#L971) already track upstream
RDNA 1 matrix-vector work.

- [Expert slabs and admission](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/0008-rdna-boosts-block-0008-the-expert-cache-engine-slab.patch#L3050-L3100) and the [adaptive MTP
  credit bucket](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/0013-rdna-boosts-block-0013-the-MTP-draft-family-adaptive.patch#L422-L452) are prior art. A full acceptance adds
  credit, a shortfall drains it. MTP uses a prediction head in the target,
  unlike an external DFlash2 checkpoint. Both need target verification.
- [Qwen4 hyper-connection fusion](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/0010-rdna-boosts-block-0010-the-qwen4exp-hyper-connection.patch) and [streamed KV](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/0014-rdna-boosts-block-0014-the-streamed-KV-the-growable.patch)
  provide algorithms to study. HIP kernels, wave intrinsics and memory
  management need backend-specific implementations. The [UMA expert
  store](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/patches/0015-rdna-boosts-block-0015-the-UMA-GTT-expert-store-and.patch) assumes shared memory economics that a discrete GPU
  over PCIe does not have.
- The [four-workload study](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/benchmarks/2026-12-01-r400-mtp-4axis.md)
  compares MTP on/off in one build, three devices, Qwen3.8-27B Q8 and
  two KV formats. It separates acceptance logging from text runs. The
  [Qwen4 Q8 floor study](https://github.com/stew675/llama-cpp-rdna-boosts/blob/6f8fea6cd01025572d1dc4480323d3092692e1c4/benchmarks/2026-12-08-qwen4exp-hc-q8-floor.md)
  interleaves TG128 runs with five repetitions and measures WikiText logit
  divergence against Q8. Its quantizer changes hyper-connection weights
  to unlock fusion. Treat that as a different artifact even when both
  filenames say Q4_K_M.

### agentionai Vulkan fork

This is the most direct Vulkan shader reference of the four. The
experiments target **Strix Halo / Radeon 8060S** with shared memory.

- [Adaptive length](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/common/speculative.cpp#L165-L227) uses a per-sequence
  moving average of accepted tokens (weight 0.25), rewarding full acceptance
  and bounding the result. Check the [MTP-specific override](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/common/speculative.cpp#L1968-L1978)
  before assuming the same controller was active. This logic can run on a CPU.
- [Host specialization](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/ggml/src/ggml-vulkan/ggml-vulkan.cpp#L1447-L1485)
  and [tile layout](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/ggml/src/ggml-vulkan/vulkan-shaders/mul_mm.comp#L182-L192)
  reduce shared-memory bank conflicts. Automatic padding of two on RADV
  requires cooperative matrices, driver ≥25.3 and tile depth ≥32.
  Our missing extension rules out that selection. The default here is four.
  [Wave32 retiling](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/ggml/src/ggml-vulkan/ggml-vulkan.cpp#L2516-L2545)
  checks subgroup size control. The dense option also needs a starting
  subgroup wider than 32. The control reported 32. Inspect the active shader before varying workgroup
  shape. Forcing a matrix path or copying tuning constants is unjustified.
- The [driver](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/bench/spec_bench.py) and [FP4 data](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/bench/results-fp4-headline.jsonl)
  show one row per policy and prompt at depth zero with 300 generated tokens.
  Adaptive Qwen3.8-27B ROCmFP4 reaches 65.57 tokens/s at 95.88% acceptance
  on JSON and 26.14 at 44.16% on prose. The authors report [55.0 on the
  everyday power profile](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/README.md#L76-L82) for structured output.
  These involve a specialized weight format and a short burst.
- Their [matched K-quant comparison](https://github.com/agentionai/llama.cpp/blob/dc255f2a4b6e4211b555b0c05260b2523281f314/README.md#L122-L135) uses a discarded
  warmup, three repetitions and reversed arm order. Dense depth-zero PP2048
  improves 13.0% while TG64 falls 0.7%. Reuse this separation by phase and
  context depth. The reported prefill gain cannot predict decode speed.

## RX 5700 XT evidence

PP means processing input tokens. TG means generating tokens. Rows differ in
model, memory, OS, backend, prompt and timing method. Read each horizontally.

| Evidence on gfx1010 | Experiment and result in tokens/s | Boundary |
| --- | --- | --- |
| [braci Phase 1B](vulkan-baseline.md), measured locally | Linux RADV, Qwen2.5-Coder-0.5B Q4_K_M fully offloaded. Median TG128 362.55 across three runs | Confirms Vulkan execution. Both longer lookups failed on both placements. No Qwen4 run |
| [PolyStrata Qwen4](https://github.com/simplexai-labs/PolyStrata/blob/0903bdb96a62a24317eb1bc441ce70f952f44546/docs/models/qwen4.md#L276-L327), reported | Windows 11, ROCm 7.2, 3600X, 32 GB, 8 GB GPU. UD-IQ4_XS, Q8_0 KV, 262,144 capacity, 6,000 input tokens. SDWA byte selection in the INT8 path took PP from 206 to 451 | Closest system. Replaces half-precision products with quantized activation math. Check accuracy independently. HIP instruction selection cannot be assumed in SPIR-V |
| [PolyStrata staging](https://github.com/simplexai-labs/PolyStrata/blob/0903bdb96a62a24317eb1bc441ce70f952f44546/docs/models/qwen4.md#L300-L308), reported | Same hardware class and 6K prompt. Separate comparison of host gathering into alternating pinned buffers and early upload. PP 493.3–493.8 to 551.8–552.6, three interleaved runs per arm, same output tokens | Strong reason to measure idle time. Different starting point from the INT8 test. Do not multiply gains or apply them to TG |
| [PolyStrata sparse attention](https://github.com/simplexai-labs/PolyStrata/blob/0903bdb96a62a24317eb1bc441ce70f952f44546/docs/models/qwen4.md#L310-L327), reported | 157,755 input tokens and 16 output tokens. Tiled scoring and coalesced selection took PP from 462.6 to 589.5 | Synchronized instrumentation. Check [dispatch conditions](https://github.com/simplexai-labs/PolyStrata/blob/0903bdb96a62a24317eb1bc441ce70f952f44546/engine/src/poly/qwen4.cu#L3061-L3108). Outside the planned 8K workload |
| [Strata issue 8250](https://github.com/Niko1221/Strata/issues/8250), user report | HIP build `9dd6ab81c0b82d2415182e2d5fc325765763b96f`, Ubuntu, i7-11700K, **123 GiB RAM**, Compact .strata + Q4 PLE, Q4_0 KV. At 8K capacity, about 43 decode and 180 PP | A single request via server metrics, changing prompts at other capacities. Different pack. [64K crash report](https://github.com/Niko1221/Strata/issues/8255) limits stability claims |
| [llama.cpp issue 30039](https://github.com/ggml-org/llama.cpp/issues/30039), user report | Windows 10 Vulkan, Qwen3.5-9B hybrid Q4_K_M, 10,890 input, 8 output. b10455 to b11429 took PP from 269.7 to 151.6 and TG from 44.5 to 44.3 | Interleaved cold starts. Small TG sample. [Independent follow-up](https://github.com/ggml-org/llama.cpp/issues/30039#issuecomment-6392425873) distinguishes 4K from long prompts. No proof this regression affects our revision |
| [HIP PR 32389](https://github.com/ggml-org/llama.cpp/pull/32389), merged as [e3c3f66](https://github.com/ggml-org/llama.cpp/commit/e3c3f666a4ca1ca9994adea6a2b7f72a9746482a) | Qwen2.5-7B Q4_K_M TG128 52.3 to 57.8. One warp per block for one column in quantized matrix-vector multiplication | [Already in stock HIP code](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/src/ggml-cuda/mmvq.cu#L585). Reporter used a ROCr workaround. No equivalent Vulkan result established |
| [HIP PR 32390](https://github.com/ggml-org/llama.cpp/pull/32390), closed unmerged | Same model family, PP512 288 to 358–371 with packed 16-bit arithmetic for selected quantized matrix products | Per-type overflow bounds matter. No TG improvement claimed. Exclusions include Q8_0 and IQ4_NL |

PolyStrata snapshot `0903bdb96a62a24317eb1bc441ce70f952f44546`
([MIT](https://github.com/simplexai-labs/PolyStrata/blob/0903bdb96a62a24317eb1bc441ce70f952f44546/LICENSE)). Its [AMD notes](https://github.com/simplexai-labs/PolyStrata/blob/0903bdb96a62a24317eb1bc441ce70f952f44546/docs/AMD_HIP.md#L848-L865)
credit community contributions and also give **two-card** results. Keep
those separate. Our [inventory](../results/inventory/2026-12-12.md) shows
no local HIP dispatch test. A working community build elsewhere does not
establish installed or officially supported ROCm on this host.

### Existing work to check before proposing a patch

GitHub status as observed on 2026-12-12. Recheck heads, merges and release
inclusion at proposal time. A merged change can still postdate our pin.

- **Expert capacity and stalls.** [33327](https://github.com/ggml-org/llama.cpp/pull/33327)
  and [31139](https://github.com/ggml-org/llama.cpp/pull/31139) address
  allocation limits. [32076](https://github.com/ggml-org/llama.cpp/pull/32076)
  targets synchronization, [34267](https://github.com/ggml-org/llama.cpp/pull/34267)
  in-graph CPU work and [33473](https://github.com/ggml-org/llama.cpp/pull/33473)
  scratch reuse. [34454](https://github.com/ggml-org/llama.cpp/pull/34454)
  proposes direct writes on host-visible buffers. The local device has a
  256 MiB CPU-visible VRAM window and an active 8 GT/s ×16 link. Identify
  the actual memory type before estimating the benefit.
- **Vulkan dispatch.** Review [33745](https://github.com/ggml-org/llama.cpp/pull/33745)
  for expert fusion, [34291](https://github.com/ggml-org/llama.cpp/pull/34291)
  for emulated dot products on GCN and [25666](https://github.com/ggml-org/llama.cpp/pull/25666)
  for speculative-width dispatch. [31764](https://github.com/ggml-org/llama.cpp/pull/31764)
  adds scalar IQ4_NL matrix multiplication. Our large IQ4_NL table uses
  selected rows, so a matrix-product speedup may bypass it entirely.
  [33123](https://github.com/ggml-org/llama.cpp/pull/33123) fixes RDNA 1
  detection on Windows. Establish the device path separately on RADV.
- **Qwen4 attention.** [34419](https://github.com/ggml-org/llama.cpp/pull/34419)
  and [34421](https://github.com/ggml-org/llama.cpp/pull/34421) already
  address short rows and top-k selection. [28507](https://github.com/ggml-org/llama.cpp/pull/28507)
  explores scalar Flash Attention staging on AMD. Separate these kernel
  costs from history transfers.

## Ranked research questions

Priority favors a feasible, falsifiable test on our machine. Originality
rates the room for a distinct contribution **if** a gap survives profiling
and a targeted literature search. Impact is conditional on the cost taking
a material fraction of elapsed time. These are hypotheses.

| Rank and question | Feasibility | Originality potential | Impact potential | First discriminating test and reason to stop |
| --- | --- | --- | --- | --- |
| 1 · Can a byte of VRAM save more waiting time in one expert layout than another? | High for diagnosis, medium for implementation | Medium | High for TG if fills block decode | Compare measured exposed stall saved per resident MiB by layout against stock ClassLRU, tuned splits, touch admission and BELLS. Stop if copies overlap, groups never compete, or ordinary tuning closes the gap |
| 2 · Does Vulkan choose the wrong computation for narrow routed batches on Navi 10? | Medium | Low to medium | Medium to high if kernels dominate | Hold IDs and tensors fixed at 1–8 columns. Compare active dequantization, indexed products and supported scalar alternatives by type. Check logits and timing including dispatch. Stop if an existing patch resolves it or the kernel is off the critical path |
| 3 · Can speculative width depend on expert misses as well as acceptance? | Low until a verified draft fits | Medium to high | High for predictable tasks, possible regression elsewhere | Test whether recent cold bytes and queue waits predict verification cost beyond width, confidence and switching time on held-out traces. Stop if no incremental predictive value, rollback fails, or the draft displaces too many weights |
| 4 · Do duplicate PLE page reads evict useful expert pages? | High for diagnosis | Low without a demonstrated interaction | Medium for startup or TTFT | Count unique rows, pages, major faults, reads and stalls cold and warm. Compare stock prefetch and [PolyStrata issue 508](https://github.com/simplexai-labs/PolyStrata/issues/508). Stop if reads are cached or adequately hidden |
| 5 · Would a host KV tier free enough device memory to offset transfers? | Low | Low for a port | Low at 8K | Revisit only if populated longer contexts make attention history the binding cost. Compare ordinary and supported quantized KV first. Stop if useful capacity or task latency does not improve |

### How to falsify the first two hypotheses

1. **Finish Phase 2A first.** Recheck the stock loading path, graph sizing,
   RAM, VRAM and swap margins. Preserve the download hold. Then follow
   Phases 2B–4 for the safe run, tuning and profiling. Freeze the best
   eligible unchanged configuration. Record when a requested path falls
   back or lacks telemetry.
2. **Measure exposed cost.** For one sequence at 8K capacity, separate
   prompt processing, first token and steady decode. Group routes by layer,
   layout and width. Record misses, bytes, host preparation, upload, wait,
   compute, peak working set and faults. Time the critical path, counting
   overlap once. Compare tracing on/off. A hit-rate change with no reduction
   in waiting time does not support a latency claim. If multiple layouts
   are eligible, replay a fixed total budget with a small allocation shifted
   between groups. Fit the stall model on tuning prompts only. Require a
   difference on held-out traces after accounting for displaced hits and
   skip thresholds. Any replay gain still needs a later real timing test.
3. **Isolate one variable.** Keep hashes, placement, KV, prompts, sampling
   and total memory budget fixed. Use paired interleaved runs and separate
   cold and warm results. For a later speculative comparison include
   draft-off, fixed widths and existing adaptive controls. Record accepted
   prefix lengths, rejected work, draft time, verification, rollback and
   committed output per wall second. Evaluate code, free prose, structured
   calls and retrieval separately.
4. **Apply the [evaluation protocol](methodology.md).** At fixed work,
   20% higher throughput means saving at least 1 − 1/1.2 = 16.67% of
   baseline elapsed time **net**. A smaller exposed cost cannot reach that
   target alone, even if eliminated. Report task success, uncertainty,
   latency tails and energy per successful task where available. Label GPU
   telemetry separately and leave unmeasured whole-system energy unknown.
   Seek approval for a specific proposal before any runtime change.

### Review scope and reproduction

Search the pinned trees and GitHub issue and PR indexes for `gfx1010`,
`Navi 10`, `5700 XT`, `RDNA1`, `Vulkan`, `Qwen4`, `DFlash2` and
`moe cache`, including closed work. For a public source check, substitute
the repository, commit and relative path from a pinned link.
The following example inspects text without executing third-party code.

```bash
repo=Betelgeuse-AI/Betelgeuse
rev=ea1ab9d93f8bd603f36e9159850d0fd7743a7071
path=research/qwen4/q3.21-gsq-optimisation.md
curl -fsSL "https://raw.githubusercontent.com/$repo/$rev/$path"
git -C "$HOME/ai/engines/llama.cpp" grep -n -i 'moe_cache' \
  441c2309d1ba6f28b2d493b23e308e68211c081c -- src/llama-moe-cache.cpp \
  ggml/src/ggml-cuda/internal-ops.cu ggml/src/ggml-vulkan
```

The review samples relevant paths and public reports. Search indexes and
issue comments change. Unindexed branches, private runs and other model
packs may exist. Absence of a matched public result is an evidence gap.
It cannot establish that an implementation is new.

## Earlier candidates and papers

The [source register](sources.md) records the initial pins and compatibility
checks. Only llama.cpp has run locally, and only on the small control.

| Work and evidence | Problem and approach | Scope and remaining comparison |
| --- | --- | --- |
| [llama.cpp 441c230 · Qwen4](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L1473-L1498), source inspection | Large embedding table. Hash the input, prefetch selected rows and gather them from mapped storage | Stock reference for this GGUF. Local page reuse, stalls and Vulkan coverage are unknown. Any storage proposal must compare with this path |
| [Strata 7db5058](https://github.com/Niko1221/Strata/blob/7db50583baa0cb355bcb156cd51651260c771546/README.md), upstream guide | Hybrid inference and placement on older GPUs | The gfx1010 recipe uses a different HIP stack. Check model packs and record a separate end-to-end comparison if weights differ |
| [QuarkStar dc61b6e](https://github.com/Ninnix/q36/blob/dc61b6e2d637cf9d299949ece1254832a90d21c3/docs/MODELS.md), model documentation | Qwen4 inference with a specialized layout and separate embedding table | BC-250 tuning and a Q8_0 table complicate attribution. Generic Vulkan on Navi 10 remains untested |
| [DwarfStar 68112aa](https://github.com/antirez/ds4/blob/68112aaa8e8edefd8657d7f7a648c8f98666ed12/README.md), upstream guide | Specialized inference and memory management | Documented AMD path uses Strix Halo. No verified Qwara Q4 and gfx1010 pairing here |
| [MoE-Infinity, Xue et al., v3](https://arxiv.org/abs/2401.14361v3), paper abstract | Expert reuse under limited GPU memory. Activation traces guide replacement and prefetch | Reports DeepSeek and Mixtral experiments. Check actual routing locality on the target before considering expert caching. Embedding rows and routed experts are distinct |
| [Fiddler, Kamahori et al., v3](https://arxiv.org/abs/2402.07033v3), paper abstract | CPU/GPU execution choices for MoE inference with constrained GPU memory | Relevant to placement and transfer overhead. Recheck the implementation, model formats and AMD backend before comparison |

No unresolved gap has been established. After profiling, narrow this matrix
to the measured problem. Inspect implementations, releases, issues and open
or unmerged pull requests as well as papers. Record dates, revisions, hardware,
actual comparisons and limitations. A missing feature in one checkout alone
cannot establish novelty.
