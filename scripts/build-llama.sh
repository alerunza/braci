#!/usr/bin/env bash
# Build the pinned tools in independent CPU and CPU + Vulkan trees.
set -euo pipefail

root=${AI_ROOT:-"$HOME/ai"}
export XDG_CACHE_HOME="$root/cache"
rev=441c2309d1ba6f28b2d493b23e308e68211c081c
src="$root/engines/llama.cpp"
backend=${1:-cpu}
extra=()
case "$backend" in
    cpu) vulkan=OFF ;;
    vulkan)
        vulkan=ON
        prefix="$root/cache/braci/headers-1.4.363.0-1/usr"
        if [[ -d "$prefix" ]]; then
            extra+=("-DCMAKE_PREFIX_PATH=$prefix")
        fi
        ;;
    *) echo "Usage: $0 [cpu|vulkan]" >&2; exit 2 ;;
esac
build="$root/engines/build-$backend-${rev:0:12}"
mkdir -p "$root/engines" "$root/cache/braci"

if [[ ! -e "$src" ]]; then
    git init -q "$src"
    git -C "$src" remote add origin https://github.com/ggml-org/llama.cpp.git
    git -C "$src" fetch --no-tags --depth=1 origin "$rev"
    git -C "$src" checkout --detach "$rev"
fi
if [[ $(git -C "$src" rev-parse HEAD) != "$rev" || -n $(git -C "$src" status --porcelain) ]]; then
    echo 'Expected a clean checkout at the pinned revision. Choose another AI_ROOT.' >&2
    exit 1
fi

cmake -S "$src" -B "$build" -G "Unix Makefiles" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
  -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=OFF \
  -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF \
  -DGGML_NATIVE=ON -DGGML_CPU=ON -DGGML_VULKAN="$vulkan" -DGGML_HIP=OFF \
  -DGGML_OPENMP=ON -DGGML_CCACHE=OFF "${extra[@]}"
cmake --build "$build" -j 4 --target llama-bench llama-completion llama-cli llama-tokenize
