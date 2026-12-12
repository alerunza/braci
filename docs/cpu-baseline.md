# Phase 1A · CPU control

**Question.** How do prompt processing and single-token generation scale with
CPU threads on a Ryzen 5 3600? This is a pipeline and timing check with a small
dense model. Qwen4 has a different architecture, weight layout and memory demand.

## Results · 2026-12-12

The [synthetic sweep](../results/raw/20261212T000851Z-sweep/bench.jsonl)
used Qwen2.5-Coder-0.5B-Instruct Q4_K_M on CPU only. Rates are median
tokens per second (minimum–maximum) across three timed samples per cell.
PP measures prompt processing. TG measures single-token generation.

| Threads | PP512 | PP2048 | TG128 |
| ---: | ---: | ---: | ---: |
| 1 | 71.73 (71.59–71.77) | 60.11 (59.85–60.19) | 29.63 (29.62–29.68) |
| 2 | 136.83 (136.52–137.37) | 112.28 (111.59–112.37) | 52.17 (51.99–52.23) |
| 4 | 265.46 (264.99–265.61) | 216.32 (216.27–216.34) | 80.92 (80.77–81.09) |
| 6 | 378.01 (377.81–381.06) | 286.13 (285.91–295.22) | 79.16 (78.13–80.77) |
| 8 | 312.88 (291.74–313.62) | 264.72 (260.79–265.58) | 77.04 (75.45–77.05) |
| 12 | 343.70 (342.08–375.72) | 267.73 (251.38–309.93) | 65.30 (43.92–70.42) |

Six threads gave the highest median prompt throughput at both lengths.
Generation improved through four threads and then leveled off. Its median
at six threads was within 2.2% of the four-thread result. Keep six threads
as the common reference for the next comparison. A split of six prompt
threads and four generation threads is a separate, untested candidate.

The [process metrics](../results/raw/20261212T000851Z-sweep/runs.jsonl)
show a peak RSS of 655.23 MiB and a maximum sampled CPU Tctl of 79 °C
in the sweep. No swap usage, major page faults or physical reads were
observed during the sweep. The monitor saw all requested CPU masks.
Thread counts ran in ascending order on a live desktop. The spread at
12 threads and small sample count limit conclusions about scheduling,
memory saturation and thermal effects. All 54 timing samples are included.

### Task checks at six threads

The table gives median milliseconds (minimum–maximum) across three fresh
processes per prompt, with the file cache likely warm. The first arithmetic
process is separate. It answered correctly in 425 ms, with output at 348 ms.

| Input | Tokens | Expected | Observed on all three runs | Launch to first byte (ms) | Launch to exit (ms) |
| --- | ---: | --- | --- | ---: | ---: |
| [Arithmetic](../results/raw/20261212T001725Z-control/runs.jsonl) | 35 | 42 | 42 | 343 (341–345) | 416 (414–418) |
| [Isolated function](../results/raw/20261212T001757Z-isolated/runs.jsonl) | 53 | 731 | 731 | 385 (385–391) | 471 (471–479) |
| [C listing](../results/raw/20261212T001727Z-retrieval/runs.jsonl) | 512 | 731 | 100 | 1801 (1658–1871) | 1901 (1761–1974) |
| [C listing](../results/raw/20261212T001727Z-retrieval/runs.jsonl) | 2048 | 731 | 170 | 7546 (7141–7569) | 7665 (7242–7671) |

Both longer prompts failed every time. The model returned values from other
functions. The isolated test was added after the failure to check whether the
same question worked without distractors. Input length and distractor count
changed together. These tests cannot separate their effects or attribute the
failure to quantization. They establish a useful failure case for future runs.

Across all 32 measured processes, peak RSS reached 729.38 MiB, available RAM
stayed above 25 GiB and swap remained unused. No process had a major fault.
An 8192-token context was allocated for completion tests. The longest actual
prompt contained 2048 tokens.

### Affinity correction

