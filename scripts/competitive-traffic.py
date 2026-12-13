#!/usr/bin/env python3
"""Replay native MCT1 traces with the pinned stock tuner. No inference."""
import collections
import csv
import gzip
import hashlib
import re
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

src = Path(os.environ.get("AI_ROOT", Path.home()/"ai"))/"engines/llama.cpp"
if subprocess.check_output(["git","rev-parse","HEAD"], cwd=src, text=True).strip() != "441c2309d1ba6f28b2d493b23e308e68211c081c":
    raise RuntimeError("Unexpected engine revision")
tuner = runpy.run_path(str(src/"scripts/moe-cache-tune.py"))
def validate(path, trace, mib, blocks):
    """Check ID topology and replay all the small-cache lookups against native counters."""
    layers, used, groups, records = trace
    if layers != 41 or used != 8 or any(g.n_expert != 256 for g in groups):
        raise ValueError("Unexpected Qwen4 trace header")
    caches = {}
    for g in groups:
        slots = tuner["n_slots_of"](g, mib, 0, used)
        cache = tuner["ClassLRU"](g.layers, g.n_expert, slots)
        for block in g.layers:
            caches[block] = (cache, g.expert_bytes)
    counts = collections.Counter()
    misses = volume = 0
    for block, n, ids in records:
        if n != used or len(ids) != used or len(set(ids)) != used or min(ids) < 0 or max(ids) >= 256:
            raise ValueError("Invalid expert IDs")
        counts[block] += 1
        cache, size = caches[block]
        fills, cpu = cache.plan(block, ids, n, 0, lambda _: 0)
        if cpu:
            raise ValueError("Expected zero CPU share")
        misses += fills
        volume += size*fills
    expected = {39: 51} if mib == 256 else dict.fromkeys(range(1,38), 50)
    if counts != expected or sorted(counts) != blocks:
        raise ValueError("Unexpected layer coverage or step count")
    log = path/"runtime.txt"
    text = log.read_text() if log.exists() else gzip.open(str(log)+".gz","rt").read()
    hits = used*len(records)-misses
    native = re.findall(r"hits = (\d+), misses = (\d+) \(0 on the CPU\).*?uploaded = ([\d.]+) MiB", text)
    if native != [(str(hits), str(misses), f"{volume/2**20:.2f}")]:
        raise ValueError("Native cache totals disagree with replay")
    digest = hashlib.sha256((path/"routing.mct").read_bytes()).hexdigest()
    print(path.name, digest, len(records), hits, misses, volume, file=sys.stderr)


out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["run","blocks","lookups_per_block","skip_lookups","cache_MiB","share","upload_MiB_per_lookup_step","cpu_miss_MiB_per_lookup_step"])
for arg in sys.argv[1:]:
    path = Path(arg)
    run = json.loads((path/"run.json").read_text())
    if not run["requests"][0]["correct"]:
        raise RuntimeError("Trace answer failed")
    skip = 0  # Replay all recorded lookups. A prompt can be cropped or bypass the cache.
    trace = tuner["read_trace"](path/"routing.mct")
    blocks = sorted(i for group in trace[2] for i in group.layers)
    validate(path, trace, 128 if "cli" in run else 256, blocks)
    for mib in (128,256):
        for share in (0,0.5,0.95):
            up, cpu = tuner["replay"](trace,mib,share,skip)
            out.writerow([path.name," ".join(map(str,blocks)),tuner["trace_tokens"](trace),skip,
                          mib,share,round(up*1024,5),round(cpu*1024,5)])
