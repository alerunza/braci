# Sources and revisions

Reviewed 2026-12-12 CET. GitHub links pin the exact source reviewed.
Release labels are the GitHub latest-release endpoint responses, independent
of these branch commits. All four repositories reported MIT for their code.
Phase 0 involved source inspection only. [Phase 1A](cpu-baseline.md) and
[Phase 1B](vulkan-baseline.md) use the same pinned llama.cpp revision.
Check bundled licenses before distribution.

## Backends

- **[llama.cpp](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/README.md)**, latest release endpoint `v1.1.1`.
  CPU baseline at `441c2309d1ba6f28b2d493b23e308e68211c081c`.
  The [build guide](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/docs/build.md) and [Vulkan CMake file](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/src/ggml-vulkan/CMakeLists.txt)
  require Vulkan development files, glslc and SPIRV-Headers for that backend.
  The [backend](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/src/ggml-vulkan/ggml-vulkan.cpp) recognizes RDNA 1.
  The [architecture table](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-arch.cpp) includes qwen2 and qwen4exp.
  See [CLI options](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/tools/cli/README.md) and [benchmark definitions](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/tools/llama-bench/README.md).
  The qwen2 control ran on RADV. Local qwen4exp operator coverage remains untested.
- **[Strata](https://github.com/Niko1221/Strata/blob/7db50583baa0cb355bcb156cd51651260c771546/README.md)**, latest release endpoint `v0.2.29`.
  Its [older GPU guide](https://github.com/Niko1221/Strata/blob/7db50583baa0cb355bcb156cd51651260c771546/docs/OLDER_GPUS.md) explicitly discusses a manual
  HIP build targeting gfx1010 with ROCm 7.14 community wheels. This differs
  from the installed 10.2 components. The community RX 5700 XT result used
  another quantization. Treat Strata's Qwen4 packs as separate artifacts.
- **[QuarkStar](https://github.com/Ninnix/q36/blob/dc61b6e2d637cf9d299949ece1254832a90d21c3/README.md)**, latest release endpoint returned 404.
  The device reports the required Vulkan version and 64-bit shader types.
  The [generic Vulkan target](https://github.com/Ninnix/q36/blob/dc61b6e2d637cf9d299949ece1254832a90d21c3/Makefile) is experimental here. The tuned
  device is a BC-250. Its [Qwen4 layout](https://github.com/Ninnix/q36/blob/dc61b6e2d637cf9d299949ece1254832a90d21c3/docs/MODELS.md) pairs its own
  weights with a separate Q8_0 table. Do not substitute Qwara shards.
- **[DwarfStar](https://github.com/antirez/ds4/blob/68112aaa8e8edefd8657d7f7a648c8f98666ed12/README.md)**, latest release endpoint returned 404.
  Its [model guide](https://github.com/antirez/ds4/blob/68112aaa8e8edefd8657d7f7a648c8f98666ed12/docs/MODELS.md) specifies project-specific layouts.
  The documented AMD path uses ROCm on Strix Halo (`make strix-halo`).
  No verified gfx1010 recipe for the target model.

The [AMD ROCm 10.2 compatibility matrix](https://rocm.docs.amd.com/en/latest/compatibility/compatibility-matrix.html)
does not list gfx1010 or Omarchy. HSA enumeration alone cannot validate HIP.
[Khronos memory budgets](https://docs.vulkan.org/refpages/latest/refpages/source/VK_EXT_memory_budget.html)
vary with system load. Arch lists
[vulkan-headers](https://archlinux.org/packages/extra/any/vulkan-headers/files/)
and [spirv-headers](https://archlinux.org/packages/extra/any/spirv-headers/files/)
at `1:1.4.363.0-1` during review. Recheck Omarchy package versions before any change.

### Vulkan build inputs

Phase 1B used the [Omarchy mirror](https://stable-mirror.omarchy.org/extra/os/x86_64/)
and the local repository database. The query
`pacman -Sp --print-format '%n %f %h %l' vulkan-headers spirv-headers`
provided the filenames, SHA-256 values and URLs. The
[header script](../scripts/fetch-vulkan-headers.sh) pins these inputs.
It extracts headers, CMake files and license notices to a private build
prefix. No package hooks run. These rolling mirror URLs may expire.

| Archive | SHA-256 | Package license metadata |
| --- | --- | --- |
| vulkan-headers-1:1.4.363.0-1-any.pkg.tar.zst | `574e320444b0eac2479f2c3441c6d030176db572bca8a783bf2a67b808a11ebd` | Apache-2.0 OR MIT |
| spirv-headers-1:1.4.363.0-1-any.pkg.tar.zst | `54288e96d60ba9c3669ae92de6ad136c00be3c930745b6d8d81d1a7ae9ea87c6` | MIT |

## Weight manifests

Read the public Hugging Face model API (`GET /api/models/{owner}/{repo}?blobs=true`).
Sizes and SHA-256 values come from upstream metadata. The control file passed
local size and SHA-256 verification during Phase 1A. No complete Qwara files
have been downloaded. Verify each file with `sha256sum` after approval.
The cards declare Apache-2.0. Review base model terms before redistribution.

**[Control](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF/tree/ebb2015119c907b064c512bf053e945850b5875f)** — Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF,
revision `ebb2015119c907b064c512bf053e945850b5875f`. Official Qwen conversion
of Qwen2.5-Coder-0.5B-Instruct, qwen2, advertised context 32768.
`qwen2.5-coder-0.5b-instruct-q4_k_m.gguf` is 491400064 bytes.
SHA-256 `1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32`.

The verified GGUF v3 header gives `general.name = Qwen2.5 Coder 0.5B Instruct AWQ`,
`general.size_label = 0.5B`, 24 blocks, embedding width 896 and file type
15 (Q4_K_M). The [Qwen2 classifier](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen2.cpp#L6-L8)
labels 24-block models with widths other than 1024 as 1B. This explains
`qwen2 1B Q4_K - Medium` in the benchmark output. Identify runs by hash.

Summing the dimension products in the GGUF tensor directory gives 630167424
stored values. Both output and token embedding matrices have shape [896, 151936].
The [type IDs](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/ggml/include/ggml.h)
map to 133 Q5_0, 121 F32, 13 Q8_0, 12 Q6_K and 12 Q4_K tensors. The
485452288-byte tensor region plus 5947776 bytes of aligned header and
metadata accounts for the complete file. The quantization label alone
cannot describe this mix.

**[Target](https://huggingface.co/Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF/tree/987ba302abee8db97868336d394f06eb517776a1)** — Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF,
revision `987ba302abee8db97868336d394f06eb517776a1`, qwen4exp.
The community card lists Qwen/Qwen4-35B-A3B, unsloth/Qwen4-35B-A3B-GGUF
and orcarouter/Qwen4-35B-A3B-abliterated-GGUF as sources. This is a declared
lineage. We have no hashes from the historical cloud session to prove identity.
Keep official instruct and modified models in separate quality comparisons.

Filename pattern `Qwen4-35B-A3B-{variant}-abliterated-{part}-of-00002.gguf`.
All four variants list the same part 00002 digest.

| Variant | Part | Bytes | Upstream SHA-256 |
| --- | --- | ---: | --- |
| UD-Q4_K_M | 00001 | 23664328800 | `5df262e43d7f198698bad5e84b41959eaa2b5f0a2328f5b9692455a32f2e0b88` |
| UD-Q3_K_XL | 00001 | 19360743520 | `5513f80026b7830995699ac3946be1849e7148e904a667d50406ccc0c591c648` |
| UD-IQ3_S | 00001 | 18288935008 | `b06a1faea39953722bcd331289b108f41d1de531a2197da2ceca67b00fea2921` |
| UD-IQ3_XXS | 00001 | 17214963808 | `75bcdb27c5ea994876a49723d1cf247ed0a87165ffe723ab09e9c54c46f169b2` |
| All above | 00002 | 11520258240 | `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4` |

### Q4 part 00002 inspection

Sent `Range: bytes=0-255` to the pinned Hugging Face
`/{owner}/{repo}/resolve/{revision}/{filename}` URL. HTTP 206 returned
`bytes 0-255/11520258240`. Parsed the little-endian header with Python
`struct` in memory. The following fields are observed, independent of the filename.

```text
GGUF v3   tensor_count=1   metadata_count=3
split.no=1   split.count=2   split.tensors.count=912
per_layer_token_embd.weight   ne=[128,160003584]   type=20   offset=0
```

The [GGUF constants](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/gguf-py/gguf/constants.py) map type 20 to IQ4_NL
(18 bytes per 32 values). The tensor occupies 128 × 160003584 × 18 / 32 =
11520258048 bytes. The 173-byte header rounds up to 192 bytes at the default
32-byte alignment, matching the exact file length. [Phase 2A](phase-2a.md)
subsequently checked both tensor directories. Both full-file hashes still
require local verification after download approval.

The [qwen4exp implementation](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/models/qwen4exp.cpp) marks this table
with `TENSOR_READ_LAZY` and gathers selected rows. The
[loader](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-model-loader.cpp) supports lazy reads through mmap
and logs whether the path activates. This is a testable way to reduce initial
residency while preserving weight precision. Actual page reuse is unknown.

The [Unsloth catalog](https://unsloth.ai/docs/get-started/unsloth-model-catalog)
is a weights reference. [OpenCode provider configuration](https://opencode.ai/docs/providers/)
is deferred until a localhost server and tool calls have been validated.
