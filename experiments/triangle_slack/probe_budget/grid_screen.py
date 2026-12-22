"""Compare sko42-rc-probe arms by ordered path.

Default: auto vs both. Pass the original collected live folder as a
positional argument for both vs live. Diagnostics for a short tree go
to stdout and the process exits 1. A diagnostic never repairs a trace.
"""

import argparse
from collections import Counter
import csv
from datetime import datetime
import gzip
import json
from math import fsum
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from coord.common import objective, read_instance
from experiments.sko42_ab import arms_by_depth as by_depth
from experiments.admm_loop.early_rc.late import live_report


RUNS = ROOT / "infra/phase1/runs"
N, OPT, *GUIDE = map(int, (ROOT / "QAPSOLN/sko42.sln").read_text().split())
DATA = read_instance(ROOT / "qaplib/sko42t.dat")


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def hours(tree, paths):
    return fsum(float(tree[p][11]) for p in paths) / 3600


def load(arm, folder=None, *, prefix="sko42-rc-probe-"):
    run = prefix + arm
    folder = folder or (RUNS / run)
    state = json.loads((folder / "status.json").read_text())
    inc = json.loads((folder / "incumbent.json").read_text())
    check(state["run"] == run and state["status"] == "finished"
          and not any(state["queue"].values()), arm)
    perm = inc["perm"]
    check(sorted(perm) == list(range(N)) and objective(DATA, perm) == OPT
          and inc["obj"] == state["incumbent"] == OPT, arm)
    # The recipe uses the transposed grid, so the permutation is inverted.
    check([perm.index(i) + 1 for i in range(N)] == GUIDE, arm)
    tree, kids = {}, Counter()
    with gzip.open(folder / "nodes.txt.gz", "rt") as stream:
        for r in map(str.split, stream):
            check(len(r) == 12 and r[0] == "node" and r[7] in ("P", "B", "C", "D", "E"), r)
            p = () if r[2] == "-" else tuple(r[2].split(","))
            check(len(p) == int(r[1]) and p not in tree, r)
            if p:
                pairs = [list(map(int, x.split(":"))) for x in p]
                check(all(len(pair) == 2 for pair in pairs), r)
                for side in zip(*pairs):
                    check(len(set(side)) == len(p) and min(side) >= 0 and max(side) < N, r)
                kids[p[:-1]] += 1
            tree[p] = r
    counts = Counter(row[7] for row in tree.values())
    # P records are pops discarded before the solver increments its node count.
    check(() in tree and kids.keys() <= tree.keys() and len(tree) - counts["P"] == state["nodes"], arm)
    check(counts["D"] == state["dnn_fathomed"] and counts["E"] == int(arm not in ("live", "adaptive")), arm)
    short = {}
    for p, r in tree.items():
        expected = int(r[10]) if r[7] == "B" else 0
        check(kids[p] <= expected, r)
        if kids[p] < expected:
            short[p] = (expected, kids[p])
        if p:
            i, j = p[-1].split(":")
            check(tree[p[:-1]][9] in ("r" + i, "c" + j), r)
        if r[7] == "E":
            check(all(perm[int(i)] == int(j) for i, j in (x.split(":") for x in p)), r)
    check(not short or arm == "live", short)
    logs = [f.read_text() for f in folder.glob("hosts/*/out/steps.txt")]
    details = ""
    if arm != "live":
        coordinator, = [log for log in logs if " init: run " in log]

        def when(marker):
            line, = [s for s in coordinator.splitlines() if marker in s]
            return datetime.fromisoformat(line.split()[0].replace("Z", "+00:00"))

        elapsed = when(" finished: ") - when(" init: run ")
        notices = sum(log.count("Spot interruption notice") for log in logs)
        details = f"   init to finish {elapsed}   Spot notices {notices}"
    wall = float(re.search(r"wall ([0-9.]+) s", (folder / "results.txt").read_text())[1])
    cpu = state["cpu_s"] / 3600
    before = sum(r[6] == "15812.0500" for r in tree.values() if r[7] != "P")
    early = state["updated"] - inc["found_at"]
    print(f"{arm} objective {OPT}   CPU {cpu:.4f} h   coordinator wall {wall:.2f} s{details}")
    print(f"  Solver nodes {state['nodes']}   records {len(tree)}   "
          + "   ".join(f"{k} {counts[k]}" for k in "BCDEP"))
    print(f"  At original cutoff {before} non-P records   incumbent {early:.0f} s before last status")
    return tree, cpu, by_depth.read(folder), short


