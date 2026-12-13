#!/usr/bin/env python3
"""Rebuild the frozen Phase 3 throughput reference from the four selected loads."""
import json
import statistics
from pathlib import Path

root = Path(__file__).resolve().parents[1]
runs = [f"20261213T{time}Z-p3-dense" for time in ("111752", "112035", "112238", "112441")]
rows = []
config = None
for name in runs:
    run = json.loads((root/"results/raw"/name/"run.json").read_text())
    if run["exit"] or run["stop"] or run["cli"]["trace"]:
        raise ValueError(f"Invalid load {name}")
    batch = []
    for i, request in enumerate(run["requests"]):
        if request["profile"] != "fourwide" or request["task"] != "seq":
            continue
        if not request["correct"] or request["generated"] != 50 or request["prompt"] != 36:
            raise ValueError(f"Control mismatch in {name}")
        measured = dict(engine=run["engine"], sha256=run["hashes"], argv=run["argv"][:7]+run["argv"][7+2*i:9+2*i])
        if config is not None and config != measured:
            raise ValueError("Mixed settings")
        config = measured
        batch.append(request)
    if len(batch) != 3:
        raise ValueError(f"Expected three controls in {name}")
    rows.extend(batch)

report = dict(scope="Stock sequence throughput only. Retain base/ref for exact compact JSON.",
              runs=runs, requests=len(rows), layout="dense", profile="fourwide", context=8192,
              control=config, units={"pp":"tokens/s", "tg":"tokens/s", "ttft_ms":"ms", "wall_ms":"ms"})
for key in report["units"]:
    values = [r[key] for r in rows]
    report[key] = dict(median=statistics.median(values), minimum=min(values), maximum=max(values))
print(json.dumps(report, indent=2))
