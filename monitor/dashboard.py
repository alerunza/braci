"""Responsive terminal dashboard and a fixed-size history of observed samples."""

from collections import deque
import curses
from unicodedata import east_asian_width, combining

from monitor.runtime import number


GIB = 1024**3
MIB = 1024**2
NA = "N/A"
RESOURCES = (
    ("CPU", "cpu_busy", None), ("GPU", "gpu_busy", None),
    ("RAM", "ram_used", "ram_total"), ("VRAM", "vram_used", "vram_total"),
    ("Swap", "swap_used", "swap_total"),
)


def fmt(value, unit, divisor=1, digits=1):
    value = number(value)
    return NA if value is None else f"{value / divisor:.{digits}f}{unit}"


def utilization(data, key, total):
    value = number(data.get(key))
    if value is None or total is None:
        return value
    capacity = number(data.get(total))
    if capacity == 0 and value == 0:
        return 0
    return 100 * value / capacity if capacity else None


class History:
    def __init__(self, limit=120):
        self.rows = deque(maxlen=limit)

    def append(self, data, *, replay=False):
        if data.get("runtime_reset"):
            for row in self.rows:
                row["prefill"] = row["decode"] = None
        row = {key: utilization(data, key, total) for _, key, total in RESOURCES}
        for key in ("prefill", "decode"):
            row[key] = None if replay else number(data.get(key))
        self.rows.append(row)

    def series(self, key, width):
        return [row[key] for row in list(self.rows)[-width:]] if width > 0 else []


def bar(percent, width):
    if percent is None:
        return "·" * width
    filled = round(width * min(100, max(0, percent)) / 100)
    return "━" * filled + "─" * (width - filled)


def spark(values, ceiling=None):
    levels = "▁▂▃▄▅▆▇█"
    peak = max((value for value in values if value is not None), default=None)
    if peak is None:
        return "", None
    scale = ceiling if ceiling is not None else peak
    graph = "".join("·" if value is None else levels[min(7, round(value / scale * 7)) if scale else 0]
                    for value in values)
    return graph, scale


def fit(text, width):
    """Clip and pad printable text by terminal cell width."""
    output = []
    remaining = max(0, width)
    for char in str(text):
        char = char if char.isprintable() else " "
        size = 0 if combining(char) else 2 if east_asian_width(char) in ("W", "F") else 1
        if size > remaining:
            break
        output.append(char)
        remaining -= size
    return "".join(output) + " " * remaining


def resources(data, history, width):
    rows = []
    chart_width = min(36, width - 49) if width >= 60 else 0
    meter_width = max(3, min(14, width - 26))
    for label, key, total in RESOURCES:
        percent = utilization(data, key, total)
        value = fmt(percent, "%")
        if total:
            value = f"{fmt(data.get(key), '', GIB, 1)}/{fmt(data.get(total), '', GIB, 1)} GiB"
        extra = ""
        if chart_width:
            plot, _ = spark(history.series(key, chart_width), 100)
            if plot:
                extra = f"  {plot}"
        rows.append((f"{label:<5} {bar(percent, meter_width)}  {value:<17}{extra}", "amber"))
        if not chart_width:
            plot, _ = spark(history.series(key, max(0, width - 9)), 100)
            if plot:
                rows.append((f"      {plot}", "dim"))
    power = number(data.get("power_average_uw"))
    power_label = (fmt(power, " W", 10**6) + " avg" if power is not None
                   else fmt(data.get("power_input_uw"), " W", 10**6))
    rows.extend([
        (f"RAM available {fmt(data.get('ram_available'), ' GiB', GIB, 2)}", "normal"),
        (f"CPU Tctl {fmt(data.get('cpu_mc'), ' °C', 1000)}   GPU {power_label}", "normal"),
        (f"GPU edge {fmt(data.get('gpu_edge_mc'), ' °C', 1000)}   "
         f"junction {fmt(data.get('gpu_junction_mc'), ' °C', 1000)}", "normal"),
        (f"GPU memory {fmt(data.get('gpu_mem_mc'), ' °C', 1000)}", "normal"),
    ])
    return rows


def inference(data, history, width, label, replay):
    rows = [(label, "dim")]
    if not replay:
        if data.get("metrics_available") is False:
            rows.append(("Metrics unavailable", "dim"))
        phase = data.get("phase") or NA
        rows.append((f"State  {phase}", "orange" if phase not in ("IDLE", NA) else "normal"))
    for key in ("model", "backend", "quantization", "context"):
        value = data.get(key)
        if key == "context" and value is not None:
            value = f"{value:,} tokens" + ("" if replay else " / slot")
        rows.append((f"{key.title():<12} {value if value is not None else NA}", "normal"))
    for name in ("prefill", "decode"):
        source = data.get("rate_sources", {}).get(name)
        rows.append((f"{name.title():<8} {fmt(data.get(name), ' tok/s', digits=2)}"
                     + (f"  {source}" if source else ""), "amber"))
        graph, peak = spark(history.series(name, max(0, min(64, width - 18))))
        if graph:
            rows.append((f"  {graph}  max {peak:.1f}", "dim"))
    rows.append((f"TTFT {fmt(data.get('ttft_ms'), ' ms')}", "normal"))
    if replay:
        rows.append(("Request timings have no sample timestamps", "dim"))
        return rows

    latest = data.get("last_windows", {})
    rows.append(("Last nonempty metric windows", "dim"))
    for name in ("prefill", "decode"):
        value, source = latest.get(name, (None, None))
        rows.append((f"{name.title():<8} {fmt(value, ' tok/s', digits=2)}"
                     + (f"  {source}" if source else ""), "normal"))
    last = data.get("last_request", {})
    rows.append(("Last completed response", "dim"))
    rows.append((f"Prefill {fmt(last.get('prefill'), ' tok/s', digits=2)}", "normal"))
    rows.append((f"Decode  {fmt(last.get('decode'), ' tok/s', digits=2)}", "normal"))
    rows.append((f"TTFT {fmt(last.get('ttft_ms'), ' ms')}   "
                 f"Tokens {fmt(last.get('prompt_n'), '', digits=0)} in / "
                 f"{fmt(last.get('predicted_n'), '', digits=0)} out", "normal"))
    return rows


