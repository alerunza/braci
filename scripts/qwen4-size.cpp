// Phase 2A metadata-only sizing client for llama.cpp 441c2309d1ba.
// Invoked by size-qwen4.py with two sealed directory-only descriptors.
// No inference entry point. See docs/phase-2a.md for limits and assumptions.
#include "llama-ext.h"
#include <cstdio>
#include <cstring>

int main(int argc, char ** argv) {
    if (argc != 3) return 1;
    const char * paths[] = {argv[1], argv[2]};
    llama_backend_init();
    for (int layers : {7, 8, 9}) {
        for (int mode : {0, 1, 2}) {
            auto mp = llama_model_default_params();
            mp.no_alloc = true;
            mp.no_host = mode != 0;
            mp.use_extra_bufts = mode != 2;
            mp.load_mode = LLAMA_LOAD_MODE_NONE;
            mp.lazy_mode = LLAMA_LAZY_MODE_ON;
            mp.n_gpu_layers = layers;
            auto * model = llama_model_load_from_splits(paths, 2, mp);
            if (!model) return 2;

            auto cp = llama_context_default_params();
            cp.n_ctx = 8192;
            cp.n_seq_max = 1;
            cp.n_threads = cp.n_threads_batch = 6;
            cp.n_batch = cp.n_ubatch = 64;
            cp.type_k = cp.type_v = GGML_TYPE_F16;
            cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED;
            auto * ctx = llama_init_from_model(model, cp);
            if (!ctx) return 3;
            bool gpu = false;
            for (const auto & [type, bytes] : llama_get_memory_breakdown(ctx)) {
                const char * name = ggml_backend_buft_name(type);
                if (!std::strcmp(name, "Vulkan0") && bytes.model && bytes.compute) gpu = true;
                std::printf("%d,%d,%d,%s,%zu,%zu,%zu\n", layers, int(mp.no_host), int(mp.use_extra_bufts), name, bytes.model, bytes.context, bytes.compute);
            }
            llama_free(ctx);
            llama_model_free(model);
            if (!gpu) return 4;
        }
    }
    llama_backend_free();
}
