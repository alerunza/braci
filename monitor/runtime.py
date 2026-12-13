"""Read-only llama.cpp metrics, slot state, and final-response timings."""

from dataclasses import dataclass, field
import http.client
import json
import math
from os import fstat
import re
import time


GAUGES = {
    "llamacpp:prompt_tokens_seconds": "prefill",
    "llamacpp:predicted_tokens_seconds": "decode",
}
METRICS = {
    **GAUGES,
    **{f"llamacpp:{name}": name for name in (
        "requests_processing", "requests_deferred", "prompt_tokens_total",
        "prompt_seconds_total", "tokens_predicted_total", "tokens_predicted_seconds_total",
    )},
}
COUNTERS = {
    "prefill": ("prompt_tokens_total", "prompt_seconds_total"),
    "decode": ("tokens_predicted_total", "tokens_predicted_seconds_total"),
}
# llama_ftype at the pinned revision. Keep unknown codes visible as codes.
FILE_TYPES = {0: "F32", 1: "F16", 7: "Q8_0", 12: "Q3_K_M", 14: "Q4_K_S",
              15: "Q4_K_M", 16: "Q5_K_S", 17: "Q5_K_M", 18: "Q6_K", 30: "IQ4_XS"}
SAMPLE = re.compile(r'^([\w:]+)(\{(?:[^"{}]|"(?:[^"\\]|\\.)*")*\})?\s+(\S+)')


def number(value):
    if type(value) is int and value >= 0:
        return value
    if type(value) is float and math.isfinite(value) and value >= 0:
        return value
    return None


def parse_metrics(text, names=GAUGES):
    """Read only one unlabelled series per supported metric."""
    metrics = {}
    seen = set()
    for line in text.splitlines():
        match = SAMPLE.match(line)
        if not match:
            continue
        name, labels, raw = match.groups()
        if name not in names or labels not in (None, "{}"):
            continue
        key = names[name]
        if key in seen:
            metrics.pop(key, None)
            continue
        seen.add(key)
        try:
            value = number(int(raw) if raw.isdecimal() else float(raw))
        except ValueError:
            continue
        if value is not None:
            metrics[key] = value
    return metrics


def get(port, endpoint, limit):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=0.25)
    try:
        connection.request("GET", endpoint, headers={"Connection": "close"})
        response = connection.getresponse()
        if response.status == 200:
            payload = response.read(limit + 1)
            if len(payload) <= limit:
                return payload, response.getheader("Process-Start-Time-Unix")
    except (OSError, http.client.HTTPException):
        pass
    finally:
        connection.close()
    return None, None


def read_json(payload):
    if payload is not None:
        try:
            return json.loads(payload)
        except (ValueError, UnicodeError):
            pass
    return None


def model_info(payload):
    models = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(models, list) or len(models) != 1 or not isinstance(models[0], dict):
        return {}
    model = models[0]
    meta = model.get("meta")
    meta = meta if isinstance(meta, dict) else {}
    result = {}
    for key in ("id", "backend", "quantization"):
        if isinstance(model.get(key), str) and model[key].strip():
            result["model" if key == "id" else key] = model[key]
    context, ftype = meta.get("n_ctx"), meta.get("ftype")
    if type(context) is int and context > 0:
        result["context"] = context
    if "quantization" not in result and type(ftype) is int and ftype >= 0:
        result["quantization"] = FILE_TYPES.get(ftype, f"GGUF ftype {ftype}")
    return result


def completion_info(payload):
    if not isinstance(payload, dict) or payload.get("stop") is False:
        return {}
    choices = payload.get("choices")
    if isinstance(choices, list) and choices and not any(
        isinstance(choice, dict) and choice.get("finish_reason") for choice in choices
    ):
        return {}
    timings = payload.get("timings")
    if not isinstance(timings, dict):
        return {}
    fields = {"prefill": "prompt_per_second", "decode": "predicted_per_second",
              "ttft_ms": "ttft_ms", "prompt_n": "prompt_n", "predicted_n": "predicted_n"}
    return {key: value for key, name in fields.items()
            if (value := number(timings.get(name))) is not None}


class CompletionFile:
    def __init__(self, path):
        self.path = path
        self.signature = None
        self.latest = {}

    def sample(self):
        if self.path is None:
            return {}
        try:
            with self.path.open("rb") as file:
                info = fstat(file.fileno())
                signature = (info.st_ino, info.st_mtime_ns, info.st_size)
                if self.signature != signature and info.st_size <= 256 * 1024:
                    data = file.read(256 * 1024 + 1)
                    if len(data) <= 256 * 1024:
                        result = completion_info(read_json(data))
                        if result:
                            self.signature, self.latest = signature, result
        except OSError:
            pass
        return self.latest


