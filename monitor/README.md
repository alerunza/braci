# braci monitor

Start from the repository root with Python 3 and a Linux terminal.

```sh
python3 -B -m monitor.braci_monitor --port 8080
python3 -B -m monitor.braci_monitor --replay results/raw/20261212T221143Z-qwen4-trace
python3 -B -m unittest discover -s monitor
```

The dashboard uses the terminal background, amber and orange accents,
and a stacked layout on narrow terminals. Use Up and Down to scroll
and Q to quit. In replay, Space pauses or plays and Left and Right step
through saved samples. Use `--once` for one noninteractive frame.

Live mode reads Linux counters and AMD DRM sensors. Optional `--port`
polls an existing localhost llama-server. The pinned server resets the
`/metrics` throughput gauges after each scrape and accounts for decode
when a slot is released. Empty windows show N/A. The dashboard keeps
the last nonempty window for each phase. When a gauge is empty but
cumulative token and runtime-time counters advance, the dashboard
shows their ratio as a counter window. Decode counter windows count
tokens and the runtime gauge counts decode steps. Both are aggregates.
The dashboard infers phase from `/slots` only when token progress
supports it. Short phases can fall between polls.

The server's `/v1/models` response provides model ID, GGUF file type and
context per slot. The pinned endpoint does not expose a backend name.
To show exact last-request timings, use `--completion-json PATH` and
have an existing client save each final JSON response with `timings`
to that file. Published replay runs use recorded request timings or
medians. Live TTFT requires an explicit `timings.ttft_ms` in the
saved final response. The pinned `/metrics` has no TTFT series.

History holds 120 samples. Replay charts use recorded time samples
and leave per-request timing graphs empty when timestamps are absent.
The footer shows collector CPU and wall time per live refresh, excluding
terminal rendering. Use `--interval 2` to poll less often or
`--card card1` to select a specific AMD DRM card.

Use `--profile-prefix PATH` to read `PATH.moe.jsonl` and `PATH.vk.jsonl`
from braci Profiler. Live totals follow complete lines. Replay totals
cover the entire capture and support the recorded native MoE summary
when sidecars are absent.
