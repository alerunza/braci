#!/usr/bin/env bash
# Fetch the two pinned Q4 shards after approval. Reuse verified files and
# resume incomplete transfers. Never expose an unchecked part as a GGUF.
set -euo pipefail

root=${AI_ROOT:-"$HOME/ai"}
repo=Qwen4-35B-A3B-Unsloth-abliterated-GGUF
rev=987ba302abee8db97868336d394f06eb517776a1
dest="$root/models/$repo"
mkdir -p "$dest"

fetch_shard() {
    local name="Qwen4-35B-A3B-UD-Q4_K_M-abliterated-$1-of-00002.gguf"
    local size=$2 digest=$3
    local file="$dest/$name" partial="$dest/$name.part"
    if [[ -e "$file" ]]; then
        test "$(stat -c %s "$file")" = "$size"
        printf '%s  %s\n' "$digest" "$file" | sha256sum --check
        return
    fi
    if [[ ! -e "$partial" || $(stat -c %s "$partial") -lt $size ]]; then
        printf 'Downloading %s\n' "$name"
        curl -q --proto '=https' --proto-redir '=https' --fail --location --silent \
            --show-error --speed-limit 1024 --speed-time 90 --connect-timeout 30 \
            --continue-at - --max-filesize "$size" --output "$partial" \
            "https://huggingface.co/Qwara/$repo/resolve/$rev/$name"
    fi
    test "$(stat -c %s "$partial")" = "$size"
    printf '%s  %s\n' "$digest" "$partial" | sha256sum --check
    mv -n "$partial" "$file"
    test ! -e "$partial"
}

fetch_shard 00001 23664328800 5df262e43d7f198698bad5e84b41959eaa2b5f0a2328f5b9692455a32f2e0b88
fetch_shard 00002 11520258240 419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4