def runtime_phase(metrics, slots):
    processing = metrics.get("requests_processing")
    deferred = metrics.get("requests_deferred")
    if processing == 0:
        return "QUEUED" if deferred else "IDLE"
    usable = [slot for slot in slots if isinstance(slot, dict)
              and type(slot.get("is_processing")) is bool] if isinstance(slots, list) else []
    active = [slot for slot in usable if slot["is_processing"]]
    if processing is None and not active:
        return "IDLE" if usable else None
    phases = set()
    for slot in active:
        tokens = slot.get("next_token")
        entry = tokens[0] if isinstance(tokens, list) and tokens and isinstance(tokens[0], dict) else {}
        decoded = number(entry.get("n_decoded"))
        prompt = number(slot.get("n_prompt_tokens_processed"))
        if decoded:
            phases.add("GENERATING")
        elif decoded == 0 and prompt:
            phases.add("PREFILL")
    if len(phases) == 2:
        return "MIXED"
    return next(iter(phases), "ACTIVE")


@dataclass
class RuntimeWindow:
    previous: dict = field(default_factory=dict)
    latest: dict = field(default_factory=dict)
    identity: str | None = None

    def update(self, metrics, identity=None):
        reset = (identity is not None and self.identity is not None and identity != self.identity
                 or any(key in metrics and key in self.previous and metrics[key] < self.previous[key]
                        for counters in COUNTERS.values() for key in counters))
        if reset:
            self.previous.clear()
            self.latest.clear()
        if identity is not None:
            self.identity = identity
        rates, sources = {}, {}
        for rate, (tokens, seconds) in COUNTERS.items():
            value = metrics.get(rate)
            if value is not None and value > 0:
                rates[rate], sources[rate] = value, "runtime gauge"
            elif all(key in metrics and key in self.previous for key in (tokens, seconds)):
                count = metrics[tokens] - self.previous[tokens]
                duration = metrics[seconds] - self.previous[seconds]
                if count > 0 and duration > 0:
                    value = number(count / duration)
                    if value is not None:
                        rates[rate], sources[rate] = value, "counter window"
            if rate in rates:
                self.latest[rate] = (rates[rate], sources[rate])
        self.previous = metrics
        return {**rates, "rate_sources": sources, "last_windows": dict(self.latest),
                "runtime_reset": reset}


class Runtime:
    def __init__(self, port, completion_path=None):
        self.port = port
        self.window = RuntimeWindow()
        self.completion = CompletionFile(completion_path)
        self.model = {}
        self.next_model_poll = 0.0
        self.next_slot_poll = 0.0

    def sample(self):
        data = {"last_request": self.completion.sample()}
        if self.port is None:
            return data
        now = time.monotonic()
        payload, identity = get(self.port, "/metrics", 64 * 1024)
        metrics = parse_metrics(payload.decode("ascii", errors="replace"), METRICS) if payload else {}
        windows = self.window.update(metrics, identity)
        data.update(windows)
        if windows["runtime_reset"]:
            self.next_model_poll = self.next_slot_poll = 0.0
            self.model = {}
        if now >= self.next_model_poll:
            payload, _ = get(self.port, "/v1/models", 128 * 1024)
            self.model = model_info(read_json(payload))
            self.next_model_poll = now + 15
        slots = None
        if metrics.get("requests_processing") != 0 and now >= self.next_slot_poll:
            payload, _ = get(self.port, "/slots", 128 * 1024)
            slots = read_json(payload)
            self.next_slot_poll = now + (1 if isinstance(slots, list) else 15)
        data.update(self.model)
        data["phase"] = runtime_phase(metrics, slots)
        data["metrics_available"] = bool(metrics)
        return data


def recorded_model(log):
    fields = {
        "model": r"(?m)^llama_model_loader: .*?general\.name str = (.+)$",
        "quantization": r"(?m)^print_info: file type = (.+)$",
        "backend": r"(?m)^llama_prepare_model_devices: using device (\S+)",
        "context": r"(?m)^llama_context: n_ctx_seq\s*=\s*(\d+)",
    }
    result = {}
    for key, regex in fields.items():
        values = set(re.findall(regex, log))
        if len(values) == 1:
            value = values.pop()
            result[key] = int(value) if key == "context" else value
        elif key == "backend" and values:
            result[key] = ", ".join(sorted(values))
    return result
