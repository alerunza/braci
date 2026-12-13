#!/usr/bin/env python3
"""Guarded stock llama.cpp Phase 3 comparisons. See docs/competitive.md."""
import argparse
import collections
import hashlib
import json
import os
import platform
import re
import resource
import runpy
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from benchmark import ROOT, CACHE, ENV, sanitize
from monitor import sensors, sample_drm

base = runpy.run_path(str(ROOT / "scripts/run-qwen4.py"))
SRC, LIB, FILES, HASHES = (base[k] for k in ("SRC", "LIB", "FILES", "HASHES"))
WORK = CACHE / "phase3"
G = 2**30
env = dict(ENV, MESA_SHADER_CACHE_DISABLE="true")
# Offload the suffix of the transformer, keeping selected routed matrices on CPU.
layouts = {
    "base": (7, ""),
    "split": (9, r"blk\.3[34]\.ffn_.*_exps\.weight"),
    "dense": (41, r"blk\.([1-9]|[12][0-9]|3[0-7])\.ffn_.*_exps\.weight"),
}
# Threads, logical batch, microbatch, Flash Attention, cache MiB, CPU miss share.
profiles = {
    "ref": "6:64:64:0:0:0", "four": "4:64:64:0:0:0",
    "smt": "12:64:64:0:0:0", "fa": "6:64:64:1:0:0",
    "wide": "6:128:128:0:0:0", "chunk": "6:128:64:0:0:0",
    "cache": "6:64:64:0:256:0", "half": "6:64:64:0:256:0.5",
    "small": "6:64:64:0:128:0", "fourwide": "4:128:128:0:0:0",
    "dynamic": "6:128:128:0:128:0", "cpu95": "6:128:128:0:128:0.95",
    "fourcache": "4:128:128:0:128:0", "fourcpu": "4:128:128:0:128:0.95",
}
tasks = {
    "seq": (base["QUESTION"], base["ANSWER"]),
    "math": base["TESTS"][0],
    "fix": ("""You are a coding agent working on a Python repository. Review these files.
src/bounds.py:
def contains(start, end, x):
    return start <= x <= end

tests/test_bounds.py:
from src.bounds import contains
def test_half_open():
    assert contains(3, 5, 3)
    assert contains(3, 5, 4)
    assert not contains(3, 5, 5)
    assert not contains(3, 3, 3)

The last two assertions fail. Keep the chained comparison and change the minimum number of characters. Return only the corrected return statement with no indentation, code fences or commentary.""",
            "return start <= x < end"),
    "review": ("""You are reviewing a proposed change to a Python task runner.
Inspect the caller and the implementation. Find the exact function that
causes the failing test, and return its qualified name as module.function.
No explanation or Markdown.

# runner.py
from policies import retry_delay
from clock import schedule
def submit(attempt):
    delay = retry_delay(attempt)
    return schedule(delay)

# clock.py
def schedule(seconds):
    return {"wait": seconds}

# policies.py
def retry_delay(attempt):
    return min(60, 2 ** (attempt + 1))

# tests/test_runner.py
from runner import submit
def test_backoff():
    assert submit(0) == {"wait": 1}
    assert submit(1) == {"wait": 2}

# Build output from unrelated modules
""" + "".join(f"PASS tests/test_worker_{i}.py::test_dispatch_{i} (0.01s)\n" for i in range(18)) +
               "FAILED tests/test_runner.py::test_backoff - expected wait 1, got 2",
               "policies.retry_delay"),
    "tool": ("""You are a coding agent. Select the failing test for a targeted rerun.
Available tool: run_tests(path, name). It accepts a file path and a bare test function name.
CI output:
PASSED tests/test_auth.py::test_expired
FAILED tests/test_cache.py::test_eviction - AssertionError: expected 3, got 4
PASSED tests/test_cache.py::test_insert
PASSED tests/test_api.py::test_eviction
Return only compact JSON with keys tool, path, name in that order. Do not execute anything.""",
             '{"tool":"run_tests","path":"tests/test_cache.py","name":"test_eviction"}'),
}


