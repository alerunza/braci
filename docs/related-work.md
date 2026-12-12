# Related work

Initial review on 2026-12-12. This is a starting point for Phase 3.
Only llama.cpp has run locally, and only on the small control.
The [source register](sources.md) records pins and compatibility checks.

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
