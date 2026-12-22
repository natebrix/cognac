"""Historical CP opportunities after frozen misses in tai60b-frozen.

    python3 -I exposure.py > exposure.csv
    python3 -I exposure.py --dnn /path/to/export/dnn.txt.gz

The archive records misses and CP calls by depth, but no per-node CP
iterations. C_max and B_max bound the candidate counts at EACH step.
Blank step counts mean unknown. Historical CPU totals include work before
any successful probe. cp_s covers all CP calls at this depth. C_node_s and B_node_s
include the entire node, even work before CP. The root had no frozen test.

With the original DNN export, count CP runs still live *after* the normal
stopping checks at each step. The solver checks cut.giveup = 1000:0 before
probing, so a phase ending at 1000 does not count at that step. Retry paths
that discarded the cut pool are ineligible. A successful earlier probe
would remove subsequent opportunities. No probe successes are predicted.
"""
import argparse
import csv
import gzip
import sys
from collections import Counter
from pathlib import Path

RUN = Path(__file__).resolve().parents[4] / "infra/phase1/runs/tai60b-frozen"
STEPS = (100, 250, 500, 750, 1000)


def survival(trace, nodes, misses):
    seen, actual, live = set(), Counter(), Counter()
    with gzip.open(trace, "rt") as lines:
        for line in lines:
            head, first, cut, *_ = line.split("|")
            # DNN fixes are sorted by row. Node traces use branching order.
            key = frozenset(head.partition("fixes")[2].split())
            if key in seen or key not in nodes:
                raise ValueError(f"Duplicate or unknown DNN node {head}")
            seen.add(key)
            depth, outcome, _ = nodes[key]
            tokens = first.split()[1:]
            info = dict(zip(tokens[::2], tokens[1::2]))
            if info.get("frozen_hit") != "0":
                continue
            actual[depth] += 1
            tokens = cut.split()
            cp = dict(zip(tokens[::2], tokens[1::2]))
            if cp["cut"] == "0" or "retry" in info:
                continue
            if info["warm"] != "1" or info["pool"] != "1" or outcome not in ("B", "C"):
                raise ValueError(f"Unexpected post-miss CP node {head}")
            for step in STEPS:
                if int(cp["iters"]) > step:
                    live[depth, outcome, step] += 1
    if seen != nodes.keys() or actual != misses:
        raise ValueError("Incomplete or different DNN export")
    return live


def report(dnn):
    nodes, counts, seconds = {}, Counter(), Counter()
    with gzip.open(RUN / "nodes.txt.gz", "rt") as rows:
        for x in map(str.split, rows):
            key = frozenset() if x[2] == "-" else frozenset(x[2].split(","))
            depth, outcome, cpu = int(x[1]), x[7], float(x[11])
            if key in nodes or len(key) != depth:
                raise ValueError(f"Ambiguous node {x[2]}")
            nodes[key] = depth, outcome, cpu
            counts[depth, outcome] += 1
            seconds[depth, outcome] += cpu
    misses = {int(x[0]): int(x[3]) for x in map(str.split, (RUN / "frozen.txt").read_text().splitlines())
              if x and x[0].isdigit()}
    table = (RUN / "results.txt").read_text().split("Cut phase by level:")[1].strip().split("\n\n")[0]
    phases = {int(d): (int(n), float(s)) for d, n, _, s in map(str.split, table.splitlines()[1:]) if int(d)}
    if misses.keys() != phases.keys():
        raise ValueError("Missing depth")
    live = survival(dnn, nodes, misses) if dnn else None
    fields = [(outcome, step) for step in STEPS for outcome in ("C", "B")]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["depth", "frozen_misses", "cp_calls", "cp_s", "C_max", "B_max",
                     "C_node_s", "B_node_s"] + [f"{o}_after_{k}" for o, k in fields])
    rows = []
    for d, (calls, cp_s) in phases.items():
        if calls != misses[d] or calls != counts[d, "C"] + counts[d, "B"]:
            raise ValueError(f"Unexpected CP counts at depth {d}")
        rows.append([misses[d], calls, cp_s, counts[d, "C"], counts[d, "B"],
                     seconds[d, "C"], seconds[d, "B"]] +
                    ([live[d, o, k] for o, k in fields] if live is not None else []))
    for depth, row in zip([*phases, "total"], rows + [list(map(sum, zip(*rows)))]):
        writer.writerow([depth] + [f"{x:.2f}" if isinstance(x, float) else x for x in row]
                        + ([""] * len(fields) if live is None else []))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dnn", type=Path, help="original untracked DNN trace from the frozen run")
    report(parser.parse_args().dnn)
