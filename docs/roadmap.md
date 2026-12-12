# Research roadmap

Revised 2026-12-12. [Progress](progress.md) records completed work and
[methodology](methodology.md) defines how to evaluate a change.

## Two ways to judge progress

**Practical use.** Can a person chat, retrieve facts from code and complete
a coding task locally at acceptable latency, quality, memory and power cost?
Start with an 8,192-token context. Provisional decode goals are 10 tokens/s
for usability, 20 desirable and 40 or more as a stretch. Test actual task
success and time to a usable answer. A smaller capable model is a valid
practical outcome.

**Research contribution.** Can an original, reusable software change remove
a measured limitation of a strong existing solution? The proposed milestone
is **at least 20% higher steady-state decode throughput** on held-out tasks
against the best reproducible unmodified llama.cpp configuration found on
the same machine for the same workload. The maintainer must approve the metric
and constraints before implementation. If profiling points to another cost,
agree on a different primary metric and threshold before evaluation.

## Phases and evidence required to advance

| Phase | Question | Evidence or decision |
| --- | --- | --- |
| 0 · Complete | What can we use? | [Inventory](../results/inventory/2026-12-12.md), resource limits and driver checks |
| 1A · Complete | Does the CPU measurement pipeline work? | [Thread sweep and task checks](cpu-baseline.md). Six threads selected for the control |
| 1B · Complete | Does Vulkan actually run the control? | [Matched comparison](vulkan-baseline.md). Both placements failed the two longer C lookups |
| 2A · In progress | Can we load the Q4 target safely? | [Tensor inventory and allocation budget](phase-2a.md). Resolve startup and compute margins, then seek download approval |
| 2B | Can we reproduce one stable local run? | Verify both hashes, placement and lazy reads, then repeat a short known-answer task at 8K with resource and latency logs. Preserve failures |
| 3 | What can existing software achieve? | Tune stock with a fixed search budget. Freeze the best eligible configuration and document applicable alternatives in [related work](related-work.md) |
| 4 | Where does time or energy actually go? | Profile the frozen baseline. Quantify one unresolved cost, its variability, profiler overhead and the largest plausible gain |
| 5 | Is there a testable gap? | Check prior work including open patches. Write a focused proposal, predeclare acceptance and failure rules, and obtain maintainer agreement |
| 6 | Can a minimal change address the cost? | Implement only the approved mechanism, with tests, a bypass and a clean upstream reference |
| 7 | Does the change hold up? | Compare against tuned stock, default where safe, competing methods and the disabled feature. Report uncertainty, regressions and scope |
| 8 | Can others reproduce it? | Prepare code, pinned build instructions, sanitized data, plots and a report including negative results. Get approval for external publication or upstream work |

A configuration sweep, a different quantization or a switch to an existing
backend can improve usability. Attribute that gain to the configuration,
artifact or upstream implementation. The research milestone requires original
code, an explanation of the mechanism and a controlled comparison.

## Choosing one problem

Use the large-model profile to decide which question merits further work.
For scheduling, measure phase times, synchronization and migration costs
against tuned static and existing adaptive policies. For expert management,
measure routing, reuse and transfer stalls. For storage, correlate page
faults with actual reads and pauses. For Vulkan, localize the operation,
time its dispatches and establish numerical checks. For energy, first
establish credible measurement windows and sensor coverage.

For a fixed token count a 1.20× speedup requires saving at least 1/6 of
baseline decode time. If eliminating the entire non-overlapping cost would
save less, that cost alone cannot meet this target. Account for overlap and
the intervention's own cost before choosing a direction.

At Phase 5, record the problem and trace IDs, prior work and remaining gap,
falsifiable prediction, mechanism, implementation boundary, workload split,
controls, thresholds, failure cases and rollback in a versioned proposal under
`docs/research/`. If a solution already exists, reproduce it or refine the
question. If a target is missed, retain the result and agree on any revised
goal prospectively. No design has been selected yet.
