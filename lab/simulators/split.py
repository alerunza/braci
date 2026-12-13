"""Check provenance of separate calibration and validation routing captures."""

from hashlib import file_digest
import json
from pathlib import Path
import re


SHA256 = re.compile(r"[0-9a-f]{64}")


def _entry(entry, trace):
    if not isinstance(entry, dict):
        raise ValueError("split entries must be objects")
    run_id, prompts, digest = (entry.get(key) for key in ("run_id", "prompts", "trace_sha256"))
    if not isinstance(run_id, str) or not run_id.strip():
        raise ValueError("split entries need a run ID")
    if (not isinstance(prompts, list) or not prompts or
            any(not isinstance(item, str) or not SHA256.fullmatch(item) for item in prompts)):
        raise ValueError("split entries need nonempty prompt SHA-256 lists")
    with Path(trace).open("rb") as file:
        if digest != file_digest(file, "sha256").hexdigest():
            raise ValueError("trace SHA-256 does not match the split manifest")
    return run_id, set(prompts), digest


def verify_split(path, calibration_trace, validation_trace):
    with Path(path).open(encoding="utf-8") as file:
        manifest = json.load(file)
    if not isinstance(manifest, dict) or type(manifest.get("version")) is not int or manifest["version"] != 1:
        raise ValueError("expected a version 1 split manifest")
    fit_run, fit_prompts, fit_digest = _entry(manifest.get("calibration"), calibration_trace)
    test_run, test_prompts, test_digest = _entry(manifest.get("validation"), validation_trace)
    if fit_run == test_run or fit_digest == test_digest or fit_prompts & test_prompts:
        raise ValueError("calibration and validation overlap in run, trace content, or prompts")
