#!/usr/bin/env python3
"""Guard the single-GPU Qwen4 8K trial on the Phase 2B host. See docs/phase-2b.md."""
import argparse
import hashlib
import json
import os
import platform
import re
import resource
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from benchmark import AI, CACHE, ENV, ROOT, PROFILES, sanitize
from monitor import memory, sensors, sample_drm

G = 2**30
LIB = PROFILES["vulkan"].build / "bin"
SRC = AI / "engines/llama.cpp"
PIN = "441c2309d1ba6f28b2d493b23e308e68211c081c"
MODEL = AI / "models/Qwen4-35B-A3B-Unsloth-abliterated-GGUF"
PREFIX = "Qwen4-35B-A3B-UD-Q4_K_M-abliterated-"
FILES = [MODEL / f"{PREFIX}{i:05d}-of-00002.gguf" for i in (1, 2)]
HASHES = ["5df262e43d7f198698bad5e84b41959eaa2b5f0a2328f5b9692455a32f2e0b88",
          "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4"]
QUESTION = "List the integers from 1 through 20 inclusive, in ascending order, separated by single spaces. Output only the numbers."
ANSWER = " ".join(map(str, range(1, 21)))
TESTS = [("What is 17 + 25? Reply with just the integer.", "42"),
         ("int foo(void) { return 100; } int braci_target(void) { return 731; } "
          "int bar(void) { return 170; } What does braci_target() return? Reply with just the integer.", "731")]
LIMITS = dict(cpu_tctl_mc=85000, gpu_edge_mc=85000, gpu_junction_mc=100000,
              gpu_memory_mc=95000, nvme_mc=70000)
NVME = Path("/sys/block/nvme0n1/stat")


def now():
    return datetime.now(timezone.utc)


def prompt(text):
    return "<|im_start|>user\n" + text + "<|im_end|>\n<|im_start|>assistant\n<think></think>"


def snapshot(paths):
    available, swap = memory()
    row = {key: int(path.read_text()) for key, path in paths.items()}
    row.update(available_kib=available, swap_kib=swap,
               nvme_sectors=int(NVME.read_text().split()[2]),
               full_us=int(Path("/proc/pressure/memory").read_text().split("total=")[-1]))
    return row


def guard(row, initial, budget, total):
    if row["available_kib"] < 3 * 2**20 or row["swap_kib"] > initial["swap_kib"]:
        return "RAM reserve or swap"
    used = row["mem_info_vram_used"]
    if min(total - used, budget - (used - initial["mem_info_vram_used"])) < G:
        return "VRAM reserve"
    for key, limit in LIMITS.items():
        if row[key] >= limit:
            return key
    return None