def verify(rehash):
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SRC, text=True).strip() != base["PIN"]:
        raise RuntimeError("Engine revision mismatch")
    subprocess.run(["git", "diff", "--quiet", "HEAD"], cwd=SRC, check=True)
    state = WORK / "verified.json"
    files = []
    for path, digest in zip(FILES, HASHES):
        st = path.stat()
        if rehash:
            h = hashlib.sha256()
            with path.open("rb") as f:
                while data := f.read(8 << 20):
                    h.update(data)
                    if f.tell() % (128 << 20) == 0:
                        os.posix_fadvise(f.fileno(), f.tell() - (128 << 20), 128 << 20, os.POSIX_FADV_DONTNEED)
                os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
            if h.hexdigest() != digest or st.st_mtime_ns != path.stat().st_mtime_ns:
                raise RuntimeError("Weight verification failed")
        files.append([st.st_size, st.st_mtime_ns, st.st_ino, digest])
    if rehash:
        state.write_text(json.dumps(files))
    if files != json.loads(state.read_text()):
        raise RuntimeError("Verify both files with --verify before the sweep")


def fit(layout, profile):
    ngl, pattern = layouts[layout]
    t, b, u, fa, cache, share = profiles[profile].split(":")
    cmd = [str(LIB/"llama-fit-params"), "-m", str(FILES[0]), "--offline", "--load-mode", "dio",
           "--lazy-mode", "on", "--no-host", "--no-repack", "-c", "8192", "-b", b, "-ub", u,
           "-fa", "on" if int(fa) else "off", "-t", t, "-ngl", str(ngl), "-fitp", "on",
           "--moe-cache-mib", cache, "--moe-cache-cpu-share", share]
    if pattern:
        cmd.extend(["-ot", pattern+"=CPU"])
    raw = subprocess.check_output(cmd, env=env, text=True, stderr=subprocess.STDOUT, timeout=30)
    device = list(map(int, re.search(r"^Vulkan0 +(\d+) +(\d+) +(\d+)", raw, re.M).groups()))
    return dict(cmd=list(map(sanitize, cmd)), log=sanitize(raw), vram_mib=sum(device))


def swapout():
    return int(re.search(r"^pswpout (\d+)$", Path("/proc/vmstat").read_text(), re.M)[1])


def release_pages(done):
    # Only the first GGUF during startup. Stop as soon as the model is loaded.
    with FILES[0].open("rb") as f:
        while not done.wait(0.7):
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)


