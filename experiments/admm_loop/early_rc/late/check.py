"""Verify paired live-probe node replays and emit a CSV. No solver needed."""
import argparse
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import ROOT, CASES, require
from coord.common import objective, read_instance

STEPS = (100, 250, 500, 750, 1000)


def fields(text):
    t = text.split()
    require(len(t) % 2 == 0 and len(set(t[::2])) == len(t) // 2, f"duplicate or incomplete fields in {text}")
    return dict(zip(t[::2], t[1::2]))


def parse(record):
    case = record["case"]
    live = record["live"]
    fix = CASES[case]
    optimum = 637250948 if case == "t40" else 608215054
    node = record["node"].split()
    rc = fields(record["rc"])
    key, first, cut, end, *hist = record["dnn"].split(" | ")
    require(key.split()[0] == "pid" and key.split()[1] == rc["pid"] and
            set(key.split()[5:]) == set(fix.split(",")), case)
    require(node[2] == rc["fixes"] == fix and int(node[1]) == len(fix.split(",")), case)
    first, cut, end = fields(first.split(" ", 1)[1]), fields(cut), fields(end)
    require(first["warm"] == first["pool"] == cut["cut"] == "1" and int(first["kept"]) > 0, case)
    if case != "t40":
        require(first["frozen_hit"] == "0" and first["frozen_visits"] == "100000", case)
    require(0 < float(node[-1]) <= record["cpu_s"] + 0.001, case)
    require(record["ub"] == optimum + 1, case)
    if record["permutation"] is not None:
        p = record["permutation"]
        inst = read_instance(ROOT / "qaplib" / ("tai40b.dat" if case == "t40" else "tai60b.dat"))
        require(sorted(p) == list(range(inst[0])) and
                record["objective"] == objective(inst, p) == optimum, case)
        for pair in fix.split(","):
            i, j = map(int, pair.split(":"))
            require(p[i] == j, case)
    else:
        require(record["objective"] == optimum + 1, case)
    left = len(record["output_sha256"])
    require((node[7] == "B" and left == int(node[10]) and end["fathomed"] == "0") or
            (node[7] == "C" and left == 0 and end["fathomed"] == "1"), case)
    iters, hit = int(cut["iters"]), int(rc.get("probe_hit", 0))
    steps = [i for i in STEPS if f"ready{i}" in rc]
    require(bool(steps) == live and hit in [0, *steps], case)
    require(all(i < iters or hit == i == iters for i in steps), case)
    if live:
        require(rc["probe10"] == rc["probe50"] == "0", case)
        require(steps == [i for i in STEPS if i < iters or i == hit], case)
        require(all(0 <= int(rc[f"probe{i}"]) <= 200000 for i in steps), case)
        if "probe_hit" in cut:
            require(all(cut[k] == rc[k] for k in ("probe_hit", "probe_cpu", "frozen")), case)
    total = sum(float(rc[f"cpu{i}"]) for i in steps)
    require(abs(total - float(rc.get("probe_cpu", 0))) <= 0.000005 and total <= float(cut["cpu"]), case)
    update = int(rc.get("probe_updated", "0"))
    require(not update or (hit and record["permutation"] is not None), case)
    if hit:
        require(hit == iters and node[7] == "C" and rc[f"ready{hit}"] == "1" and
                rc["parent_nodes"] == rc["child_nodes"] == rc["ready"] == "0", case)
        require(float(node[5]) == optimum + 1 - update > float(node[6]), case)
    row = dict(case=case, live=int(live), cpu_s=round(record["cpu_s"], 6),
               first_s=first["cpu"], cp_s=cut["cpu"], cp_iters=iters, outcome=node[7], open_nodes=left,
               attempts=len(steps), hit=hit, probe_updated=update, probe_s=round(total, 6),
               miss_s=round(sum(float(rc[f"cpu{i}"]) for i in steps if i != hit), 6),
               visits=sum(int(rc[f"probe{i}"]) for i in steps),
               objective=int(record["objective"]) if record["permutation"] else "")
    return row, first, node, hist


def main(path):
    records = {}
    for line in path.read_text().splitlines():
        data = json.loads(line)
        key = data["case"], data["live"]
        require(key[0] in CASES and isinstance(key[1], bool), f"invalid arm {key}")
        require(key not in records, f"duplicate {key}")
        records[key] = data
    if path.resolve() == HERE / "records.jsonl":
        require(len(records) == 2 * len(CASES), "incomplete archive")
        with (HERE.parent / "validation/roots.csv").open() as file:
            for r in csv.DictReader(file):
                if r["child"] == "1:55":
                    case = r["parent"] + "55"
                    require(records[case, False]["input_sha256"] == r["input_sha256"], case)
    writer = None
    for case in CASES:
        if (case, False) not in records and (case, True) not in records:
            continue
        require(all((case, arm) in records for arm in (False, True)), f"missing arm for {case}")
        base, live = records[case, False], records[case, True]
        b, bf, bn, bh = parse(base)
        a, af, an, ah = parse(live)
        require(base["input_sha256"] == live["input_sha256"], f"different input at {case}")
        require(all(bf[k] == af[k] for k in ("lb", "primal", "iters", "kept", "dropped")), case)
        require(bn[:5] == an[:5] and base["objective"] == live["objective"], case)
        require(base["output_sha256"] == live["output_sha256"], f"changed frontier at {case}")
        if not a["hit"]:
            require(bn[:-1] == an[:-1] and bh == ah and b["cp_iters"] == a["cp_iters"],
                    f"changed continuation after a miss at {case}")
            old, new = fields(base["rc"]), fields(live["rc"])
            require(all(new[k] == old[k] for k in
                        ("bound", "parent_nodes", "parent_leaves", "children",
                         "excluded", "child_nodes", "child_leaves", "updated")),
                    f"changed exit search after a miss at {case}")
        if not writer:
            writer = csv.DictWriter(sys.stdout, fieldnames=b.keys(), lineterminator="\n")
            writer.writeheader()
        writer.writerows((b, a))
    require(writer, "no matched inputs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path, nargs="?", default=HERE / "records.jsonl")
    main(parser.parse_args().records)
