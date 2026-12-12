"""Small Linux child-process monitor. All sensor queries are read-only."""

import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path


def read_number(path):
    try:
        return int(path.read_text())
    except (OSError, ValueError):
        return None


def memory():
    fields = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        key, value = line.split(":")
        if key in ("MemAvailable", "SwapTotal", "SwapFree"):
            fields[key] = int(value.split()[0])
    return fields["MemAvailable"], fields["SwapTotal"] - fields["SwapFree"]


def sensors(cpus):
    paths = {f"cpu{i}_khz": Path(f"/sys/devices/system/cpu/cpu{i}/cpufreq/scaling_cur_freq")
             for i in cpus}
    for dev in Path("/sys/class/hwmon").glob("hwmon*"):
        name = (dev / "name").read_text().strip()
        if name == "k10temp":
            paths["cpu_tctl_mc"] = dev / "temp1_input"
        if name == "amdgpu":
            paths["gpu_power_uw"] = dev / "power1_average"
            paths["gpu_edge_mc"] = dev / "temp1_input"
            paths["gpu_junction_mc"] = dev / "temp2_input"
            paths["gpu_clock_hz"] = dev / "freq1_input"
            for field in ("mem_info_vram_used", "mem_info_gtt_used", "gpu_busy_percent"):
                paths[field] = dev / "device" / field
    return paths


def sample_drm(proc, metrics):
    """Keep per-client high water marks, ignoring duplicate DRM file descriptors."""
    for info in (proc / "fdinfo").iterdir():
        try:
            data = info.read_text()
        except OSError:
            continue
        if "drm-driver:" not in data or "amdgpu" not in data:
            continue
        for line in data.splitlines():
            field, _, value = line.partition(":")
            parts = value.split()
            if len(parts) != 2 or not parts[0].isdigit():
                continue
            if field in ("drm-memory-vram", "drm-resident-vram", "drm-memory-gtt") and parts[1] == "KiB":
                name = "peak_" + field.replace("-", "_") + "_kib"
            elif field in ("drm-engine-compute", "drm-engine-gfx") and parts[1] == "ns":
                name = "sampled_" + field.replace("-", "_") + "_ns"
            else:
                continue
            metrics[name] = max(metrics.get(name, 0), int(parts[0]))


def measure(command, env, cpus, interval, cache, *, gpu=False):
    """Report child resource usage and sampled system extrema over one invocation."""
    available, swap = memory()
    if available < 4 * 1024**2:
        raise RuntimeError("Insufficient free margin for the control")
    paths = sensors(cpus)
    stop = threading.Event()
    metrics = dict(min_available_kib=available, initial_swap_kib=swap,
                   peak_swap_kib=swap, samples=0, stop_reason=None)
    initial = total = None
    if "mem_info_vram_used" in paths:
        vram = paths["mem_info_vram_used"]
        total = read_number(vram.with_name("mem_info_vram_total"))
        initial = read_number(vram)
        metrics.update(initial_vram_bytes=initial, total_vram_bytes=total)
    if gpu and (not total or initial is None or total - initial < 2 * 1024**3):
        raise RuntimeError("Need readable AMD VRAM counters and 2 GiB free for this control")
    pinned = set()

    def sample():
        while not stop.is_set():
            avail, used = memory()
            metrics["samples"] += 1
            metrics["min_available_kib"] = min(metrics["min_available_kib"], avail)
            metrics["peak_swap_kib"] = max(metrics["peak_swap_kib"], used)
            if avail < 3 * 1024**2 or used > swap or time.monotonic() - start > 300:
                metrics["stop_reason"] = "memory, swap or time limit"
                child.terminate()
                return
            for key, path in paths.items():
                value = read_number(path)
                if gpu and key == "mem_info_vram_used" and (value is None or total - value < 1024**3):
                    metrics["stop_reason"] = "VRAM margin below 1 GiB or counter unavailable"
                    child.terminate()
                    return
                if value is not None:
                    field = "peak_" + ("cpu_khz" if key.endswith("_khz") else key)
                    metrics[field] = max(metrics.get(field, value), value)
            try:
                if total:
                    sample_drm(proc, metrics)
                for line in (proc / "io").read_text().splitlines():
                    if line.startswith("read_bytes:"):
                        metrics["sampled_read_bytes"] = int(line.split()[1])
                for tid in (proc / "task").iterdir():
                    mask = os.sched_getaffinity(int(tid.name))
                    if len(mask) == 1:
                        pinned.update(mask)
            except OSError:
                pass  # The child or one of its workers exited between reads.
            stop.wait(interval)

    with tempfile.TemporaryFile(dir=cache) as log:
        start = time.monotonic()
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=log, cwd=cache, env=env)
        proc = Path("/proc") / str(child.pid)
        monitor = threading.Thread(target=sample, daemon=True)
        monitor.start()
        try:
            first = child.stdout.read(1)
            first_ms = (time.monotonic() - start) * 1000 if first else None
            output = first + child.stdout.read()
            _, status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(status)
            elapsed = time.monotonic() - start
        finally:
            stop.set()
            monitor.join()
            child.stdout.close()
            if child.returncode is None:
                child.kill()
                child.wait()
        log.seek(0)
        stderr = log.read().decode(errors="replace")
    metrics.update(wall_ms=round(elapsed * 1000, 3), first_stdout_ms=first_ms,
                   cpu_percent=round(100 * (usage.ru_utime + usage.ru_stime) / elapsed, 2),
                   max_rss_kib=usage.ru_maxrss, major_faults=usage.ru_majflt,
                   input_blocks=usage.ru_inblock, pinned_cpus_seen=sorted(pinned),
                   exit_code=child.returncode)
    return metrics, output.decode(errors="replace"), stderr
