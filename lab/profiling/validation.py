"""Offline checks for future numeric and paired profiler validation records."""

import argparse
import json
import math
from statistics import median


def _rows(file):
    for line in file:
        row = json.loads(line)
        if not isinstance(row, dict):
            raise ValueError("each JSONL record must be an object")
        yield row


def compare_logits(reference, trial, *, abs_tol=0.0, rel_tol=0.0):
    if not all(math.isfinite(x) and x >= 0 for x in (abs_tol, rel_tol)):
        raise ValueError("tolerances must be finite and nonnegative")
    count = 0
    maximum = 0.0
    keys = set()
    for a, b in zip(_rows(reference), _rows(trial), strict=True):
        key = (a.get("request"), a.get("position"))
        if (not isinstance(key[0], str) or not key[0] or type(key[1]) is not int
                or key[1] < 0 or key != (b.get("request"), b.get("position")) or key in keys):
            raise ValueError("invalid, duplicate, or mismatched request/position")
        keys.add(key)
        left, right = a.get("logits"), b.get("logits")
        if (not isinstance(left, list) or not isinstance(right, list) or not left
                or len(left) != len(right)):
            raise ValueError(f"{key}: mismatched logit shape")
        if any(type(x) not in (int, float) or not math.isfinite(x) for vector in (left, right) for x in vector):
            raise ValueError(f"{key}: nonfinite or invalid logit")
        if max(range(len(left)), key=left.__getitem__) != max(range(len(right)), key=right.__getitem__):
            raise ValueError(f"{key}: output argmax changed")
        for index, (x, y) in enumerate(zip(left, right, strict=True)):
            if not math.isclose(x, y, abs_tol=abs_tol, rel_tol=rel_tol):
                raise ValueError(f"{key}: logit {index} exceeds tolerance")
            maximum = max(maximum, abs(x - y))
        count += 1
    if not count:
        raise ValueError("no logit rows")
    return {"rows": count, "max_abs_error": maximum}


def paired_overhead(rows):
    pairs = set()
    changes = []
    for row in _rows(rows):
        pair = row.get("pair")
        off, on = row.get("off_ns"), row.get("on_ns")
        if (not isinstance(pair, str) or not pair or pair in pairs
                or any(type(value) is not int or value <= 0 for value in (off, on))):
            raise ValueError("expected unique pair IDs and positive integer durations")
        pairs.add(pair)
        changes.append(100 * (on - off) / off)
    if len(changes) < 3:
        raise ValueError("expected at least three matched pairs")
    return {"pairs": len(changes), "median_pct": median(changes),
            "min_pct": min(changes), "max_pct": max(changes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    logits = modes.add_parser("logits")
    logits.add_argument("reference")
    logits.add_argument("trial")
    logits.add_argument("--abs-tol", type=float, default=0.0)
    logits.add_argument("--rel-tol", type=float, default=0.0)
    overhead = modes.add_parser("overhead")
    overhead.add_argument("pairs")
    args = parser.parse_args()
    try:
        if args.mode == "logits":
            with open(args.reference, encoding="utf-8") as a, open(args.trial, encoding="utf-8") as b:
                result = compare_logits(a, b, abs_tol=args.abs_tol, rel_tol=args.rel_tol)
        else:
            with open(args.pairs, encoding="utf-8") as rows:
                result = paired_overhead(rows)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