def monitor(command, env, dest):
    paths = sensors(range(6))
    paths["gpu_memory_mc"] = paths["gpu_edge_mc"].with_name("temp3_input")
    paths["nvme_mc"] = next(p / "temp1_input" for p in Path("/sys/class/hwmon").glob("hwmon*")
                            if (p / "name").read_text().strip() == "nvme")
    info = subprocess.check_output(["vulkaninfo"], env=env, text=True)
    budget = int(re.search(r"^\s*budget\s+= (\d+)", info, re.M)[1])
    total = int(paths["mem_info_vram_used"].with_name("mem_info_vram_total").read_text())
    initial = snapshot(paths)
    if (initial["available_kib"] < 24 * 2**20 or initial["swap_kib"] > 4 or
            min(budget, total - initial["mem_info_vram_used"]) < 5.85 * G or
            guard(initial, initial, budget, total)):
        raise RuntimeError(f"Preflight stopped: budget={budget}, counters={initial}")
    print("Preflight", initial, budget, flush=True)
    metrics = dict(initial=initial, budget_bytes=budget, total_vram_bytes=total, stop=None)
    history = []
    with tempfile.TemporaryFile(dir=CACHE) as log:
        begin = time.monotonic()
        child = subprocess.Popen(command, env=env, cwd=CACHE, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=log)
        proc = Path("/proc") / str(child.pid)
        try:
            while True:
                pid, code, usage = os.wait4(child.pid, os.WNOHANG)
                if pid:
                    child.returncode = os.waitstatus_to_exitcode(code)
                    break
                row = snapshot(paths)
                row["elapsed_ms"] = round((time.monotonic() - begin) * 1000, 3)
                try:
                    row["read_bytes"] = int(re.search(r"^read_bytes: (\d+)", (proc / "io").read_text(), re.M)[1])
                    row["rss_kib"] = int((proc / "statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 1024
                    row["major_faults"] = int((proc / "stat").read_text().rsplit(")", 1)[1].split()[9])
                    sample_drm(proc, metrics)
                except (FileNotFoundError, ProcessLookupError):
                    pass
                history.append(row)
                reason = guard(row, initial, budget, total)
                if row["elapsed_ms"] > 240000:
                    reason = "timeout"
                if len(history) > 20 and row["full_us"] - history[-21]["full_us"] > 200000:
                    reason = "memory stalls"
                if reason and not metrics["stop"]:
                    metrics["stop"] = reason
                    child.kill()
                time.sleep(0.1)
        finally:
            if child.returncode is None:
                child.kill()
                child.wait()
        elapsed = time.monotonic() - begin
        log.seek(0)
        err = sanitize(log.read().decode(errors="replace"))
        lines = [" ".join(line.split()) for line in err.splitlines() if line.strip()]
        (dest / "runtime.txt").write_text("\n".join(lines) + "\n")
        stdout = child.stdout.read().decode()
    (dest / "samples.jsonl").write_text("".join(json.dumps(r) + "\n" for r in history))
    metrics.update(exit_code=child.returncode, elapsed_s=elapsed, max_rss_kib=usage.ru_maxrss,
                   major_faults=usage.ru_majflt, minor_faults=usage.ru_minflt, inblock=usage.ru_inblock,
                   cpu_percent=100 * (usage.ru_utime + usage.ru_stime) / elapsed,
                   nvme_read_bytes=(int(NVME.read_text().split()[2]) - initial["nvme_sectors"]) * 512,
                   min_available_kib=min(r["available_kib"] for r in history),
                   peaks={k: max(r.get(k, 0) for r in history) for k in (*paths, "swap_kib", "read_bytes")})
    return metrics, stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["baseline", "trace"])
    trace = parser.parse_args().mode == "trace"
    tests = [(QUESTION, ANSWER)] if trace else TESTS + [(QUESTION, ANSWER)] * 3
    env = dict(ENV, MESA_SHADER_CACHE_DISABLE="true")
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SRC, text=True).strip() != PIN:
        raise RuntimeError("Bad checkout")
    for path, digest in zip(FILES, HASHES):
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise RuntimeError("Bad weight digest")
            # Release clean verification pages for these two files only.
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    with tempfile.TemporaryDirectory(dir=CACHE) as work:
        exe = Path(work) / "qwen4-run"
        subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-O2", ROOT / "scripts/qwen4-run.cpp",
                        "-I", SRC / "include", "-I", SRC / "ggml/include", "-L", LIB, f"-Wl,-rpath,{LIB}",
                        "-lllama", "-lggml", "-lggml-base", "-o", exe], check=True)
        dest = ROOT / "results/raw" / (now().strftime("%Y%m%dT%H%M%SZ-qwen4-") + ("trace" if trace else "baseline"))
        dest.mkdir()
        if trace:
            env["LLAMA_MOE_CACHE_TRACE"] = str(dest / "routing.mct")
        command = ["taskset", "-c", "0-5", str(exe), str(FILES[0]), *(prompt(q) for q, _ in tests)]
        print(dest.name, flush=True)
        record = dict(run_id=dest.name, utc=now().isoformat(), kernel=platform.release(), engine=PIN,
                      hashes=HASHES, trace=trace, load_mode="dio", argv=[sanitize(x.replace(str(work), "$TEMP")) for x in command])
        metrics, stdout = monitor(command, env, dest)
    record.update(metrics=metrics, client_log=stdout, requests=[])
    for line in stdout.splitlines():
        if line.startswith("load "):
            record["backend_ms"], record["load_ms"] = map(float, line.split()[1:])
        if line.startswith("request "):
            _, n, m, eos, init, pp, ttft, tg, wall, answer = line.split(" ", 9)
            answer = bytes.fromhex(answer).decode(errors="replace")
            expected = tests[len(record["requests"])][1]
            record["requests"].append(dict(prompt_tokens=int(n), generated=int(m), eos=bool(int(eos)),
                init_ms=float(init), prefill_ms=float(pp), ttft_ms=float(ttft), decode_ms=float(tg),
                wall_ms=float(wall), pp_tps=int(n)*1000/float(pp),
                tg_tps=(int(m)-1)*1000/float(tg) if float(tg) else None,
                answer=answer, expected=expected, correct=answer.strip()==expected))
    (dest / "run.json").write_text(json.dumps(record, indent=2) + "\n")
    print(metrics, record["requests"])
    if metrics["exit_code"] or metrics["stop"] or len(record["requests"]) != len(tests):
        raise SystemExit("Stopped. Inspect runtime.txt")


if __name__ == "__main__":
    main()
