"""Validate the timing sidecar for version 1 of the braci MoE trace."""

import argparse
import json


COUNTERS = ("requests", "hits", "misses", "cpu_misses", "upload_bytes")
TIMING_KINDS = {"copy", "compute", "host_wait", "gpu_dependency_gap"}
EVENT_KINDS = TIMING_KINDS | {"lookup", "copy_bytes", "coverage"}
DIRECTIONS = ("h2d", "d2d", "d2h")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unsigned(value):
    return type(value) is int and value >= 0


def label(value):
    return isinstance(value, str) and bool(value.strip())


def read_events(lines):
    header = None
    ids = set()
    events = []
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
            require(isinstance(kind, str) and kind in EVENT_KINDS, "unknown event kind")
            event_id = row.get("id")
            require(unsigned(event_id) and event_id not in ids, "invalid or duplicate id")
            ids.add(event_id)
            events.append(row)
            if kind == "lookup":
                require(unsigned(row.get("layer")), "invalid layer")
                require(row.get("path") in ("host", "in_graph", "large_batch"), "invalid lookup path")
                require(all(unsigned(row.get(key)) for key in COUNTERS), "invalid lookup counters")
                require(row["hits"] + row["misses"] == row["requests"]
                        and row["cpu_misses"] <= row["misses"], "inconsistent lookup counters")
                if "lookup" in row:
                    require(unsigned(row["lookup"]) and type(row.get("routing")) is bool,
                            "invalid routing reference")
                    key = row.get("route_hash")
                    require(isinstance(key, str) and len(key) == 16
                            and all(c in "0123456789abcdef" for c in key), "invalid routing fingerprint")
                continue
            if kind == "copy_bytes":
                require(unsigned(row.get("bytes")) and row["bytes"] > 0
                        and row.get("direction") in DIRECTIONS and label(row.get("reason")),
                        "invalid untimed copy metadata")
                continue
            if kind == "coverage":
                require(label(row.get("clock")) and row["clock"].startswith("gpu:")
                        and unsigned(row.get("dropped_compute")) and row["dropped_compute"] > 0,
                        "invalid compute coverage")
                continue
            clock, begin, end = (row.get(key) for key in ("clock", "begin_ns", "end_ns"))
            require(label(clock) and unsigned(begin) and unsigned(end) and begin <= end,
                    "invalid timing interval")
            if "duration_ns" in row:
                require(unsigned(row["duration_ns"]) and row["duration_ns"] == end - begin,
                        "invalid duration")
            if kind == "host_wait":
                require(clock == "host", "host wait requires host clock")
                if "lookup" in row:
                    require(unsigned(row["lookup"]), "invalid wait lookup reference")
                if "scope" in row:
                    require(label(row["scope"]), "invalid wait scope")
            else:
                require(clock.startswith("gpu:") and label(row.get("queue")),
                        "device interval requires GPU clock and queue")
            if kind == "gpu_dependency_gap":
                require(label(row.get("dependency")), "dependency gap requires a correlation key")
            if kind == "copy":
                require(unsigned(row.get("bytes")) and row["bytes"] > 0
                        and row.get("direction") in DIRECTIONS
                        and label(row.get("transfer")), "invalid copy metadata")
        except (ValueError, TypeError) as error:
            raise ValueError(f"line {number}: {error}") from error
    require(header is not None, "missing run header")
    return header, events


def validate(lines):
    return len(read_events(lines)[1])


def union(intervals):
    merged = []
    for begin, end in sorted(intervals):
        if merged and begin <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((begin, end))
    return merged


def intersection_ns(left, right):
    i = j = total = 0
    while i < len(left) and j < len(right):
        a, b = left[i]
        c, d = right[j]
        total += max(0, min(b, d) - max(a, c))
        if b <= d:
            i += 1
        else:
            j += 1
    return total


def summarize(header, events):
    intervals = {"copy": {}, "compute": {}}
    totals = dict.fromkeys(DIRECTIONS, 0)
    timed = dict.fromkeys(DIRECTIONS, 0)
    waits = {}
    dropped = 0
    for row in events:
        kind = row["kind"]
        if kind in intervals:
            intervals[kind].setdefault(row["clock"], []).append((row["begin_ns"], row["end_ns"]))
        if kind in ("copy", "copy_bytes"):
            totals[row["direction"]] += row["bytes"]
            if kind == "copy":
                timed[row["direction"]] += row["bytes"]
        if kind == "host_wait":
            scope = row.get("scope", "unspecified")
            waits[scope] = waits.get(scope, 0) + row["end_ns"] - row["begin_ns"]
        if kind == "coverage":
            dropped += row["dropped_compute"]
    common = intervals["copy"].keys() & intervals["compute"].keys()
    overlap = None
    if common:
        overlap = {"marker_overlap_ns": 0, "comparable_copy_ns": 0, "domains": len(common)}
        for clock in sorted(common):
            copies = union(intervals["copy"][clock])
            overlap["comparable_copy_ns"] += sum(b - a for a, b in copies)
            overlap["marker_overlap_ns"] += intersection_ns(copies, union(intervals["compute"][clock]))
    return {"source": header["source"], "copy_bytes": totals, "timed_copy_bytes": timed,
            "host_wait_ns_by_scope": waits, "dropped_compute_markers": dropped, "overlap": overlap}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace")
    parser.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    try:
        with open(args.trace, encoding="utf-8") as trace:
            header, events = read_events(trace)
        if args.summary:
            print(json.dumps(summarize(header, events), indent=2))
        else:
            print(f"{len(events)} valid events")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
