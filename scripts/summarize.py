#!/usr/bin/env python3
"""Print medians and ranges from one complete CPU sweep."""

import json
import sys
from pathlib import Path
from statistics import median


def summarize(directory):
    config = json.loads((directory / "session.json").read_text())["config"]
    rows = [json.loads(line) for line in (directory / "bench.jsonl").read_text().splitlines()]
    columns = [(p, 0) for p in config["prompt_tokens"]] + [(0, config["decode_tokens"])]
    titles = [f"PP{p}" if p else f"TG{n}" for p, n in columns]
    print("| Threads | " + " | ".join(titles) + " |")
    print("| ---: |" + " ---: |" * len(columns))
    for cpus in config["cpu_sets"]:
        fields = [str(len(cpus))]
        for prompt, generated in columns:
            case = [r for r in rows if (r["n_threads"], r["n_prompt"], r["n_gen"])
                    == (len(cpus), prompt, generated)]
            if len(case) != 1 or len(case[0]["samples_ts"]) != config["repetitions"]:
                raise ValueError("Missing or repeated workload")
            rates = case[0]["samples_ts"]
            fields.append(f"{median(rates):.2f} ({min(rates):.2f}–{max(rates):.2f})")
        print("| " + " | ".join(fields) + " |")


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