def profiler(data, replay):
    hits, misses = number(data.get("hits")), number(data.get("misses"))
    rate = 100 * hits / (hits + misses) if hits is not None and misses is not None and hits + misses else None
    upload = (fmt(data["reported_mib"], " MiB") + " reported" if "reported_mib" in data
              else fmt(data.get("upload_bytes"), " MiB", MIB) + (" planned" if "upload_bytes" in data else ""))
    scope = "capture totals" if replay else "observed totals"
    return [
        (f"MoE  {data.get('moe_source', NA)}   ·   {scope}", "dim"),
        (f"Hits {fmt(hits, '', digits=0)}   Misses {fmt(misses, '', digits=0)}   Rate {fmt(rate, '%')}", "normal"),
        (f"Expert upload {upload}", "normal"),
        (f"Vulkan  {data.get('vk_source', NA)}", "dim"),
        ("   ".join(f"{key.upper()} {fmt(data.get(key), ' MiB', MIB)}"
                   for key in ("h2d", "d2d", "d2h")), "normal"),
        (f"Timed copy payload {fmt(data.get('timed_bytes'), ' MiB', MIB)}", "normal"),
    ]


def panel(title, rows, width):
    interior = width - 2
    cap = fit(f"─ {title} ", interior).rstrip()
    title_row = ("╭" + cap.ljust(interior, "─") + "╮", "orange")
    bottom = ("╰" + "─" * interior + "╯", "dim")
    return [[title_row], *[[("│ ", "dim"), (fit(text, width - 4), style), (" │", "dim")]
                           for text, style in rows], [bottom]]


def dashboard(data, history, width, label, *, replay=False):
    """Build styled rows. The caller clips the viewport vertically."""
    if width < 22:
        return [[(fit("Terminal too narrow", width), "orange")]]
    if width < 78:
        return [
            *panel("Inference", inference(data, history, width - 4, label, replay), width),
            *panel("Resources", resources(data, history, width - 4), width),
            *panel("Profiler", profiler(data, replay), width),
        ]
    left = (width - 1) // 2
    right = width - left - 1
    resources_panel = panel("Resources", resources(data, history, left - 4), left)
    inference_panel = panel("Inference", inference(data, history, right - 4, label, replay), right)
    return [
        *((resources_panel[i] if i < len(resources_panel) else [(" " * left, "normal")])
          + [(" ", "normal")]
          + (inference_panel[i] if i < len(inference_panel) else [(" " * right, "normal")])
          for i in range(max(len(resources_panel), len(inference_panel)))),
        *panel("Profiler", profiler(data, replay), width),
    ]


def palette():
    styles = {"normal": 0, "dim": curses.A_DIM, "orange": curses.A_BOLD, "amber": curses.A_BOLD}
    if not curses.has_colors():
        return styles
    try:
        curses.use_default_colors()
        background = -1
    except curses.error:
        return styles
    colors = (208, 214, 245) if curses.COLORS >= 256 else (curses.COLOR_YELLOW, curses.COLOR_YELLOW, curses.COLOR_WHITE)
    for index, (style, color) in enumerate(zip(("orange", "amber", "dim"), colors, strict=True), 1):
        try:
            curses.init_pair(index, color, background)
            styles[style] = curses.color_pair(index) | (curses.A_BOLD if style == "orange" else 0)
        except curses.error:
            break
    return styles


def draw(screen, data, history, title, label, footer, styles, offset, *, replay=False):
    height, width = screen.getmaxyx()
    screen.erase()
    if height < 3 or width < 2:
        screen.refresh()
        return 0
    width -= 1
    rows = dashboard(data, history, width, label, replay=replay)
    visible = height - 2
    limit = max(0, len(rows) - visible)
    offset = min(max(0, offset), limit)
    screen.addstr(0, 0, fit(f" braci monitor  /  {title}", width), styles["orange"])
    for y, row in enumerate(rows[offset:offset + visible], 1):
        screen.move(y, 0)
        for text, style in row:
            screen.addstr(text, styles[style])
    overhead = data.get("collector_cpu_ms")
    if overhead is not None:
        footer += f"  ·  CPU {overhead:.2f} ms / wall {data['collector_wall_ms']:.2f} ms collect"
    if limit:
        footer += f"  ·  ↑↓ scroll {offset + 1}/{limit + 1}"
    screen.addstr(height - 1, 0, fit(footer, width), styles["dim"])
    screen.refresh()
    return offset
