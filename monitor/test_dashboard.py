from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from monitor.dashboard import History, bar, dashboard, fit, spark
from monitor.runtime import CompletionFile, METRICS, Runtime, RuntimeWindow, model_info, parse_metrics, runtime_phase


def body(prefill, decode, tokens, seconds, processing):
    return (
        "# TYPE llamacpp:predicted_tokens_seconds gauge\n"
        f"llamacpp:prompt_tokens_seconds {prefill}\n"
        f"llamacpp:predicted_tokens_seconds {decode}\n"
        f"llamacpp:tokens_predicted_total {tokens}\n"
        f"llamacpp:tokens_predicted_seconds_total {seconds}\n"
        f"llamacpp:requests_processing {processing}\n"
        "llamacpp:requests_deferred 0\n"
    )


class RuntimeTest(unittest.TestCase):
    def test_idle_zeros_preserve_last_seen_rates_and_counters_recover_missed_window(self):
        window = RuntimeWindow()
        first = window.update(parse_metrics(body(40, 0, 0, 0, 1), METRICS), "1")
        self.assertEqual(first["prefill"], 40)
        second = window.update(parse_metrics(body(0, 0, 11, 2, 0), METRICS), "1")
        self.assertEqual(second["decode"], 5.5)
        self.assertEqual(second["rate_sources"]["decode"], "counter window")
        idle = window.update(parse_metrics(body(0, 0, 11, 2, 0), METRICS), "1")
        self.assertNotIn("decode", idle)
        self.assertEqual(idle["last_windows"], {"prefill": (40, "runtime gauge"), "decode": (5.5, "counter window")})
        restarted = window.update(parse_metrics(body(0, 0, 0, 0, 0), METRICS), "2")
        self.assertTrue(restarted["runtime_reset"])
        self.assertEqual(restarted["last_windows"], {})

    def test_parser_rejects_ambiguous_series_and_supports_scientific_notation(self):
        data = parse_metrics(
            'llamacpp:predicted_tokens_seconds{model="A"} 99\n'
            'llamacpp:prompt_tokens_seconds{} 1.2e+2 123\n'
            'llamacpp:predicted_tokens_seconds 3\nllamacpp:predicted_tokens_seconds 4'
        )
        self.assertEqual(data, {"prefill": 120.0})

    def test_runtime_state_needs_positive_evidence(self):
        before = {"is_processing": True, "n_prompt_tokens_processed": 64,
                  "next_token": [{"n_decoded": 0}]}
        after = {**before, "next_token": [{"n_decoded": 1}]}
        self.assertEqual(runtime_phase({}, [before]), "PREFILL")
        self.assertEqual(runtime_phase({}, [after]), "GENERATING")
        self.assertEqual(runtime_phase({}, [before, after]), "MIXED")
        self.assertEqual(runtime_phase({"requests_processing": 1}, None), "ACTIVE")
        self.assertEqual(runtime_phase({"requests_processing": 0}, None), "IDLE")
        self.assertIsNone(runtime_phase({}, None))

    def test_metadata_only_uses_an_unambiguous_model_and_explicit_fields(self):
        model = {"id": "Qwen", "meta": {"n_ctx": 8192, "ftype": 15, "n_ctx_train": 100000}}
        self.assertEqual(model_info({"data": [model]}),
                         {"model": "Qwen", "context": 8192, "quantization": "Q4_K_M"})
        self.assertEqual(model_info({"data": [model, model]}), {})

    def test_completion_json_preserves_last_final_response_after_partial_write(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "completion.json"
            completion = CompletionFile(path)
            self.assertEqual(completion.sample(), {})
            path.write_text(json.dumps({"stop": True, "timings": {"predicted_per_second": 7, "predicted_n": 50}}))
            self.assertEqual(completion.sample(), {"decode": 7, "predicted_n": 50})
            path.write_text('{"stop": false, "timings": {"predicted_per_second": 99}}')
            self.assertEqual(completion.sample()["decode"], 7)
            path.write_text('{"stop":')
            self.assertEqual(completion.sample()["decode"], 7)
            path.write_text('{"stop": true, "timings": {"predicted_per_second": 8, "ttft_ms": 31}}')
            self.assertEqual(completion.sample(), {"decode": 8, "ttft_ms": 31})

    def test_loopback_endpoint_fixture_only_receives_safe_gets(self):
        paths = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                paths.append(self.path)
                docs = {
                    "/metrics": body(40, 0, 0, 0, 1),
                    "/v1/models": '{"data":[{"id":"test-model","meta":{"n_ctx":8192,"ftype":15}}]}',
                    "/slots": '[{"is_processing":true,"n_prompt_tokens_processed":4,"next_token":[{"n_decoded":0}]}]',
                }
                self.send_response(200 if self.path in docs else 404)
                self.send_header("Process-Start-Time-Unix", "42")
                self.end_headers()
                self.wfile.write(docs.get(self.path, "").encode())

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
            worker.start()
            try:
                runtime = Runtime(server.server_port)
                result = runtime.sample()
                self.assertEqual((result["phase"], result["prefill"], result["quantization"]),
                                 ("PREFILL", 40, "Q4_K_M"))
                self.assertEqual(paths, ["/metrics", "/v1/models", "/slots"])
                runtime.sample()
                self.assertEqual(paths[-1], "/metrics")
            finally:
                server.shutdown()
                worker.join()


class DashboardTest(unittest.TestCase):
    def test_history_is_bounded_and_replay_does_not_invent_rates(self):
        history = History(3)
        for value in range(10):
            history.append({"cpu_busy": value, "prefill": value})
        self.assertEqual(history.series("cpu_busy", 3), [7, 8, 9])
        history.append({"runtime_reset": True, "prefill": 3})
        self.assertEqual(history.series("prefill", 3), [None, None, 3])
        history.append({"prefill": 99}, replay=True)
        self.assertEqual(history.series("prefill", 1), [None])
        self.assertEqual(spark([0, None, 100], 100), ("▁·█", 100))

    def test_layout_stacks_and_handles_missing_data_and_wide_text(self):
        history = History()
        history.append({})
        data = {"model": "模型", "gpu_busy": 31}
        for width in (21, 44, 80, 120):
            sections = dashboard(data, history, width, "LIVE")
            for row in sections:
                text = "".join(text for text, _ in row)
                self.assertEqual(fit(text, width), text)
            headings = ["".join(text for text, _ in row) for row in sections]
            same_row = any("Resources" in row and "Inference" in row for row in headings)
            self.assertEqual(same_row, width >= 78)
        self.assertEqual(bar(None, 4), "····")
        self.assertEqual(bar(50, 4), "━━──")
