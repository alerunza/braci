#!/usr/bin/env bash
# Extract the two reviewed Arch build dependencies locally, without running pacman installs.
set -euo pipefail

root=${AI_ROOT:-"$HOME/ai"}
deps="$root/cache/braci/headers-1.4.363.0-1"
mkdir -p "$deps"
cd "$deps"

fetch_headers() {
    local file="$1-1:1.4.363.0-1-any.pkg.tar.zst" digest=$2
    if [[ ! -e "$file" ]]; then
        local tmp
        tmp=$(mktemp "$1.XXXXXXXX")
        curl -q --proto '=https' --proto-redir '=https' -fsSL --max-filesize 3000000 \
            "https://stable-mirror.omarchy.org/extra/os/x86_64/$file" -o "$tmp"
        printf '%s  %s\n' "$digest" "$tmp" | sha256sum --check
        mv -n "$tmp" "$file"
    fi
    printf '%s  %s\n' "$digest" "$file" | sha256sum --check
    bsdtar -xf "$file" usr/include usr/share/cmake usr/share/licenses
}

fetch_headers vulkan-headers 574e320444b0eac2479f2c3441c6d030176db572bca8a783bf2a67b808a11ebd
fetch_headers spirv-headers 54288e96d60ba9c3669ae92de6ad136c00be3c930745b6d8d81d1a7ae9ea87c6
