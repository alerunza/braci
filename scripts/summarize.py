#!/usr/bin/env python3
"""Summarize a thread sweep or compare matched CPU and GPU reference runs."""

import json
import sys
from pathlib import Path
from statistics import median


def read_rows(directory, name):
    return [json.loads(line) for line in (directory / name).read_text().splitlines()]


def spread(samples):
    return f"{median(samples):.2f} ({min(samples):.2f}–{max(samples):.2f})"


def summarize(directory):
    config = json.loads((directory / "session.json").read_text())["config"]
    rows = read_rows(directory, "bench.jsonl")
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
            fields.append(spread(case[0]["samples_ts"]))
        print("| " + " | ".join(fields) + " |")


def compare(cpu, gpu):
    directories = (cpu, gpu)
    meta = [json.loads((d / "session.json").read_text()) for d in directories]
    if ([s["backend"] for s in meta] != ["vk-cpu", "vulkan"]
            or any(s["stage"] != "reference" for s in meta)
            or meta[0]["config"] != meta[1]["config"]):
        raise ValueError("Expected matched vk-cpu and vulkan reference sessions")
    config = meta[0]["config"]
    reps = config["repetitions"]
    runs = []
    for d in directories:
        rows = read_rows(d, "runs.jsonl")
        indexed = {r["run_id"].split("/")[-1]: r for r in rows}
        if len(indexed) != len(rows) or any(r["metrics"]["exit_code"] or r["metrics"]["stop_reason"]
                                             for r in rows):
            raise ValueError("Repeated or incomplete runs")
        runs.append(indexed)
    if runs[0].keys() != runs[1].keys():
        raise ValueError("Unmatched run labels")
    for label in runs[0]:
        commands = [s[label]["argv"].copy() for s in runs]
        for cmd in commands:
            for flag in ("-dev", "-ngl"):
                cmd[cmd.index(flag) + 1] = "*"
        if commands[0] != commands[1]:
            raise ValueError(f"{label}: different settings or prompt")

    benches = [read_rows(d, "bench.jsonl") for d in directories]
    print("| Workload | CPU tok/s | Vulkan tok/s | Vulkan / CPU |")
    print("| --- | ---: | ---: | ---: |")
    for p, n in [(p, 0) for p in config["prompt_tokens"]] + [(0, config["decode_tokens"])]:
        samples = []
        for rows in benches:
            case = [r for r in rows if (r["n_prompt"], r["n_gen"]) == (p, n)]
            if len(case) != 1 or len(case[0]["samples_ts"]) != reps:
                raise ValueError("Incomplete benchmark")
            samples.append(case[0]["samples_ts"])
        name = f"PP{p}" if p else f"TG{n}"
        print(f"| {name} | {spread(samples[0])} | {spread(samples[1])} | "
              f"{median(samples[1])/median(samples[0]):.2f}× |")

    print("\n| Prompt | CPU first byte (ms) | Vulkan first byte (ms) | CPU correct | Vulkan correct |")
    print("| --- | ---: | ---: | ---: | ---: |")
    for key in ["warm", "isolated"] + [f"lookup-{p}" for p in config["prompt_tokens"]]:
        groups = [[side[f"{key}-{i+1}"] for i in range(reps)] for side in runs]
        fields = [spread([r["metrics"]["first_stdout_ms"] for r in group]) for group in groups]
        fields.extend(f"{sum(r['correct'] for r in group)}/{reps}" for group in groups)
        print("| " + " | ".join([key, *fields]) + " |")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        summarize(Path(sys.argv[1]))
    elif len(sys.argv) == 3:
        compare(Path(sys.argv[1]), Path(sys.argv[2]))
    else:
        sys.exit("Usage: summarize.py SESSION [MATCHING_VULKAN_SESSION]")
