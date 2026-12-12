# braci monitor

Start from the repository root with Python 3 and a Linux terminal.

```sh
python3 -B -m monitor.braci_monitor --port 8080
python3 -B -m monitor.braci_monitor --replay results/raw/20261212T221143Z-qwen4-trace
python3 -B -m unittest monitor.test_monitor
```

Live mode reads Linux counters and AMD DRM sensors. The optional
`--port` polls llama-server's localhost `/metrics` endpoint when the server
has enabled metrics. The prefill and decode values are runtime averages.
Live TTFT is unavailable in this endpoint and displays as N/A.
Use `--card card1` to select a card or `--interval 2` to poll less often.
Collector CPU and wall time are measured per live refresh and exclude
terminal rendering.

Replay follows sample timestamps and shows recorded request medians
when a run contains multiple requests. It uses recorded values only.
Press Space to pause or play and the arrow keys to step. Press Q to
exit either mode. Add `--once` to print a frame without a terminal.

Pass `--profile-prefix /path/to/braci` to read existing
`braci.moe.jsonl` and `braci.vk.jsonl` sidecars. Live totals update
as complete lines become visible. Replay sidecar totals cover the
entire capture. With no sidecars, replay can read a recorded native
MoE summary from `runtime.txt`.
