"""Linux inference monitor for llama.cpp and recorded braci runs."""

import argparse
from collections import defaultdict
import curses
import json
import math
from os import fstat
from pathlib import Path
import re
from statistics import median
import time


from monitor.dashboard import History, dashboard, draw, palette
from monitor.runtime import Runtime, number, parse_metrics, recorded_model


CACHE_SUMMARY = re.compile(
    r"^llama_moe_cache: ubatch +(?:<=|>) 8: hits = (\d+), misses = (\d+)"
    r".*?, uploaded = (\d+(?:\.\d+)?) MiB$"
)


def read_text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def read_int(path):
    try:
        return int(read_text(path).strip())
    except ValueError:
        return None


def cpu_ticks(text):
    fields = text.partition("\n")[0].split()
    if not fields or fields[0] != "cpu" or len(fields) < 6:
        return None
    try:
        ticks = list(map(int, fields[1:9]))
    except ValueError:
        return None
    # guest and guest_nice are already included in user and nice.
    return sum(ticks), ticks[3] + ticks[4]


def cpu_load(previous, current):
    if previous is None or current is None:
        return None
    total = current[0] - previous[0]
    idle = current[1] - previous[1]
    return 100 * (total - idle) / total if 0 <= idle <= total and total > 0 else None


def memory(text):
    fields = {}
    for line in text.splitlines():
        key, _, content = line.partition(":")
        pieces = content.split()
        if key in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree") and len(pieces) == 2:
            if pieces[1] == "kB" and pieces[0].isdigit():
                fields[key] = int(pieces[0]) * 1024

    def used(total, free):
        capacity, available = fields.get(total), fields.get(free)
        return capacity - available if capacity is not None and available is not None and capacity >= available else None

    return {"ram_total": fields.get("MemTotal"), "ram_used": used("MemTotal", "MemAvailable"),
            "ram_available": fields.get("MemAvailable"), "swap_total": fields.get("SwapTotal"),
            "swap_used": used("SwapTotal", "SwapFree")}


class LinuxTelemetry:
    def __init__(self, card=None, *, proc=Path("/proc"), sys=Path("/sys")):
        self.proc = proc
        self.previous_cpu = None
        cards = sys / "class/drm"
        gpu = None
        for candidate in ([cards / card] if card else sorted(cards.glob("card*"))):
            if not re.fullmatch(r"card\d+", candidate.name):
                continue
            device = candidate / "device"
            if read_text(device / "vendor").strip() == "0x1002" and (device / "mem_info_vram_total").is_file():
                gpu = device
                break

        self.sensors = {}
        if gpu is not None:
            self.sensors.update(vram_used=gpu / "mem_info_vram_used",
                                vram_total=gpu / "mem_info_vram_total",
                                gpu_busy=gpu / "gpu_busy_percent")
            for hw in sorted((gpu / "hwmon").glob("hwmon*")):
                for label in sorted(hw.glob("temp*_label")):
                    name = read_text(label).strip()
                    if name in ("edge", "junction", "mem"):
                        self.sensors[f"gpu_{name}_mc"] = label.with_name(label.name.replace("_label", "_input"))
                for filename, key in (("power1_average", "power_average_uw"),
                                      ("power1_input", "power_input_uw")):
                    if (hw / filename).is_file():
                        self.sensors[key] = hw / filename
        for hw in sorted((sys / "class/hwmon").glob("hwmon*")):
            if read_text(hw / "name").strip() == "k10temp":
                for label in sorted(hw.glob("temp*_label")):
                    if read_text(label).strip() == "Tctl":
                        self.sensors["cpu_mc"] = label.with_name(label.name.replace("_label", "_input"))
                        break
                if "cpu_mc" in self.sensors:
                    break

    def sample(self):
        ticks = cpu_ticks(read_text(self.proc / "stat"))
        data = {"cpu_busy": cpu_load(self.previous_cpu, ticks), **memory(read_text(self.proc / "meminfo"))}
        self.previous_cpu = ticks
        data.update((key, read_int(path)) for key, path in self.sensors.items())
        return data


