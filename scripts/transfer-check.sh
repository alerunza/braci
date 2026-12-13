#!/usr/bin/env bash
# Run between guarded model loads on the Phase 3 host, from the repository root.
set -euo pipefail
ulimit -c 0
ai_root="${AI_ROOT:-$HOME/ai}"
src="$ai_root/engines/llama.cpp"
lib="$ai_root/engines/build-vulkan-441c2309d1ba/bin"
test "$(git -C "$src" rev-parse HEAD)" = 441c2309d1ba6f28b2d493b23e308e68211c081c
if pgrep -x competitive >/dev/null || pgrep -x llama-server >/dev/null; then
    echo "Stop inference before the isolated checks" >&2
    exit 1
fi
test "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -ge 25165824
gpu=/sys/class/drm/card1/device
test "$(( $(cat "$gpu/mem_info_vram_total") - $(cat "$gpu/mem_info_vram_used") ))" -gt 2147483648
work=$(mktemp -d "$ai_root/cache/braci/phase3/copy.XXXXXX")
trap 'rm -f "$work/check"; rmdir "$work"' EXIT
g++ -std=c++17 -Wall -Wextra -O3 -march=native -fopenmp scripts/transfer-check.cpp \
    -I "$src/include" -I "$src/ggml/include" -L "$lib" -Wl,-rpath,"$lib" \
    -lllama -lggml -lggml-base -o "$work/check"
dest="results/raw/$(date -u +%Y%m%dT%H%M%SZ)-transfers"
mkdir "$dest"
snapshot() {
    date -u -Iseconds
    cat "$gpu/current_link_speed" "$gpu/current_link_width"
    grep -E '^(MemAvailable|SwapFree|SwapTotal):' /proc/meminfo
    grep -E '^(pswpout|oom_kill) ' /proc/vmstat
    cat /proc/pressure/memory
}
snapshot > "$dest/host.txt"
ls -1 /sys/bus/event_source/devices >> "$dest/host.txt"
if [[ ! -e "$gpu/pcie_bw" ]]; then echo "pcie_bw unavailable" >> "$dest/host.txt"; fi
OMP_DYNAMIC=FALSE MESA_SHADER_CACHE_DISABLE=true timeout 20s taskset -c 0-5 "$work/check" \
    > "$dest/copy.csv" 2> "$dest/runtime.txt"
snapshot >> "$dest/host.txt"
cat "$dest/copy.csv"
