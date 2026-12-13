// Phase 3 isolated throughput checks, never simultaneous with inference.
// Build with the flags in docs/competitive.md. No model or engine edits.
#include "ggml.h"
#include "ggml-alloc.h"
#include "ggml-backend.h"
#include "llama.h"
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <vector>

using Clock = std::chrono::steady_clock;
static void report(const char * op, size_t bytes, int repeat, Clock::time_point start) {
    double seconds = std::chrono::duration<double>(Clock::now()-start).count();
    std::printf("%s,%zu,%d,%.9f,%.6f\n", op, bytes, repeat, seconds, bytes*repeat/seconds/1e9);
}

int main() {
    // Rotate over 256 MiB, well beyond combined L3. Count read payload only.
    std::vector<uint64_t> data((256u << 20)/8);
    for (size_t i = 0; i < data.size(); ++i) data[i] = i;
    std::puts("operation,bytes_per_pass,passes,seconds,GB_per_s");
    for (int threads : {4,6}) {
        for (int r = -1; r < 5; r++) {
            const auto start = Clock::now();
            uint64_t sum = 0;
            for (int j=0; j<12; ++j) {
                #pragma omp parallel for simd num_threads(threads) schedule(static) reduction(+:sum)
                for (size_t i=0; i<data.size(); ++i) sum += data[i];
            }
            if (sum != 6*data.size()*(data.size()-1)) return 1;
            if (r >= 0) report(threads == 4 ? "read4" : "read6", data.size()*8, 12, start);
        }
    }
    llama_backend_init();
    auto * gpu = ggml_backend_init_by_name("Vulkan0", nullptr);
    if (!gpu) return 2;
    auto * ctx = ggml_init({1u << 20, nullptr, true});
    auto * tensor = ggml_new_tensor_1d(ctx, GGML_TYPE_I8, 64u << 20);
    auto * buf = ggml_backend_alloc_ctx_tensors(ctx, gpu);
    if (!buf) return 3;
    std::vector<uint64_t> copy((64u << 20)/8);
    // One Phase 2B block 39 expert, then a bulk copy. Host buffers are pageable.
    for (size_t size : {2301952u, 64u << 20}) {
        const int n = int(data.size()*8/size);
        for (int r=-1; r<5; ++r) {
            const auto start = Clock::now();
            for (int j=0; j<n; ++j) {
                ggml_backend_tensor_set(tensor, data.data()+j*(size/8), 0, size);
                ggml_backend_synchronize(gpu);
            }
            if (r >= 0) report("set_Vulkan0", size, n, start);
            ggml_backend_tensor_get(tensor, copy.data(), 0, size);
            if (!std::equal(copy.begin(),copy.begin()+size/8,data.begin()+(n-1)*(size/8))) return 4;
        }
    }
    ggml_backend_buffer_free(buf);
    ggml_free(ctx);
    ggml_backend_free(gpu);
    llama_backend_free();
}