def main(live):
    if live:
        print("PROVISIONAL diagnostics for the original live export. Check structural errors below.")
    first, second = ("both", "live") if live else ("auto", "both")
    a, cpu_a, ref, _ = load(first)
    b, cpu_b, test, short = load(second, live)
    print(f"Solver CPU change {cpu_b - cpu_a:+.4f} h ({cpu_b / cpu_a - 1:+.2%})")
    factor = by_depth.factor(test, ref)
    print(f"Depths 3-6 first DNN time/iteration factor {factor:.4f}   "
          f"{second} CPU / factor {cpu_b / factor:.4f} h ({cpu_b / factor / cpu_a - 1:+.2%})")

    shared = a.keys() & b.keys()
    old, new = a.keys() - shared, b.keys() - shared
    print("\nOrdered paths                          records    CPU h")
    for label, tree, paths in ((first + " only", a, old), (second + " only", b, new),
                               ("shared in " + first, a, shared), ("shared in " + second, b, shared)):
        print(f"{label:37} {len(paths):7} {hours(tree, paths):9.4f}   "
              + "   ".join(f"{k} {v}" for k, v in sorted(Counter(tree[p][7] for p in paths).items())))
    unique = hours(b, new) - hours(a, old)
    common = hours(b, shared) - hours(a, shared)
    print(f"CPU change on unique paths {unique:+.4f} h   shared paths {common:+.4f} h   "
          f"outside node timers {3600 * (cpu_b - cpu_a - unique - common):+.2f} s")
    for k in ("D", "C"):
        identical = {p for p in shared if a[p][7] == k and a[p][:-1] == b[p][:-1]}
        x, y = hours(a, identical), hours(b, identical)
        print(f"Identical printed {k} except CPU {len(identical)}   {x:.4f} -> {y:.4f} h ({y / x - 1:+.2%})")

    if live:
        diagnostics(live, a, b, shared, short)
        return 1 if short else 0

    for tree, paths in ((a, old), (b, new)):
        check(all(p[:-1] in shared and tree[p][7] in ("D", "P") for p in paths), "unique paths")
    branches = {p for p in shared if a[p][7] == b[p][7] == "B"}
    changed = {p for p in shared if (a[p][7] == "B") != (b[p][7] == "B")}
    check(all(a[p][8:10] == b[p][8:10] for p in branches), "changed rule or line")
    check(all(a[p][6] != b[p][6] and {a[p][7], b[p][7]} == {"B", "C"} for p in changed),
          "unexpected branching change")
    check(all(a[p][7] == b[p][7] for p in shared if "E" in (a[p][7], b[p][7])), "enumeration")
    enum, = [len(p) for p in shared if a[p][7] == "E"]
    print(f"\nSame enumeration at depth {enum} on the verified permutation")
    print(f"Same rule and line on {len(branches)} B/B paths   "
          f"{len(changed)} B/C or C/B paths all differ in cutoff")
    print("Parent group              parents   old-only   new-only   leaf CPU h (old - new)   parent CPU h (old, new)")

    def report(label, parents):
        lost = {p for p in old if p[:-1] in parents}
        added = {p for p in new if p[:-1] in parents}
        x, y = hours(a, lost), hours(b, added)
        print(f"{label:25} {len(parents):7} {len(lost):10} {len(added):10}   "
              f"{x:.4f} - {y:.4f} = {x-y:.4f}   {hours(a, parents):8.4f} {hours(b, parents):8.4f}")

    matched = {p for p in branches if a[p][6] == b[p][6]}
    printed = {p for p in matched if a[p][3:6] == b[p][3:6]}
    report("B/B same cutoff", matched)
    report("B/B different cutoff", branches - matched)
    report("B/C or C/B", changed)
    print("Subset of B/B same cutoff with all printed parent bounds equal")
    report("All depths", printed)
    changed_parents = {p[:-1] for p in old | new}
    for d in sorted({len(p) for p in printed & changed_parents}):
        report(f"Parent depth {d}", {p for p in printed if len(p) == d})
    return 0