def run(args, jobs, dest, record, exe):
    ngl, pattern = layouts[args.layout]
    cmd = ["taskset", "-c", args.cpus, str(exe), str(FILES[0]), str(ngl), pattern]
    for name, task in jobs:
        cmd += [profiles[name], base["prompt"](tasks[task][0])]
    record["argv"] = [sanitize(x.replace(str(exe), "$CLIENT")) for x in cmd]
    sizes = {}
    for name, _ in jobs:
        if name not in sizes:
            sizes[name] = fit(args.layout, name)
    record["fit"] = sizes
    worst = max(v["vram_mib"] for v in sizes.values())
    required = max(5.85, 5.85 + (worst - 3826)/1024)
    paths = sensors(range(12))
    paths["gpu_memory_mc"] = paths["gpu_edge_mc"].with_name("temp3_input")
    paths["nvme_mc"] = next(p/"temp1_input" for p in Path("/sys/class/hwmon").glob("hwmon*")
                            if (p/"name").read_text().strip() == "nvme")
    for p in FILES:
        with p.open("rb") as f:
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    cg = Path("/sys/fs/cgroup") / Path("/proc/self/cgroup").read_text().strip().split("::")[-1].lstrip("/")
    if (cg/"memory.swap.max").read_text().strip() != "0":
        raise RuntimeError("Require systemd-run --user --scope -p MemorySwapMax=0")
    first = base["snapshot"](paths)
    out = swapout()
    time.sleep(5)
    info = subprocess.check_output(["vulkaninfo"], env=env, text=True, stderr=subprocess.DEVNULL)
    budget = int(re.search(r"^\s*budget\s+= (\d+)", info, re.M)[1])
    total = int(paths["mem_info_vram_used"].with_name("mem_info_vram_total").read_text())
    initial = base["snapshot"](paths)
    record.update(initial=initial, budget=budget, total=total, min_device_gib=required, pswpout=out)
    print(dest.name, "free GiB", initial["available_kib"]/2**20, budget/G, "need", required, flush=True)
    if (initial["available_kib"] < 24*2**20 or initial["swap_kib"] > min(28, first["swap_kib"])
            or out != swapout() or initial["full_us"]-first["full_us"] > 200000
            or min(budget, total-initial["mem_info_vram_used"]) < required*G
            or base["guard"](initial, initial, budget, total)):
        raise RuntimeError("Insufficient headroom")
    if args.trace:
        env["LLAMA_MOE_CACHE_TRACE"] = str(dest/"routing.mct")
    history = collections.deque(maxlen=21)
    done = threading.Event()
    worker = threading.Thread(target=release_pages, args=(done,))
    with tempfile.TemporaryFile(dir=WORK) as log, (dest/"client.txt").open("w+") as stdout, \
            (dest/"samples.jsonl").open("w") as data:
        start = time.monotonic()
        child = subprocess.Popen(cmd, env=env, stdout=stdout, stderr=log)
        proc = Path("/proc")/str(child.pid)
        worker.start()
        try:
            while child.poll() is None:
                if stdout.buffer.tell() > 0:
                    done.set()
                row = base["snapshot"](paths)
                row.update(ns=time.monotonic_ns(), pswpout=swapout())
                history.append(row["full_us"])
                reason = base["guard"](row, initial, budget, total)
                if row["pswpout"] != out:
                    reason = "swap out"
                if len(history)==21 and history[-1]-history[0] > 200000:
                    reason = "memory stalls"
                if time.monotonic()-start > 240:
                    reason = "timeout"
                if reason:
                    record["stop"] = reason
                    child.kill()
                try:
                    row["rss_kib"] = int((proc/"statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")//1024
                    row["faults"] = int((proc/"stat").read_text().rsplit(")",1)[1].split()[9])
                    sample_drm(proc, row)
                except (FileNotFoundError, ProcessLookupError):
                    pass
                data.write(json.dumps(row, separators=(",",":"))+"\n")
                if reason:
                    break
                time.sleep(0.1)
        finally:
            done.set()
            if child.poll() is None:
                child.kill()
            record["exit"] = child.wait()
            worker.join()
            log.seek(0)
            (dest/"runtime.txt").write_text(sanitize(log.read().decode(errors="replace")))
    for line in (dest/"client.txt").read_text().splitlines():
        if line.startswith("request "):
            _, i, lo, hi, n, m, eos, init, pp, ttft, tg, wall, answer = line.split(" ",12)
            name, task = jobs[int(i)]
            text = bytes.fromhex(answer).decode(errors="replace")
            ok = text.strip() == tasks[task][1] and bool(int(eos))
            rec = dict(profile=name, task=task, start_ns=int(lo), end_ns=int(hi), prompt=int(n),
                       generated=int(m), eos=bool(int(eos)), init_ms=float(init), ttft_ms=float(ttft),
                       pp=int(n)*1000/float(pp), tg=(int(m)-1)*1000/float(tg) if float(tg) else None,
                       wall_ms=float(wall), correct=ok, answer=text)
            record["requests"].append(rec)
            print(name, task, n, m, ok, round(rec["pp"],2), round(rec["tg"] or 0,2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--cpus", choices=["0-5","0-11"], default="0-5")
    parser.add_argument("layout", choices=layouts, nargs="?")
    parser.add_argument("jobs", nargs="*", help="profile/task, e.g. ref/seq")
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0,0))
    WORK.mkdir(exist_ok=True)
    verify(args.verify)
    if not args.layout:
        return
    jobs = [job.split("/") for job in args.jobs]
    if not jobs or (args.trace and len(jobs)!=1):
        parser.error("Provide jobs or one trace job")
    for name, task in jobs:
        if name not in profiles or task not in tasks or (args.layout=="base" and int(profiles[name].split(":")[4])):
            parser.error("Invalid job")
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        exe = Path(tmp)/"competitive"
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-O2", ROOT/"scripts/competitive.cpp",
                        "-I", SRC/"include", "-I", SRC/"ggml/include", "-L", LIB, f"-Wl,-rpath,{LIB}",
                        "-lllama", "-lggml", "-lggml-base", "-o", exe], check=True)
        now = base["now"]()
        dest = ROOT/"results/raw"/(now.strftime("%Y%m%dT%H%M%SZ-p3-")+args.layout)
        dest.mkdir()
        record = dict(utc=now.isoformat(), run_id=dest.name, kernel=platform.release(), engine=base["PIN"],
                      hashes=HASHES, cli=vars(args), requests=[], stop=None)
        try:
            run(args, jobs, dest, record, exe)
        except Exception as exc:
            record["stop"] = sanitize(str(exc))
            raise
        finally:
            (dest/"run.json").write_text(json.dumps(record, indent=2)+"\n")
        if record["exit"] or record["stop"] or len(record["requests"]) != len(jobs):
            raise SystemExit(f"Stopped: {record['stop']} exit {record['exit']}")


if __name__ == "__main__":
    main()
