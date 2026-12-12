#!/usr/bin/env python3
"""Read only the two pinned Q4 GGUF directories and print a deterministic JSON inventory.

This diagnostic is specific to the Phase 2A artifact. It does not open a model
in llama.cpp, write weight files or measure live allocations. See docs/phase-2a.md.
"""

import hashlib
import io
import json
import math
import struct
import urllib.request
from collections import Counter

REPO = "Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF"
REV = "987ba302abee8db97868336d394f06eb517776a1"
# File size, aligned directory length, observed SHA-256 of that prefix only.
PARTS = [
    (23664328800, 11006560, "b6bf8b4290f9d9dc7cfb120349aea34d7b10e136def849cd04461dbb7c0b8c64"),
    (11520258240, 192, "32f2c96b5a92756a497112459f901baf16d8f3d27729c412b6cbd9b8dfd114ad"),
]
# GGML type ID -> name, values per block, encoded bytes per block.
# Source: gguf-py/gguf/constants.py at the pinned llama.cpp revision.
TYPES = {
    0: ("F32", 1, 4), 1: ("F16", 1, 2), 8: ("Q8_0", 32, 34),
    12: ("Q4_K", 256, 144), 13: ("Q5_K", 256, 176), 14: ("Q6_K", 256, 210),
    20: ("IQ4_NL", 32, 18), 23: ("IQ4_XS", 256, 136), 30: ("BF16", 1, 2),
}


def fetch(part):
    size, length, digest = PARTS[part - 1]
    name = f"Qwen4-35B-A3B-UD-Q4_K_M-abliterated-{part:05d}-of-00002.gguf"
    span = f"0-{length - 1}"
    url = f"https://huggingface.co/{REPO}/resolve/{REV}/{name}"
    request = urllib.request.Request(url, headers={"Range": f"bytes={span}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if (response.status != 206 or response.headers.get("Content-Range") != f"bytes {span}/{size}"
                or not response.url.startswith("https://")):
            raise ValueError("Unexpected range response, refusing the download")
        data = response.read(length)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("GGUF prefix digest mismatch")
    return data


def inspect(part):
    stream = io.BytesIO(fetch(part))
    size, length, digest = PARTS[part - 1]

    def read(fmt):
        fmt = "<" + fmt
        return struct.unpack(fmt, stream.read(struct.calcsize(fmt)))[0]

    def string():
        return stream.read(read("Q")).decode("utf-8")

    def value(kind, keep=True):
        if kind == 8:
            if keep:
                return string()
            stream.seek(read("Q"), io.SEEK_CUR)
        elif kind == 9:
            subtype, count = read("I"), read("Q")
            if keep:
                return [value(subtype) for _ in range(count)]
            for _ in range(count):
                value(subtype, False)
        else:
            scalar = {0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i",
                      6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}
            return read(scalar[kind])

    if stream.read(4) != b"GGUF" or read("I") != 3:
        raise ValueError("Expected GGUF v3")
    count, pairs = read("Q"), read("Q")
    fields = {}
    for _ in range(pairs):
        key = string()
        keep = key.startswith(("qwen4exp.", "general.architecture", "split."))
        item = value(read("I"), keep)
        if keep:
            fields[key] = item
    if (fields["split.no"], fields["split.count"], fields["split.tensors.count"]) != (part - 1, 2, 912):
        raise ValueError("Unexpected split metadata")

    total = 0
    largest = {}
    groups, experts, formats = Counter(), Counter(), Counter()
    for _ in range(count):
        name = string()
        dims = [read("Q") for _ in range(read("I"))]
        fmt, block, width = TYPES[read("I")]
        offset = read("Q")
        if dims[0] % block or offset != total:
            raise ValueError(f"Unexpected block or offset at {name}")
        nbytes = math.prod(dims) // block * width
        if nbytes > largest.get("bytes", 0):
            largest = dict(name=name, shape=dims, format=fmt, bytes=nbytes)
        group = name.split(".")[1] if name.startswith("blk.") else name
        groups[group] += nbytes
        if "_exps." in name:
            experts[group] += nbytes
        formats[fmt] += 1
        total += nbytes
        if part == 2 and (name, dims, fmt) != ("per_layer_token_embd.weight", [128, 160003584], "IQ4_NL"):
            raise ValueError("Unexpected embedding table")
    if (stream.tell() + 31) // 32 * 32 != length or length + total != size:
        raise ValueError("Directory or tensor sizes do not reconcile")
    return dict(file_bytes=size, prefix_bytes=length, prefix_sha256=digest, tensors=count, largest=largest,
                formats=formats, metadata=fields, group_bytes=groups, routed_expert_bytes=experts)


if __name__ == "__main__":
    parts = [inspect(1), inspect(2)]
    if sum(p["tensors"] for p in parts) != 912:
        raise ValueError("Unexpected tensor count")
    # The converter pads the table beyond the last addressable head range.
    meta = parts[0]["metadata"]
    offsets = meta["qwen4exp.ple.head_offsets"]
    sizes = meta["qwen4exp.ple.head_vocab_sizes"]
    rows = parts[1]["largest"]["shape"][1]
    if any(start + size > rows for start, size in zip(offsets, sizes, strict=True)):
        raise ValueError("An embedding head exceeds the table")
    print(json.dumps(dict(repository=REPO, revision=REV, parts=parts), indent=2))
