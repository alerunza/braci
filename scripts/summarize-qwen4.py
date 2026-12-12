#!/usr/bin/env python3
"""Check the Phase 2B run records and summarize comparable DIO baselines only."""
import json
import statistics
import struct
import sys
from pathlib import Path


def check_trace(path, generated):
    """Validate the one-group, three-tensor block 39 diagnostic at the pinned revision."""
    raw = path.read_bytes()
    header = struct.Struct("<4s7I2d3QI3Q")
    fields = header.unpack_from(raw)
    if (fields[:8] != (b"MCT1", 41, 8, 1, 0, 256, 1, 39)
            or fields[13] != 3 or sum(fields[14:]) * 256 != 562 * 2**20):
        raise ValueError("Unexpected MCT1 group")
    records = list(struct.iter_unpack("<11i", raw[header.size:]))
    if len(records) != generated + 1:
        raise ValueError("Expected last prompt position and one lookup per generated token")
    unique = set()
    for layer, k, n, *ids in records:
        if (layer, k, n) != (39, 8, 8) or len(set(ids)) != k or not all(0 <= i < 256 for i in ids):
            raise ValueError("Invalid routing record")
        unique.update(ids)
    print("MCT1 lookups, selections, unique experts:", len(records), len(records)*8, len(unique))


def report(key, data):
    print(f"{key}: {statistics.median(data):.4f} [{min(data):.4f}, {max(data):.4f}] n={len(data)}")


if __name__ == "__main__":
    runs = []
    for path in sorted(map(Path, sys.argv[1:])):
        record = json.loads((path / "run.json").read_text())
        m, req = record["metrics"], record["requests"]
        print(path.name, m["exit_code"], m["stop"], "exact", sum(q["correct"] for q in req), "/", len(req))
        if m["exit_code"] or m["stop"]:
            continue
        if record["trace"]:
            check_trace(path / "routing.mct", req[0]["generated"])
            continue
        if record.get("load_mode") != "dio" or len(req) != 5:
            raise ValueError("Unexpected baseline")
        if runs and any(record[key] != runs[0][key] for key in ("engine", "hashes", "argv")):
            raise ValueError("Different inputs")
        if any((q["prompt_tokens"], q["generated"], q["eos"]) != (36, 50, True) for q in req[2:]):
            raise ValueError("Unexpected token counts. Review before comparing.")
        print("Load ms, sequence medians PP, TG, TTFT ms:", record["load_ms"],
              *(round(statistics.median(q[key] for q in req[2:]), 4)
                for key in ("pp_tps", "tg_tps", "ttft_ms")))
        runs.append(record)
    if runs:
        report("load_ms", [r["load_ms"] for r in runs])
        for key in ("pp_tps", "tg_tps", "ttft_ms", "wall_ms"):
            report(key, [q[key] for r in runs for q in r["requests"][2:]])
        for key in ("max_rss_kib", "min_available_kib", "peak_drm_resident_vram_kib", "major_faults",
                    "minor_faults", "nvme_read_bytes"):
            report(key, [r["metrics"][key] for r in runs])
        for key in ("mem_info_vram_used", "swap_kib", "cpu_tctl_mc", "gpu_edge_mc", "gpu_junction_mc",
                    "gpu_memory_mc", "nvme_mc", "read_bytes"):
            report(key, [r["metrics"]["peaks"][key] for r in runs])
