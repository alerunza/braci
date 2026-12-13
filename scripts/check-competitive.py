#!/usr/bin/env python3
"""Check archived Phase 3 runs against the workload, client output and safety rules."""
import collections
import gzip
import json
from pathlib import Path
import runpy
import sys

suite = runpy.run_path(str(Path(__file__).with_name("competitive.py")))
base = suite["base"]


def read(path):
    if path.exists():
        return path.read_text()
    with gzip.open(str(path)+".gz","rt") as f:
        return f.read()


def check(folder):
    run = json.loads((folder/"run.json").read_text())
    assert run["engine"] == base["PIN"] and run["hashes"] == base["HASHES"]
    cli, argv = run["cli"], run["argv"]
    assert run["run_id"] == folder.name
    assert argv[2] == cli["cpus"]
    assert (int(argv[5]), argv[6]) == suite["layouts"][cli["layout"]]
    if "exit" not in run:
        assert run["stop"] and not run["requests"]
        print(folder.name, "preflight", run["stop"])
        return
    rows = [json.loads(line) for line in read(folder/"samples.jsonl").splitlines()]
    assert rows and all(a["ns"] < b["ns"] for a,b in zip(rows,rows[1:]))
    if run["exit"] or run["stop"]:
        print(folder.name, "excluded", run["exit"], run["stop"])
        return
    first = run["initial"]
    assert first["available_kib"] >= 24*2**20 and first["swap_kib"] <= 28
    assert min(run["budget"],run["total"]-first["mem_info_vram_used"]) >= run["min_device_gib"]*2**30
    for i, row in enumerate(rows):
        assert base["guard"](row,first,run["budget"],run["total"]) is None
        assert row["pswpout"] == run["pswpout"]
        if i >= 20:
            assert row["full_us"]-rows[i-20]["full_us"] <= 200000
    log = read(folder/"runtime.txt")
    lines = (folder/"client.txt").read_text().splitlines()
    assert len(run["requests"]) == len(cli["jobs"]) == len(lines)-1
    assert log.count("opened with direct I/O") == 2 and "lazy read enabled" in log
    assert log.count("n_ctx                 = 8192") == len(cli["jobs"])
    count = collections.Counter()
    for i, (job, rec) in enumerate(zip(cli["jobs"],run["requests"])):
        name, task = job.split("/")
        prompt, wanted = suite["tasks"][task]
        assert (name,task) == (rec["profile"],rec["task"])
        assert argv[7+2*i:9+2*i] == [suite["profiles"][name],base["prompt"](prompt)]
        fields = lines[i+1].split()
        assert int(fields[1]) == i and int(fields[4]) == rec["prompt"]
        assert int(fields[5]) == rec["generated"] and int(fields[6]) == rec["eos"]
        assert bytes.fromhex(fields[12]).decode() == rec["answer"]
        assert abs(float(fields[9])-rec["ttft_ms"]) < 1e-6
        assert abs(rec["pp"]-1000*rec["prompt"]/float(fields[8])) < 1e-6
        if rec["tg"] is not None:
            assert abs(rec["tg"]-1000*(rec["generated"]-1)/float(fields[10])) < 1e-6
        assert rec["correct"] == (rec["answer"].strip() == wanted and rec["eos"])
        count["exact" if rec["correct"] else "failed"] += 1
        if task == "tool" and json.loads(rec["answer"]) == json.loads(wanted):
            count["matching_json"] += 1
    print(folder.name, dict(count))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O so assertions are active")
    for arg in sys.argv[1:]:
        check(Path(arg))
