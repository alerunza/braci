// Phase 2B measurement client for stock llama.cpp 441c2309d1ba.
// Use through run-qwen4.py with its external resource guard.
#include "llama.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>

using Clock = std::chrono::steady_clock;
static double ms(Clock::time_point a, Clock::time_point b) {
    return std::chrono::duration<double, std::milli>(b - a).count();
}

static void check(bool ok, const char * message) {
    if (!ok) {
        std::fprintf(stderr, "STOP %s\n", message);
        std::exit(2);
    }
}

static void request(llama_model * model, const char * text, bool trace) {
    auto cp = llama_context_default_params();
    cp.n_ctx = 8192;
    cp.n_seq_max = 1;
    cp.n_threads = cp.n_threads_batch = 6;
    cp.n_batch = cp.n_ubatch = 64;
    cp.type_k = cp.type_v = GGML_TYPE_F16;
    cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_DISABLED;
    cp.moe_cache_size = trace ? 256u << 20 : 0;
    cp.moe_cache_cpu_share = 0;
    const auto init = Clock::now();
    auto * ctx = llama_init_from_model(model, cp);
    check(ctx && llama_n_ctx(ctx) == 8192, "context");
    const auto * vocab = llama_model_get_vocab(model);
    auto * batch = llama_batch_ext_init(ctx);
    auto * sampler = llama_sampler_init_greedy();
    check(batch && sampler, "batch or sampler");
    const auto start = Clock::now();
    llama_token prompt[64];
    std::string input(text);
    int count = llama_tokenize(vocab, input.data(), input.size(), prompt, 64, true, true);
    check(count > 0 && count <= 64, "prompt length");
    llama_pos pos = 0;
    auto evaluate = [&](const llama_token * ids, int n) {
        llama_batch_ext_clear(batch);
        for (int i = 0; i < n; i++, pos++) {
            int idx = llama_batch_ext_add_token(batch, 0, ids[i]);
            check(idx == i && llama_batch_ext_set_pos(batch, idx, &pos), "position");
        }
        check(llama_batch_ext_set_output_logits(batch, n - 1, true), "logits");
        check(llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch) == 0, "decode");
        llama_synchronize(ctx);
    };

    const auto begin = Clock::now();
    evaluate(prompt, count);
    const auto prefilled = Clock::now();
    auto id = llama_sampler_sample(sampler, ctx, -1);
    const auto first = Clock::now();
    auto last = first;
    int generated = 0;
    std::string output;
    while (!llama_vocab_is_eog(vocab, id)) {
        char piece[4096];
        int n = llama_token_to_piece(vocab, id, piece, sizeof(piece), 0, false);
        check(n >= 0, "piece");
        output.append(piece, n);
        if (++generated >= 128) break;
        evaluate(&id, 1);
        id = llama_sampler_sample(sampler, ctx, -1);
        if (!llama_vocab_is_eog(vocab, id)) last = Clock::now();
    }
    const auto end = Clock::now();
    std::printf("request %d %d %d %.6f %.6f %.6f %.6f %.6f ", count, generated,
                int(llama_vocab_is_eog(vocab, id)), ms(init, start), ms(begin, prefilled),
                ms(start, first), ms(first, last), ms(start, end));
    for (unsigned char c : output) std::printf("%02x", c);
    std::puts("");
    std::fflush(stdout);
    llama_sampler_free(sampler);
    llama_batch_ext_free(batch);
    llama_free(ctx);
    check(generated > 0 && generated < 128, "empty or capped response");
}

int main(int argc, char ** argv) {
    check(argc >= 3, "missing path or prompts");
    const auto begin = Clock::now();
    llama_backend_init();
    const bool trace = std::getenv("LLAMA_MOE_CACHE_TRACE") != nullptr;
    llama_model_tensor_buft_override overrides[] = {
        {R"(blk\.39\.ffn_.*_exps\.weight)", ggml_backend_cpu_buffer_type()}, {nullptr, nullptr}};
    auto mp = llama_model_default_params();
    mp.load_mode = LLAMA_LOAD_MODE_DIRECT_IO;
    mp.lazy_mode = LLAMA_LAZY_MODE_ON;
    mp.no_host = true;
    mp.use_extra_bufts = false;
    mp.n_gpu_layers = 7;
    if (trace) mp.tensor_buft_overrides = overrides;
    const auto load = Clock::now();
    auto * model = llama_model_load_from_file(argv[1], mp);
    check(model != nullptr, "load");
    const auto ready = Clock::now();
    std::printf("load %.6f %.6f\n", ms(begin, load), ms(load, ready));
    std::fflush(stdout);
    for (int i = 2; i < argc; i++) request(model, argv[i], trace);
    llama_model_free(model);
    llama_backend_free();
}
