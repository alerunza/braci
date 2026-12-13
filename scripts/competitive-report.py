#!/usr/bin/env python3
"""Report Phase 3 results by process, task and profile. Never pool traced runs."""
import collections
import csv
import gzip
import json
import statistics
import sys
from pathlib import Path

groups = collections.defaultdict(list)
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow("run layout cpus profile task accepted n exact prompt generated pp_median decode_median decode_min decode_max ttft_s wall_s rss_GiB available_GiB vram_GiB swap_KiB cpu_C edge_C junction_C memory_C nvme_C".split())
for folder in sorted(map(Path, sys.argv[1:])):
    if not (folder/"run.json").exists():
        print(folder.name, "missing run manifest", file=sys.stderr)
        continue
    run = json.loads((folder/"run.json").read_text())
    path = folder/"samples.jsonl"
    if not path.exists() and not path.with_suffix(".jsonl.gz").exists():
        print(folder.name, run["stop"], file=sys.stderr)
        continue
    with path.open() if path.exists() else gzip.open(str(path)+".gz","rt") as f:
        samples = [json.loads(line) for line in f]
    if not samples:
        continue
    cli = run["cli"]
    complete = not run["stop"] and run["exit"] == 0 and len(run["requests"]) == len(cli["jobs"])
    if not complete:
        print(folder.name, "incomplete", run["stop"], run["exit"], file=sys.stderr)
    def peak(k):
        return max(s.get(k,0) for s in samples)
    resources = [peak("rss_kib")/2**20, min(s["available_kib"] for s in samples)/2**20,
                 peak("mem_info_vram_used")/2**30, peak("swap_kib")]
    resources.extend(peak(k+"_mc")/1000 for k in ("cpu_tctl","gpu_edge","gpu_junction","gpu_memory","nvme"))
    groups.clear()
    for r in run["requests"]:
        groups[(r["profile"],r["task"])].append(r)
    for (profile,task), rows in groups.items():
        def med(k):
            return statistics.median(r[k] for r in rows)
        tg = [r["tg"] for r in rows if r["tg"] is not None] or [float("nan")]
        exact = sum(r["correct"] for r in rows)
        accepted = complete and not cli["trace"] and exact == len(rows)
        metrics = [med("pp"), statistics.median(tg), min(tg), max(tg), med("ttft_ms")/1000,
                   med("wall_ms")/1000, *resources]
        out.writerow([folder.name, cli["layout"], cli["cpus"], profile, task, int(accepted), len(rows), exact,
                      med("prompt"), med("generated"), *(round(v,3) for v in metrics)])