def progress(folder):
    # Accept either the raw export or the derived progress file from finish.py.
    if (folder / "dnn.txt.gz").exists():
        rows = []
        with gzip.open(folder / "dnn.txt.gz", "rt") as f:
            live_report.analyze(f, rows)
        return [dict(zip(live_report.PROGRESS, row)) for row in rows]
    with (folder / "live_progress.csv").open() as f:
        return list(csv.DictReader(f))


def diagnostics(folder, a, b, shared, short):
    for p, (expected, actual) in sorted(short.items()):
        print(f"\nTREE ERROR {','.join(p)} on {b[p][9]} claimed {expected} children, found {actual}")
        if p in shared and a[p][:-1] == b[p][:-1]:
            prior = {q for q in a if q and q[:-1] == p}
            current = {q for q in b if q and q[:-1] == p}
            print(f"Identical printed parent except CPU. Control-only children {len(prior - current)}, "
                  f"live-only {len(current - prior)}")
            for q in sorted(prior - current):
                print(f"Candidate from control {q[-1]}   control outcome {a[q][7]}   cutoff {a[q][6]}")
            print("A control record cannot certify that this live child was processed.")
    branches = {p for p in shared if a[p][7] == b[p][7] == "B"}
    check(all(a[p][8:10] == b[p][8:10] for p in branches), "changed rule or line")
    matched = {p for p in branches if a[p][3:10] == b[p][3:10]}
    changed = {q[:-1] for q in a.keys() ^ b.keys() if q[:-1] in matched}
    print(f"{len(branches)} B/B pairs on the same line, {len(matched)} with equal printed bounds "
          f"and cutoff, {len(changed)} of those with different child sets")

    # coord/export.py writes DNN rows for the DNN subset in node order.
    paths = [None] + [p for p in b if b[p][4] != "-"]
    hits, probed, exact = {}, Counter(), []
    rows = progress(folder)
    for r in rows:
        idx = int(r["node"])
        check(1 <= idx < len(paths), idx)
        p = paths[idx]
        check(p in shared and len(p) == int(r["depth"])
              and abs(float(b[p][4]) - float(r["frozen"])) < .000051, p)
        cutoff = float(b[p][6]) + 2 * (r["outcome"] == "exact")
        check(abs(cutoff - float(r["cutoff"])) < .000051, p)
        check(p not in hits and r["outcome"] in ("exact", "cutoff", "miss"), p)
        probed[p] += float(r["cpu_s"])
        if r["outcome"] != "miss":
            check(b[p][7] == "C", p)
            hits[p] = int(r["step"])
        if r["outcome"] == "exact":
            exact.append((p, int(r["visits"])))

    (winner, visits), = exact
    enum, = [p for p in a if a[p][7] == "E"]
    check(winner == enum[:len(winner)] and float(b[winner][5]) == OPT, winner)
    tail = {p for p in a if len(p) > len(winner) and p[:len(winner)] == winner}
    check(not tail & b.keys() and len(tail) == len(enum) - len(winner), winner)
    print(f"\nExact live proof depth {len(winner)} at step {hits[winner]} after {visits} visits")
    print(f"Control enumeration depth {len(enum)}   {len(tail)} omitted descendants "
          f"on this path costing {hours(a, tail):.4f} h")
    print(f"\n{len(rows)} attempts at {len(probed)} nodes, all shared. Probe CPU includes prior misses.")
    print("Node group                 nodes    both h    live h    delta h   probe h")

    def report(label, paths):
        x, y = hours(a, paths), hours(b, paths)
        cpu = fsum(probed[p] for p in paths) / 3600
        print(f"{label:26} {len(paths):5} {x:9.4f} {y:9.4f} {y-x:+10.4f} {cpu:9.4f}")

    closed = set(hits)
    misses = probed.keys() - closed
    report("Proved by live", closed)
    report("All live checks missed", misses)
    report("Other shared paths", shared - probed.keys())
    print("Subsets by proof step and control outcome")
    for step in sorted(set(hits.values())):
        report(f"Proof at step {step}", {p for p in hits if hits[p] == step})
    for k in ("B", "C"):
        report(f"Proof, control {k}", {p for p in closed if a[p][7] == k})
    report("All missed, B/B", {p for p in misses if a[p][7] == b[p][7] == "B"})
    if short:
        print("PROVISIONAL. Live trace failed child accounting. Exiting with status 1.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("live", nargs="?", type=Path, help="directory containing original live records")
    sys.exit(main(parser.parse_args().live))
