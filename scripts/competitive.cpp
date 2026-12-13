// Phase 3 measurement client for stock llama.cpp 441c2309d1ba.
// Use through competitive.py with its external resource guard.
#include "llama.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <algorithm>
#include <time.h>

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

static long long stamp() {
    timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return 1000000000LL*t.tv_sec + t.tv_nsec;
}

static void request(llama_model * model, const char * text, const char * config, int index) {
    const auto request_ns = stamp();
    int threads, batch_size, micro, fa, cache;
    float share;
    check(std::sscanf(config, "%d:%d:%d:%d:%d:%f", &threads, &batch_size, &micro, &fa,
                      &cache, &share) == 6, "configuration");
    auto cp = llama_context_default_params();
    cp.n_ctx = 8192;
    cp.n_seq_max = 1;
    cp.n_threads = cp.n_threads_batch = threads;
    cp.n_batch = batch_size;
    cp.n_ubatch = micro;
    cp.type_k = cp.type_v = GGML_TYPE_F16;
    cp.flash_attn_type = fa ? LLAMA_FLASH_ATTN_TYPE_ENABLED : LLAMA_FLASH_ATTN_TYPE_DISABLED;
    cp.moe_cache_size = size_t(cache) << 20;
    cp.moe_cache_cpu_share = share;
    const auto init = Clock::now();
    auto * ctx = llama_init_from_model(model, cp);
    check(ctx && llama_n_ctx(ctx) == 8192, "context");
    const auto * vocab = llama_model_get_vocab(model);
    auto * batch = llama_batch_ext_init(ctx);
    auto * sampler = llama_sampler_init_greedy();
    check(batch && sampler, "batch or sampler");
    const auto start = Clock::now();
    llama_token prompt[4096];
    std::string input(text);
    int count = llama_tokenize(vocab, input.data(), input.size(), prompt, 4096, true, true);
    check(count > 0 && count <= 4096, "prompt length");
    llama_pos pos = 0;
    auto evaluate = [&](const llama_token * ids, int n, bool output) {
        llama_batch_ext_clear(batch);
        for (int i = 0; i < n; i++, pos++) {
            int idx = llama_batch_ext_add_token(batch, 0, ids[i]);
            check(idx == i && llama_batch_ext_set_pos(batch, idx, &pos), "position");
        }
        if (output) check(llama_batch_ext_set_output_logits(batch, n - 1, true), "logits");
        check(llama_process(ctx, LLAMA_PROCESS_TYPE_DECODE, batch) == 0, "decode");
        llama_synchronize(ctx);
    };

    const auto begin = Clock::now();
    for (int i = 0; i < count; i += batch_size) {
        const int n = std::min(batch_size, count - i);
        evaluate(prompt + i, n, i + n == count);
    }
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
        evaluate(&id, 1, true);
        id = llama_sampler_sample(sampler, ctx, -1);
        if (!llama_vocab_is_eog(vocab, id)) last = Clock::now();
    }
    const auto end = Clock::now();
    std::printf("request %d %lld %lld ", index, request_ns, stamp());
    std::printf("%d %d %d %.6f %.6f %.6f %.6f %.6f ", count, generated,
                int(llama_vocab_is_eog(vocab, id)), ms(init, start), ms(begin, prefilled),
                ms(start, first), ms(first, last), ms(start, end));
    for (unsigned char c : output) std::printf("%02x", c);
    std::puts("");
    std::fflush(stdout);
    llama_sampler_free(sampler);
    llama_batch_ext_free(batch);
    llama_free(ctx);
}

int main(int argc, char ** argv) {
    check(argc >= 6 && (argc - 4) % 2 == 0, "missing settings");
    const auto begin = Clock::now();
    llama_backend_init();
    llama_model_tensor_buft_override overrides[] = {
        {argv[3], ggml_backend_cpu_buffer_type()}, {nullptr, nullptr}};
    auto mp = llama_model_default_params();
    mp.load_mode = LLAMA_LOAD_MODE_DIRECT_IO;
    mp.lazy_mode = LLAMA_LAZY_MODE_ON;
    mp.no_host = true;
    mp.use_extra_bufts = false;
    mp.n_gpu_layers = std::atoi(argv[2]);
    if (*argv[3]) mp.tensor_buft_overrides = overrides;
    const auto load = Clock::now();
    auto * model = llama_model_load_from_file(argv[1], mp);
    check(model != nullptr, "load");
    const auto ready = Clock::now();
    std::printf("load %.6f %.6f\n", ms(begin, load), ms(load, ready));
    std::fflush(stdout);
    for (int i = 4; i < argc; i += 2) request(model, argv[i+1], argv[i], (i-4)/2);
    llama_model_free(model);
    llama_backend_free();
}
