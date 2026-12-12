"""Validate the timing sidecar for version 1 of the braci MoE trace."""

import argparse
import json


COUNTERS = ("requests", "hits", "misses", "cpu_misses", "upload_bytes")
TIMING_KINDS = {"copy", "compute", "host_wait", "gpu_dependency_gap"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unsigned(value):
    return type(value) is int and value >= 0


def label(value):
    return isinstance(value, str) and bool(value.strip())


def validate(lines):
    header = None
    ids = set()
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
            require(isinstance(row, dict), "expected an object")
            if header is None:
                require(type(row.get("version")) is int and row["version"] == 1
                        and row.get("kind") == "run", "expected a version 1 run header")
                require(label(row.get("run_id")), "missing run_id")
                require(row.get("source") in ("synthetic", "measured"), "invalid source")
                header = row
                continue
            kind = row.get("kind")
            require(kind == "lookup" or kind in TIMING_KINDS, "unknown event kind")
            event_id = row.get("id")
            require(unsigned(event_id) and event_id not in ids, "invalid or duplicate id")
            ids.add(event_id)
            if kind == "lookup":
                require(unsigned(row.get("layer")), "invalid layer")
                require(row.get("path") in ("host", "in_graph", "large_batch"), "invalid lookup path")
                require(all(unsigned(row.get(key)) for key in COUNTERS), "invalid lookup counters")
                require(row["hits"] + row["misses"] == row["requests"]
                        and row["cpu_misses"] <= row["misses"], "inconsistent lookup counters")
                continue
            clock, begin, end = (row.get(key) for key in ("clock", "begin_ns", "end_ns"))
            require(label(clock) and unsigned(begin) and unsigned(end) and begin <= end,
                    "invalid timing interval")
            if kind == "host_wait":
                require(clock == "host", "host wait requires host clock")
            else:
                require(clock.startswith("gpu:") and label(row.get("queue")),
                        "device interval requires GPU clock and queue")
            if kind == "gpu_dependency_gap":
                require(label(row.get("dependency")), "dependency gap requires a correlation key")
            if kind == "copy":
                require(unsigned(row.get("bytes")) and row["bytes"] > 0
                        and row.get("direction") in ("h2d", "d2d", "d2h")
                        and label(row.get("transfer")), "invalid copy metadata")
        except (ValueError, TypeError) as error:
            raise ValueError(f"line {number}: {error}") from error
    require(header is not None, "missing run header")
    return len(ids)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    args = parser.parse_args()
    try:
        with open(args.trace, encoding="utf-8") as trace:
            print(f"{validate(trace)} valid events")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