class ProfileFile:
    """Read each complete sidecar line once, with bounded live catch-up."""

    def __init__(self, path, component):
        self.path, self.component = path, component
        self.identity = None
        self.offset = 0
        self.source = None
        self.totals = defaultdict(int)

    def update(self, limit=64 * 1024):
        try:
            with self.path.open("rb") as file:
                stat = fstat(file.fileno())
                identity = (stat.st_dev, stat.st_ino)
                if self.identity != identity or stat.st_size < self.offset:
                    self.identity, self.offset, self.source = identity, 0, None
                    self.totals.clear()
                file.seek(self.offset)
                remaining = limit
                while remaining is None or remaining > 0:
                    start = file.tell()
                    line = file.readline(64 * 1024)
                    if not line.endswith(b"\n"):
                        break
                    self.offset = file.tell()
                    if remaining is not None:
                        remaining -= self.offset - start
                    self.accept(line)
        except OSError:
            self.identity, self.offset, self.source = None, 0, None
            self.totals.clear()
        return dict(self.totals)

    def accept(self, line):
        try:
            row = json.loads(line)
        except (ValueError, UnicodeError):
            return
        if not isinstance(row, dict):
            return
        kind = row.get("kind")
        if kind == "run":
            if (row.get("version") == 1 and row.get("component", self.component) == self.component
                    and row.get("source") in ("measured", "synthetic")):
                self.source = row["source"]
                self.totals.clear()
            return
        if self.source is None:
            return
        if kind == "lookup" and self.component == "moe":
            keys = ("hits", "misses", "upload_bytes")
            values = [row.get(key) for key in keys]
            if all(type(value) is int and value >= 0 for value in values):
                for key, value in zip(keys, values, strict=True):
                    self.totals[key] += value
        if self.component == "vk" and kind in ("copy", "copy_bytes"):
            amount, direction = row.get("bytes"), row.get("direction")
            if type(amount) is int and amount > 0 and direction in ("h2d", "d2d", "d2h"):
                self.totals[direction] += amount
                if kind == "copy":
                    self.totals["timed_bytes"] += amount


class Profile:
    def __init__(self, prefix):
        self.files = [ProfileFile(Path(f"{prefix}.{part}.jsonl"), part)
                      for part in ("moe", "vk")] if prefix else []

    def sample(self, *, replay=False):
        totals = {}
        for file in self.files:
            totals.update(file.update(None if replay else 64 * 1024))
            if file.source:
                totals[f"{file.component}_source"] = file.source
        return totals


class Replay:
    def __init__(self, directory, profile):
        with (directory / "run.json").open() as file:
            self.run = json.load(file)
        with (directory / "samples.jsonl").open() as file:
            self.samples = [json.loads(line) for line in file if line.strip()]
        valid = all(isinstance(row, dict) and number(row.get("elapsed_ms")) is not None
                    for row in self.samples)
        if not valid or not self.samples:
            raise ValueError("recording needs samples with nonnegative elapsed_ms")
        self.timeline = [row["elapsed_ms"] for row in self.samples]
        if self.timeline != sorted(self.timeline):
            raise ValueError("recording samples must be in time order")
        if not isinstance(self.run, dict):
            raise ValueError("recording run.json must contain an object")
        self.name = self.run.get("run_id") or directory.name
        requests = self.run.get("requests")
        requests = [row for row in requests if isinstance(row, dict)] if isinstance(requests, list) else []
        self.timing_label = ("Recorded request medians" if len(requests) > 1 else "Recorded request timings")
        if requests:
            self.timing_label += f"  ·  {len(requests)} request" + ("s" if len(requests) > 1 else "")
        self.timing = {}
        for key, field in (("prefill", "pp_tps"), ("decode", "tg_tps"), ("ttft_ms", "ttft_ms")):
            values = [value for row in requests if (value := number(row.get(field))) is not None]
            if values:
                self.timing[key] = median(values)
        log = read_text(directory / "runtime.txt")
        self.model = recorded_model(log)
        self.profile = profile.sample(replay=True)
        if not profile.files:
            matches = [match.groups() for line in log.splitlines() if (match := CACHE_SUMMARY.match(line))]
            if matches:
                self.profile = {"moe_source": "recorded llama.cpp summary",
                                "hits": sum(int(h) for h, _, _ in matches),
                                "misses": sum(int(m) for _, m, _ in matches),
                                "reported_mib": sum(float(mib) for _, _, mib in matches)}

    def sample(self, index):
        row = self.samples[index]
        metrics = self.run.get("metrics")
        return {
            "ram_available": scale(row.get("available_kib"), 1024),
            "swap_used": scale(row.get("swap_kib"), 1024),
            "vram_used": row.get("mem_info_vram_used"),
            "vram_total": metrics.get("total_vram_bytes") if isinstance(metrics, dict) else None,
            "gpu_busy": row.get("gpu_busy_percent"),
            "cpu_mc": row.get("cpu_tctl_mc"), "gpu_edge_mc": row.get("gpu_edge_mc"),
            "gpu_junction_mc": row.get("gpu_junction_mc"), "gpu_mem_mc": row.get("gpu_memory_mc"),
            "power_average_uw": row.get("gpu_power_uw"),
            **self.model,
            **self.timing,
            **self.profile,
        }


def scale(value, factor):
    value = number(value)
    return value * factor if value is not None else None


def lines(data, title, runtime_label, *, replay=False):
    history = History()
    history.append(data, replay=replay)
    sections = dashboard(data, history, 108, runtime_label, replay=replay)
    return [f"braci monitor  /  {title}", *["".join(text for text, _ in row).rstrip() for row in sections]]