The preliminary [control](../results/raw/20261212T000846Z-control/),
[retrieval](../results/raw/20261212T001625Z-retrieval/) and
[isolated check](../results/raw/20261212T001656Z-isolated/) used taskset and
six threads. In one 512-token run the monitor observed a single-CPU mask
only for CPU 0. The process used more than five core equivalents on average.
The [pinned code](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/common/common.cpp#L309-L320)
copies affinity settings only when the batch thread count is unset.
The original command set `-tb 6`. All completion tests were repeated with
`-Cb 0x3f --cpu-strict-batch 1`. The table uses these repeats, which showed
all six CPU IDs. Answers stayed identical. The synthetic sweep uses its own
thread pool and required no change.

## Reproduce the experiment

Use the [host inventory](../results/inventory/2026-12-12.md) and
[model manifest](sources.md) for the reference system. The Linux scripts
use Bash, Git, curl, coreutils, GNU Make, CMake, GCC, OpenMP, OpenSSL,
util-linux (taskset) and Python 3.11+ with its standard library.
Run from the repository root. Read the scripts before running them.

The default workspace is `~/ai`. Set `AI_ROOT` to an absolute path outside
this repository to use a different location. The fetch script downloads
491400064 bytes of weights and verifies them. The build script fetches the
pinned source when absent and refuses to replace an unexpected checkout.

```bash
export AI_ROOT="$HOME/ai"
bash scripts/fetch-control.sh
bash scripts/build-llama.sh
bin="$AI_ROOT/engines/build-cpu-441c2309d1ba/bin"
"$bin/llama-completion" --version
"$bin/llama-cli" --list-devices
"$bin/llama-completion" --help
"$bin/llama-bench" --help
lscpu -e=CPU,SOCKET,CORE,CACHE
```

Check the CPU IDs in [cpu-baseline.json](../configs/cpu-baseline.json)
against the local topology before running the measurements. The reference
processor exposes two L3 groups. The first six logical CPUs use six different
physical cores. The two- and four-thread cases spread across both groups.
Eight threads add the siblings of CPUs 0 and 3. Twelve use all siblings.
Each process starts with taskset and the runtime requests strict placement.
Keep other activity low and run the stages sequentially.

```bash
python3 -B scripts/benchmark.py control
python3 -B scripts/benchmark.py sweep
python3 -B scripts/benchmark.py retrieval
python3 -B scripts/benchmark.py isolated
# Replace SESSION with the UTC timestamp printed by the sweep.
python3 -B scripts/summarize.py results/raw/SESSION-sweep
```

Only the fetch and build steps need upstream access on a fresh machine.
The runner reads the GGUF from `models/`, binaries from `engines/` and
keeps temporary files in `cache/` below AI_ROOT. It launches local processes
with a minimal environment, no tools or server. Review outputs before sharing.

### What the runs measure

- **Control.** One initial process and three repeats answer the same arithmetic
  question. SHA-256 verification reads the whole model before each stage, so
  the first load is not a cold disk benchmark. Processes do not share a KV cache.
- **Sweep.** Each thread count launches one llama-bench process. PP512 and
  PP2048 measure how fast the model processes 512 and 2048 input tokens.
  TG128 measures 128 successive single-token evaluations from depth zero.
  Each case has an internal warm-up and three timed samples. The pinned
  [benchmark implementation](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/tools/llama-bench/llama-bench.cpp)
  uses pseudo-random token IDs and sizes each context for its workload.
  These rates exclude startup, text sampling and a preceding conversation.
- **Retrieval.** A generated C listing contains a function with a known return
  value near the middle. The pinned tokenizer checks the full input length
  including ChatML delimiters. Three repeats per length test exact answers.
  This tests finding a literal in code. The program never runs model output.
- **Isolated.** Ask the same question about the target function alone.
- **Real prompts.** llama-completion uses one 8192-token context, six threads
  for both phases, greedy sampling, temperature 0, seed argument 42, no warm-up
  and a maximum of 128 output tokens. Generation stops at end of text.
  The runner compares trimmed output after removing the runtime end marker.
  Repeats of one prompt do not count as independent measures of model quality.
- **Shared settings.** CPU only, memory-mapped weights, lazy mode off,
  512-token batch and microbatch, FP16 key/value cache and Flash Attention off.
  The system page cache stays intact. The runner stops a child if available
  RAM falls below 3 GiB, swap grows or the process exceeds 300 seconds.

### Environment and interpretation

Omarchy 4.6.1, Linux 7.3.6-17-omarchy, performance governor, GCC 16.2.1,
GNU Make 4.4.1, CMake 4.5.1, OpenMP 5.2, glibc 2.44, Python 3.14.10.
The [build](../scripts/build-llama.sh) uses Release, `-O3 -march=native`
and `-fopenmp` for the CPU backend. The shallow checkout reports
`1.1.1-dev (build 1, commit 441c230)`. Use the full commit in session.json
for replication. The CLI device list was empty as expected. The compiler
reported deprecations in upstream multimedia and filesystem code.

The CPU-only runtime warns that it ignores the explicit zero GPU layer setting.
It also reclassifies vocabulary entry 128247 (`</s>`) as a control token.
Logs report seed 4294967295. The [seed query](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-sampler.cpp#L4323-L4347)
returns this sentinel for the greedy chain. No random token draw is needed.
The runtime's [load timer](https://github.com/ggml-org/llama.cpp/blob/441c2309d1ba6f28b2d493b23e308e68211c081c/src/llama-context.cpp#L980-L984)
overlaps the first evaluation after a timing reset. Do not add it to prompt
time or interpret it as isolated file I/O.

## Raw data schema

Each directory in [results/raw](../results/raw/) contains a UTC session ID.

| File | Contents |
| --- | --- |
| `session.json` | Stage, version, OS kernel and configuration including revisions, hash, CPU sets and requested sample interval |
| `runs.jsonl` | One row per child with run ID, UTC start, argument vector, stdout, metrics and any answer check. Replace literal `$AI_ROOT` with the workspace path |
| `<label>.txt` | Sanitized stderr, including warnings and timings, named for the last part of the run ID |
| `bench.jsonl` | Sweep and reference stages. One row per workload with the upstream fields and run ID. Paired samples_ns and samples_ts give duration in ns and tokens/s |

Metrics span each entire process, including warm-ups. Wall time runs from launch
through exit. First stdout measures time to the first byte, including startup
and pipe buffering. It is only a response-latency proxy for completion runs.
The operating system supplies maximum resident set size (RSS), major page faults,
input blocks and CPU time via wait4. CPU usage of 100% corresponds to one core.
The monitor samples system memory, sensors, process I/O and worker affinity
about every 100 ms. Short spikes and final reads may be missed. The pinned CPU
list is the union of observed single-CPU masks. Missing metrics are unknown.
Memory suffixes use KiB, amdgpu memory counters use bytes, temperatures use
millidegrees Celsius, frequencies use kHz or Hz as named, and GPU power uses
microwatts. GPU counters include desktop activity. Whole-system power is unknown.
