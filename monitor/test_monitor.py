from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from monitor.braci_monitor import (
    Profile, Replay, cpu_load, cpu_ticks, lines, memory, parse_metrics,
)


class MonitorTest(unittest.TestCase):
    def test_cpu_uses_deltas_and_excludes_guest_counters(self):
        before = cpu_ticks("cpu 10 0 0 90 0 0 0 0 10 0\ncpu0 0")
        after = cpu_ticks("cpu 30 0 0 170 0 0 0 0 30 0")
        self.assertEqual(cpu_load(before, after), 20)
        self.assertIsNone(cpu_load(None, after))
        self.assertIsNone(cpu_load(after, before))

    def test_memory_keeps_missing_values_and_real_zero_swap_distinct(self):
        data = memory("MemTotal: 6000 kB\nMemAvailable: 1000 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB")
        self.assertEqual(data["ram_used"], 5000 * 1024)
        self.assertEqual(data["swap_used"], 0)
        self.assertIsNone(memory("MemTotal: 6000 kB")["ram_used"])

    def test_only_pinned_metrics_and_no_inferred_ttft(self):
        data = parse_metrics("# TYPE llamacpp:prompt_tokens_seconds gauge\n"
                             "llamacpp:prompt_tokens_seconds 3.25\n"
                             "llamacpp:predicted_tokens_seconds NaN\n"
                             "llamacpp:other_metric 200")
        self.assertEqual(data, {"prefill": 3.25})
        self.assertIn("TTFT N/A", "\n".join(lines(data, "LIVE", "test")))

    def test_profile_only_reads_complete_new_records_and_handles_rotation(self):
        with TemporaryDirectory() as work:
            prefix = Path(work) / "trace"
            moe = prefix.with_suffix(".moe.jsonl")
            vk = prefix.with_suffix(".vk.jsonl")
            header = '{"kind":"run","version":1,"component":"moe","source":"measured"}\n'
            moe.write_text(header + '{"kind":"lookup","hits":4')
            vk.write_text('{"kind":"run","version":1,"component":"vk","source":"synthetic"}\n'
                          '{"kind":"copy_bytes","bytes":12,"direction":"h2d"}\n'
                          '{"kind":"copy","bytes":20,"direction":"d2d"}\n')
            profile = Profile(prefix)
            self.assertNotIn("hits", profile.sample())
            with moe.open("a") as out:
                out.write(',"misses":1,"upload_bytes":32}\n')
            row = profile.sample()
            self.assertEqual((row["hits"], row["misses"], row["h2d"], row["timed_bytes"]), (4, 1, 12, 20))
            self.assertEqual((row["moe_source"], row["vk_source"]), ("measured", "synthetic"))
            self.assertEqual(profile.sample(), row)
            moe.write_text(header)
            self.assertNotIn("hits", profile.sample())

    def test_existing_recording_replays_timing_and_cache_summary(self):
        directory = Path(__file__).resolve().parents[1] / "results/raw/20261212T221143Z-qwen4-trace"
        replay = Replay(directory, Profile(None))
        sample = replay.sample(-1)
        self.assertAlmostEqual(sample["ttft_ms"], 3458.341597)
        self.assertEqual((sample["hits"], sample["misses"]), (332, 76))
        self.assertEqual(sample["reported_mib"], 166.84)
        self.assertNotIn("cpu_busy", sample)
