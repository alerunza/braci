#!/usr/bin/env bash
# Download one pinned GGUF. Leave existing files untouched on mismatch.
set -euo pipefail

root=${AI_ROOT:-"$HOME/ai"}
repo=Qwen2.5-Coder-0.5B-Instruct-GGUF
rev=ebb2015119c907b064c512bf053e945850b5875f
file=qwen2.5-coder-0.5b-instruct-q4_k_m.gguf
digest=1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32
dest="$root/models/$repo/$file"
mkdir -p "$root/models/$repo" "$root/cache/braci"

verify_control() {
    test "$(stat -c %s "$1")" = 491400064
    printf '%s  %s\n' "$digest" "$1" | sha256sum --check
}

if [[ ! -e "$dest" ]]; then
    tmp=$(mktemp "$root/cache/braci/qwen-control.XXXXXXXX")
    curl -q --proto '=https' --proto-redir '=https' --fail --location --silent \
        --show-error --retry 2 --max-filesize 491400064 -o "$tmp" \
        "https://huggingface.co/Qwen/$repo/resolve/$rev/$file"
    verify_control "$tmp"
    mv -n "$tmp" "$dest"
fi
verify_control "$dest"
