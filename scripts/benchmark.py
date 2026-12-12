#!/usr/bin/env python3
"""Run the pinned Linux CPU control. No network access or model downloads."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from monitor import measure

ROOT = Path(__file__).resolve().parents[1]
AI = Path(os.environ.get("AI_ROOT", Path.home() / "ai")).resolve()
CACHE = AI / "cache/braci"
CFG = json.loads((ROOT / "configs/cpu-baseline.json").read_text())
BUILD = AI / "engines" / ("build-cpu-" + CFG["engine_commit"][:12])
MODEL = AI / "models" / CFG["model"]
# No inherited credentials, command overrides or interactive configuration.
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": str(CACHE),
       "XDG_CACHE_HOME": str(AI / "cache"), "LLAMA_CACHE": str(AI / "cache/llama.cpp"),
       "OMP_DYNAMIC": "FALSE"}


def sanitize(text):
    return text.replace(str(AI), "$AI_ROOT").replace(str(Path.home()), "$HOME")


def verify():
    checkout = AI / "engines/llama.cpp"
    actual = subprocess.check_output(["git", "-C", checkout, "rev-parse", "HEAD"], text=True)
    if actual.strip() != CFG["engine_commit"]:
        raise ValueError("Unexpected source revision")
    with MODEL.open("rb") as model:
        if hashlib.file_digest(model, "sha256").hexdigest() != CFG["sha256"]:
            raise ValueError("Control model hash mismatch")
    cache = (BUILD / "CMakeCache.txt").read_text().splitlines()
    for flag in ["GGML_CPU:BOOL=ON", "GGML_VULKAN:BOOL=OFF", "GGML_HIP:BOOL=OFF",
                 "GGML_NATIVE:BOOL=ON", "GGML_OPENMP:BOOL=ON"]:
        if flag not in cache:
            raise ValueError("Missing build setting " + flag)
    for cpus in CFG["cpu_sets"]:
        if len(set(cpus)) != len(cpus) or not set(cpus) <= os.sched_getaffinity(0):
            raise ValueError("Check configured CPU sets against this machine")
    version = subprocess.check_output([BUILD / "bin/llama-completion", "--version"],
                                      env=ENV, stderr=subprocess.STDOUT, text=True)
    if CFG["engine_commit"][:7] not in version:
        raise ValueError("Unexpected binary version")
    return sanitize(version.strip())


def invocation(cpus, prompt=None):
    n = str(len(cpus))
    mask = hex(sum(1 << i for i in cpus))
    tool = "llama-bench" if prompt is None else "llama-completion"
    args = ["taskset", "-c", ",".join(map(str, cpus)), str(BUILD / "bin" / tool),
            "-m", str(MODEL), "-t", n, "-C", mask,
            "--cpu-strict", "1", "-dev", "none", "-ngl", "0", "-fa", "off",
            "-b", str(CFG["batch"]), "-ub", str(CFG["ubatch"]), "-ctk", "f16", "-ctv", "f16",
            "-lm", "mmap", "-lzm", "off", "-n", str(CFG["decode_tokens"])]
    if prompt is None:
        return args + ["-p", ",".join(map(str, CFG["prompt_tokens"])), "-r",
                       str(CFG["repetitions"]), "-o", "jsonl", "--progress"]
    # Specifying -tb bypasses inheritance of the generation affinity in this revision.
    return args + ["-c", str(CFG["context"]), "-tb", n, "-Cb", mask,
                   "--cpu-strict-batch", "1", "--fit", "off",
                   "--no-conversation", "--no-display-prompt", "--no-warmup", "--offline",
                   "--color", "off", "--seed", "42", "--temp", "0", "-p", prompt]


def run(directory, label, cpus, prompt=None, expected=None):
    command = invocation(cpus, prompt)
    stamp = datetime.now(timezone.utc).isoformat()
    metrics, out, err = measure(command, ENV, cpus, CFG["sample_ms"] / 1000, CACHE)
    out, err = sanitize(out), sanitize(err)
    (directory / (label + ".txt")).write_text(err)
    record = dict(run_id=directory.name + "/" + label, utc=stamp, cpus=cpus, metrics=metrics,
                  argv=[sanitize(a) for a in command], stdout=out)
    if prompt is not None:
        answer = out.strip().removesuffix("[end of text]").strip()
        record.update(expected=expected, answer=answer, correct=answer == expected)
    with (directory / "runs.jsonl").open("a") as log:
        print(json.dumps(record), file=log)
    if metrics["exit_code"] or metrics["stop_reason"]:
        raise RuntimeError(f"{label} stopped. See {directory.name}/{label}.txt")
    if prompt is not None:
        print(label, repr(answer), "PASS" if answer == expected else "FAIL", metrics, flush=True)
        return
    cases = [json.loads(line) for line in out.splitlines()]
    pairs = [(r["n_prompt"], r["n_gen"]) for r in cases]
    if sorted(pairs) != sorted([(p, 0) for p in CFG["prompt_tokens"]] + [(0, CFG["decode_tokens"])]):
        raise ValueError("Unexpected workload")
    for result in cases:
        speeds = result["samples_ts"]
        if (len(speeds) != CFG["repetitions"] or result["n_threads"] != len(cpus)
                or result["n_gpu_layers"] != 0 or min(speeds) <= 0):
            raise ValueError("Unexpected benchmark settings or invalid samples")
        result["run_id"] = record["run_id"]
        with (directory / "bench.jsonl").open("a") as dest:
            print(json.dumps(result), file=dest)
        print(label, result["n_prompt"], result["n_gen"], median(speeds), speeds, flush=True)


def chatml(user):
    return ("<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n"
            f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n")


def retrieval_prompt(target):
    """Make a deterministic C source lookup with the exact requested input size."""
    def count(text):
        output = subprocess.check_output(
            [BUILD / "bin/llama-tokenize", "-m", MODEL, "--ids", "--stdin"],
            env=ENV, input=text, text=True, stderr=subprocess.DEVNULL)
        return len(json.loads(output))

    def render(lines, padding):
        return chatml("Read this C source.\n\n" + "\n".join(lines) +
                      "\n// End" + " here" * padding +
                      "\n\nWhat integer does braci_target() return? Reply with just the integer.")

    # Estimate tokens per function, then fill only the final few with a comment.
    example = "int item_000(void) { return 100; }"
    step = count(render([example] * 2, 0)) - count(render([example], 0))
    line_count = (target - count(render(["int braci_target(void) { return 731; }"], 0))) // step
    lines = [f"int item_{i:03d}(void) {{ return {100 + i}; }}" for i in range(line_count)]
    lines.insert(len(lines) // 2, "int braci_target(void) { return 731; }")
    while (remaining := target - count(render(lines, 0))) < 0:
        lines.pop()
    prompt = render(lines, remaining)
    if count(prompt) != target or "return 731;" not in prompt:
        raise ValueError("Prompt construction failed")
    return prompt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["control", "sweep", "retrieval", "isolated"])
    stage = parser.parse_args().stage
    CACHE.mkdir(parents=True, exist_ok=True)
    version = verify()
    session = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + stage
    directory = ROOT / "results/raw" / session
    directory.mkdir(parents=True)
    print(session, version, flush=True)
    metadata = dict(config=CFG, kernel=platform.release(), version=version,
                    python=platform.python_version(), stage=stage)
    (directory / "session.json").write_text(json.dumps(metadata, indent=2) + "\n")
    cpus = next(c for c in CFG["cpu_sets"] if len(c) == CFG["control_threads"])
    if stage == "control":
        question = (ROOT / "benchmarks/prompts/control.txt").read_text().strip()
        run(directory, "initial", cpus, chatml(question), "42")
        for i in range(CFG["repetitions"]):
            run(directory, f"warm-{i+1}", cpus, chatml(question), "42")
    elif stage == "isolated":
        prompt = chatml("Read this C source.\n\nint braci_target(void) { return 731; }\n\n"
                        "What integer does braci_target() return? Reply with just the integer.")
        for i in range(CFG["repetitions"]):
            run(directory, f"isolated-{i+1}", cpus, prompt, "731")
    elif stage == "retrieval":
        for size in CFG["prompt_tokens"]:
            prompt = retrieval_prompt(size)
            for i in range(CFG["repetitions"]):
                run(directory, f"lookup-{size}-{i+1}", cpus, prompt, "731")
    else:
        for cpus in CFG["cpu_sets"]:
            run(directory, f"threads-{len(cpus)}", cpus)


if __name__ == "__main__":
    main()
