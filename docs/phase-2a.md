# Phase 2A · Can Qwen4 Q4 fit on this machine?

**Decision on 2026-12-12 · Hold the full download and inference.** Disk
space is sufficient. With the current desktop load, a fully populated
first mapping would leave only 1.03 GiB before other allocations. We cannot
yet bound startup and compute memory within the proposed reserves. A
different stock loading mode merits a sizing check. This is a feasibility
screen, with no measured Qwen4 throughput or original intervention.

## What we verified

Run ID `qwen4-q4-directory-20261212-01`. The [pinned Qwara artifact](sources.md#weight-manifests)
is the community UD-Q4_K_M variant at `987ba302abee8db97868336d394f06eb517776a1`.
The revision-specific [manifest](https://huggingface.co/api/models/Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF/revision/987ba302abee8db97868336d394f06eb517776a1?blobs=true)
agrees with the recorded sizes and upstream SHA-256 values. Full-file
verification remains pending. Identity with the historical cloud copy
cannot be established from its filenames alone.

The [inspection script](../scripts/inspect-qwen4.py) reads only the two
aligned GGUF v3 prefixes. It requires HTTP 206 with the exact range and
total, caps the read, checks locally observed prefix digests, and verifies
every tensor offset against its shape and [encoded block size](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/gguf-py/gguf/constants.py#L7875-L7905).
The [JSON inventory](../results/inventory/2026-12-12-qwen4-q4.json)
contains selected metadata, tensor counts by format, the largest tensor
and encoded bytes by group. Numeric group keys are zero-based block IDs.
`routed_expert_bytes` counts only names containing `_exps.`, excluding
routers and shared experts. Prefix digests cover metadata only.

| Part | Inclusive byte range | Tensor count | File bytes | Directory including padding |
| --- | --- | ---: | ---: | ---: |
| 00001 | 0–11006559 | 911 | 23,664,328,800 | 11,006,560 |
| 00002 | 0–191 | 1 | 11,520,258,240 | 192 |

During discovery, an 8 MiB prefix ended inside tokenizer data. A bounded
12 MiB probe located the directory end and included a small amount of
payload discarded in memory. The reproducible requests above end exactly
before the weights. We saved no GGUF files.

### Model structure and demand loading

- The first directory declares `qwen4exp`, 41 blocks including one NextN
  prediction block. The ordinary trunk has 30 recurrent and 10 full-attention
  blocks. The router selects 8 of 256 experts. The 40 trunk blocks contain
  20.64 GiB of weights, including 18.77 GiB of routed expert matrices.
  Routing sparsity alone cannot predict page residency or transfer volume.
- [NextN handling](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model.cpp#L4299-L4318)
  skips block 40 when multi-token prediction (MTP) is disabled. Excluding
  that block (566.37 MiB) and directory bytes leaves 21.48 GiB of part 1
  tensors including input and output weights. The file still includes MTP.
- Part 2 consists entirely of `per_layer_token_embd.weight` plus its header.
  Its 160,003,584 IQ4_NL rows each store 128 values in 72 bytes. The
  16 head ranges cover 160,003,086 rows. The [loader](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L200-L219)
  allows the extra 498 padding rows. The table belongs to block 1.
  [Qwen4 code](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L1400-L1498)
  hashes n-grams, producing (3 − 1) × 8 = 16 row indices per input token.
  It [gathers those rows](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L1536-L1554).
  At most two 4 KiB pages per row intersect the requested bytes. For
  256 tokens this gives at most 32 MiB of directly referenced pages,
  or 1 GiB for 8,192 tokens. This bound excludes additional reads,
  readahead, other requests and prior cached pages.
- The [model](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp#L209-L220)
  marks this tensor for [lazy CPU mapping](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.cpp#L1177-L1212).
  Auto mode checks a 4 GiB threshold. Explicit lazy mode requires mmap support.
  The [stock prefetch path](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-impl.cpp#L22-L40)
  already requests selected host rows. On Linux it [merges page ranges](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-mmap.cpp#L1065-L1135)
  and advises the kernel with `MADV_WILLNEED`. This does not guarantee
  residency, cache hits or low latency. Confirm the lazy-read and prefetch
  log entries and measure faults, reads and stalls during a real run.

## Memory and storage screen

Host sample at 2026-12-12 11:18:31 UTC, sequential probes on a live desktop.
The [original inventory](../results/inventory/2026-12-12.md) remains unchanged.

| Resource | Observation | Planning implication |
| --- | --- | --- |
| Btrfs on NVMe | 213,233,987,584 bytes available | 198.59 GiB free, 165.82 GiB after one complete copy. Avoid duplicate downloads and caches |
| RAM | MemAvailable 24,194,724 KiB, swap used 0 | 23.07 GiB available, 20.07 GiB after preserving 3 GiB |
| Dedicated VRAM | 8,573,157,376 bytes total, 1,806,622,720 used | 6.30 GiB global headroom including desktop effects |
| Main Vulkan heap | 6,514,851,840 bytes budget, zero usage by probe | 6.07 GiB before a 1 GiB reserve, 5.07 GiB for all new allocations |
| Other device-local heap | 37,888,000 bytes budget | Separate small window. Do not add to the main budget. Check each allocation against the 0xfffffffc byte limit |

**Startup risk.** With `--load-mode mmap`, [initialization](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model.cpp#L2015-L2032)
requests prefetch. The [loader](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.cpp#L1592-L1615)
passes lazy ranges per file. On the ordinary non-NUMA [Linux path](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-mmap.cpp#L710-L748)
part 1 has no lazy range and can use `MAP_POPULATE`. If all 22.04 GiB
are resident together, the arithmetic remainder is 23.07 − 22.04 = 1.03 GiB.
Clean file pages may be reclaimed and MemAvailable includes reclaimable
memory. This is a conservative pressure scenario, not a prediction of the
kernel counter. GPU offload does not eliminate this startup scenario.

### Estimated context at 8,192 tokens

Assume one sequence, no MTP, no rollback snapshots or replay, FP16 K/V,
and FP32 recurrent state. The [layer filters](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model.cpp#L3485-L3552)
separate full attention from recurrent layers. These are tensor payloads
before backend padding, graph memory and runtime overhead.

| Component | Calculation in bytes | MiB |
| --- | --- | ---: |
| Attention keys and values | 10 × 8192 × 2 KV heads × (256 + 256) × 2 | 160 |
| [Indexer keys](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-memory-hybrid-idx.cpp#L50-L71), raw and pooled | 10 × 8192 × 128 × 2 slots × 2 | 40 |
| [Recurrent state](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-hparams.cpp#L208-L290) | 30 × 4 × (3 × (4096 + 2 × 16 × 128) + 128 × 4096) | 62.8125 |
| [Embedding convolution history](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-memory-recurrent.cpp#L139-L147) | 4 × (4 − 1) × 3 × 4 × 2048 | 0.28125 |
| **Total** | | **263.09375** |

### Candidate placements, before extra allocations

For one GPU with no tensor overrides, the [placement code](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model.cpp#L1949-L1978)
starts at block `42 − ngl`. Count the output group, skip the unloaded
NextN slot and keep the input on CPU. Sum the corresponding JSON groups.
Actual backend fallback, repacking and allocator overhead are unknown.
Remaining columns subtract **only** these weights and the two reserves.

| Requested GPU layers | Active trunk blocks on GPU | CPU weights GiB | GPU weights GiB | RAM remaining GiB | Main heap remaining GiB |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0 | none | 21.48 | 0.00 | −1.40 | 5.07 |
| 6 | 36–39 | 18.59 | 2.89 | 1.48 | 2.18 |
| 7 | 35–39 | 18.00 | 3.48 | 2.08 | 1.59 |
| 8 | 34–39 | 17.40 | 4.07 | 2.67 | 0.99 |
| 10 | 32–39 | 16.21 | 5.27 | 3.86 | −0.20 |

**Sizing candidate only.** Check `-ngl 7`, six threads, batch and microbatch
64, one 8K sequence, FP16 KV with layer-local placement, Flash Attention
off, MTP off, lazy mode on and automatic fit off. Budget at most 128 input
and 128 generated tokens for the first check. This leaves 216.81 MiB of
context on CPU and 46.28 MiB on GPU if placement holds.

- Allow for transient copies and download only once. The largest part 1
  tensor is 515.31 MiB. A [Vulkan upload](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/src/ggml-vulkan/ggml-vulkan-buffers.cpp#L530-L629)
  can stage a full transfer in host memory. The [non-mmap loader](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.cpp#L1748-L1772)
  may use four 1 MiB buffers for asynchronous reads when supported, or
  [fall back to tensor staging](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.cpp#L1980-L2018).
  One full copy is a scenario, not an upper bound.
- Subtracting one such host copy, both directories, host context and 32 MiB
  of table pages leaves about **1.32 GiB host** beyond the reserve.
  After GPU context, **1.54 GiB device** remains beyond its reserve.
  Those amounts must cover compute buffers, possible additional copies,
  tokenizer and graph structures, driver allocations and other growth.
  Even one FP32 score array of 64 × 8192 × 16 would cost 32 MiB if
  materialized. Allocation lifetimes and simultaneous scratch requirements
  remain unknown. The small-model control cannot size this graph.

## Next decision

1. Recheck budgets. Evaluate stock `--load-mode none --lazy-mode on` as
   a candidate to avoid eager mapping of ordinary weights. The [loader](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.cpp#L1592-L1615)
   can map lazy ranges independently, with [separate lazy buffers](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model.cpp#L2067-L2074).
   Non-lazy weights may then occupy non-reclaimable process memory while
   file cache and upload buffers coexist. Verify the actual path and cost.
2. Check graph sizing before any inference. The upstream [fit utility](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/tools/fit-params/fit-params.cpp)
   has a `--fit-print on` path using [no-allocation estimation](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/common/fit.cpp#L61-L101).
   It is absent from both control tool sets. The [file loader](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.h#L38-L48)
   checks each tensor against the actual file length even during sizing.
   The two prefixes alone cannot be passed to this utility as model files.
   Do not substitute fabricated weights. Its estimates cannot certify peak
   RSS or page residency. Seek approval for acquisition and sizing separately
   from a load test after reviewing the memory assumptions.
3. No full Q4 download without approval. Verify both SHA-256 values after
   acquisition. Only proceed to Phase 2B if startup and execution both
   respect the reserves with a credible bound. Check actual tensor placement,
   cache sizes, lazy access and output. Stop on lost margins, swap growth,
   sustained paging, allocation or driver errors, or an unresponsive desktop.
   Otherwise defer Q4 and assess a verified smaller artifact as a distinct
   baseline. Do not mount secondary drives or change system settings.

## Reproduction

From the repository root with Python 3.14.10 and the clean llama.cpp checkout
at `441c2309d1ba6f28b2d493b23e308e68211c081c`. The first pipeline makes two
bounded HTTPS requests. The remaining probes read local state.

```bash
set -o pipefail
python3 -B scripts/inspect-qwen4.py | diff -u results/inventory/2026-12-12-qwen4-q4.json -
git -C "$HOME/ai/engines/llama.cpp" rev-parse HEAD
git -C "$HOME/ai/engines/llama.cpp" status --short
MESA_SHADER_CACHE_DISABLE=true "$HOME/ai/engines/build-vulkan-441c2309d1ba/bin/llama-completion" --help
date -u +%FT%TZ
grep -E 'MemAvailable|SwapFree|SwapTotal' /proc/meminfo
df -B1 --output=fstype,avail "$HOME/ai/models"
cat /sys/class/drm/card1/device/mem_info_vram_{total,used}
MESA_SHADER_CACHE_DISABLE=true vulkaninfo | grep -E '^\s*(size|usage|budget|maxMemoryAllocationSize|maxBufferSize) +='
getconf PAGESIZE
```
