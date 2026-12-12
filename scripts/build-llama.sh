#!/usr/bin/env bash
# Fetch the reviewed upstream commit and build only the local CPU tools.
set -euo pipefail

root=${AI_ROOT:-"$HOME/ai"}
export XDG_CACHE_HOME="$root/cache"
rev=441c2309d1ba6f28b2d493b23e308e68211c081c
src="$root/engines/llama.cpp"
build="$root/engines/build-cpu-${rev:0:12}"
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
  -DGGML_NATIVE=ON -DGGML_CPU=ON -DGGML_VULKAN=OFF -DGGML_HIP=OFF \
  -DGGML_OPENMP=ON -DGGML_CCACHE=OFF
cmake --build "$build" -j 4 --target llama-bench llama-completion llama-cli llama-tokenize
