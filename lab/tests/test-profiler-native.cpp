// GPU-free test of the actual Vulkan query recorder and JSONL emitter.
#include "braci-vulkan-profile.h"

#include <cassert>

static unsigned resets = 0;
static unsigned timestamp_writes = 0;
static unsigned query_reads = 0;
static bool create_failed = false;
static bool wrap = false;
static bool unavailable = false;

VKAPI_ATTR VkResult VKAPI_CALL vkCreateQueryPool(
    VkDevice, const VkQueryPoolCreateInfo * info, const VkAllocationCallbacks *, VkQueryPool * pool) {
    if (create_failed) {
        return VK_ERROR_OUT_OF_HOST_MEMORY;
    }
    assert(info->queryCount == 128);
    *pool = (VkQueryPool) 1;
    return VK_SUCCESS;
}

VKAPI_ATTR void VKAPI_CALL vkResetQueryPool(VkDevice, VkQueryPool, uint32_t first, uint32_t count) {
    assert(first == 0 && count == 128);
    ++resets;
}

VKAPI_ATTR void VKAPI_CALL vkCmdWriteTimestamp(
    VkCommandBuffer, VkPipelineStageFlagBits, VkQueryPool, uint32_t) {
    ++timestamp_writes;
}

VKAPI_ATTR VkResult VKAPI_CALL vkGetQueryPoolResults(
    VkDevice, VkQueryPool, uint32_t first, uint32_t count, size_t, void * dst,
    VkDeviceSize stride, VkQueryResultFlags flags) {
    ++query_reads;
    assert(first == 0 && stride == 2 * sizeof(uint64_t));
    assert(flags == (VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WITH_AVAILABILITY_BIT));
    auto * values = static_cast<uint64_t *>(dst);
    for (uint32_t i = 0; i < count; ++i) {
        values[2 * i] = 100 + 10 * i;
        values[2 * i + 1] = !unavailable || i == 0;
    }
    if (wrap) {
        values[0] = 250;
        values[2] = 1;
    }
    return unavailable ? VK_NOT_READY : VK_SUCCESS;
}

int main() {
    braci_profile::sink out("vk", "synthetic");
    if (!braci_profile::enabled()) {
        assert(!out);
        return 0;
    }
    assert(out);
    std::unique_ptr<braci_vk_queries> state;
    auto begin = [&](const char * direction, uint64_t bytes, uint32_t bits = 8) {
        return braci_vk_begin_span(out, VK_NULL_HANDLE, VK_NULL_HANDLE, bits, true, state, direction, bytes);
    };
    auto collect = [&] {
        assert(state);
        state->submitted = true;
        braci_vk_collect_spans(out, VK_NULL_HANDLE, 2.0, *state);
        assert(state->count == 0 && !state->submitted);
    };

    assert(begin("h2d", 32, 0) == -1 && !state);
    assert(begin("h2d", 64) == 0);
    collect();
    wrap = true;
    assert(begin("h2d", 128) == 0);
    collect();
    wrap = false;
    unavailable = true;
    assert(begin("d2d", 256) == 0);
    collect();
    unavailable = false;
    assert(resets == 3 && timestamp_writes == 3);

    state.reset();
    create_failed = true;
    assert(begin("h2d", 512) == -1 && state && !state->pool);
    create_failed = false;
    assert(begin("h2d", 1024) == -1 && !state->pool);

    state.reset();
    assert(begin("h2d", 32, 64) == 0);
    const unsigned before = query_reads;
    braci_vk_collect_spans(out, VK_NULL_HANDLE, 2.0, *state);
    assert(query_reads == before && state->count == 0);

    for (unsigned i = 0; i < 16; ++i) {
        assert(begin(nullptr, 0, 64) == static_cast<int>(i));
    }
    assert(begin(nullptr, 0, 64) == -1);
    for (unsigned i = 16; i < 64; ++i) {
        assert(begin("h2d", 16, 64) == static_cast<int>(i));
    }
    assert(begin("h2d", 16, 64) == -1);
    collect();
    assert(query_reads == before + 1 && state->dropped_compute == 0);
}