def sample_live(telemetry, profile, runtime):
    started = time.perf_counter_ns()
    cpu = time.process_time_ns()
    data = {**telemetry.sample(), **runtime.sample(), **profile.sample()}
    data["collector_cpu_ms"] = (time.process_time_ns() - cpu) / 10**6
    data["collector_wall_ms"] = (time.perf_counter_ns() - started) / 10**6
    return data


SCROLL = {curses.KEY_UP: -1, curses.KEY_DOWN: 1, curses.KEY_PPAGE: -10, curses.KEY_NPAGE: 10}


def live_loop(screen, sample, label, interval):
    history, styles, offset = History(), palette(), 0
    while True:
        started = time.monotonic()
        data = sample()
        history.append(data)
        offset = draw(screen, data, history, "LIVE", label, "q quit", styles, offset)
        while (remaining := started + interval - time.monotonic()) > 0:
            screen.timeout(max(1, math.ceil(remaining * 1000)))
            key = screen.getch()
            if key in (ord("q"), 27):
                return
            if key in SCROLL or key == curses.KEY_RESIZE:
                offset = draw(screen, data, history, "LIVE", label, "q quit",
                              styles, offset + SCROLL.get(key, 0))


def replay_loop(screen, replay):
    index, paused = 0, False
    last = len(replay.samples) - 1
    deadline = None
    styles, offset = palette(), 0
    history, previous = History(), None
    while True:
        now = time.monotonic()
        if not paused and index < last:
            if deadline is None:
                deadline = now + (replay.timeline[index + 1] - replay.timeline[index]) / 1000
            while deadline <= now and index < last:
                index += 1
                if index < last:
                    deadline += (replay.timeline[index + 1] - replay.timeline[index]) / 1000
        if previous != index:
            limit = history.rows.maxlen
            if previous is None or index < previous or index - previous >= limit:
                history.rows.clear()
                start = max(0, index - limit + 1)
            else:
                start = previous + 1
            for sample in range(start, index + 1):
                history.append(replay.sample(sample), replay=True)
            previous = index
        title = f"REPLAY  {replay.name}  {replay.timeline[index] / 1000:.2f}s  [{index + 1}/{last + 1}]"
        if paused or index == last:
            title += "  paused" if paused else "  end"
        offset = draw(screen, replay.sample(index), history, title, replay.timing_label,
                      "q quit  ·  space play/pause  ·  ←→ step", styles, offset, replay=True)
        screen.timeout(max(1, math.ceil((deadline - now) * 1000)) if not paused and index < last else -1)
        key = screen.getch()
        if key in (ord("q"), 27):
            return
        if key == ord(" "):
            if index == last:
                index, paused = 0, False
            else:
                paused = not paused
            deadline = None
        elif key in (curses.KEY_LEFT, curses.KEY_RIGHT):
            index = min(last, max(0, index + (1 if key == curses.KEY_RIGHT else -1)))
            paused, deadline = True, None
        elif key in SCROLL:
            offset += SCROLL[key]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, help="directory with run.json and samples.jsonl")
    parser.add_argument("--port", type=int, help="llama-server /metrics on 127.0.0.1")
    parser.add_argument("--completion-json", type=Path, help="latest final response JSON from an existing client")
    parser.add_argument("--card", help="AMD DRM card such as card1")
    parser.add_argument("--profile-prefix", type=Path, help="base path for .moe.jsonl and .vk.jsonl")
    parser.add_argument("--interval", type=float, default=1.0, help="live refresh interval in seconds")
    parser.add_argument("--once", action="store_true", help="print one frame without curses")
    args = parser.parse_args()
    if not 0.25 <= args.interval <= 60:
        parser.error("--interval must be between 0.25 and 60 seconds")
    if args.port is not None and not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.card and not re.fullmatch(r"card\d+", args.card):
        parser.error("--card must use the form cardN")
    if args.replay and (args.port is not None or args.card or args.completion_json):
        parser.error("--port, --card and --completion-json are live-only")
    profile = Profile(args.profile_prefix)
    try:
        if args.replay:
            replay = Replay(args.replay, profile)
            if args.once:
                print("\n".join(lines(replay.sample(-1), f"REPLAY  {replay.name}  final sample",
                                      replay.timing_label, replay=True)))
            else:
                curses.wrapper(replay_loop, replay)
        else:
            telemetry = LinuxTelemetry(args.card)
            runtime = Runtime(args.port, args.completion_json)

            def sample():
                return sample_live(telemetry, profile, runtime)

            label = f"llama-server :{args.port}" if args.port else "Local telemetry  ·  --port for runtime"
            if args.once:
                print("\n".join(lines(sample(), "LIVE", label)))
            else:
                curses.wrapper(live_loop, sample, label, args.interval)
    except (OSError, ValueError, curses.error) as error:
        parser.exit(1, f"braci monitor: {error}\n")
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
