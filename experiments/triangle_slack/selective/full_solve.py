"""Audit the complete tai60b-live and tai60b-retry archives. --lines emits CSV."""
import argparse
from collections import Counter, defaultdict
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
from coord.common import read_instance, objective

N, OPT, *PERM = map(int, (ROOT / "QAPSOLN/tai60b.sln").read_text().split())
DATA = read_instance(ROOT / "qaplib/tai60b.dat")


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def load(arm, report):
    folder = ROOT / "infra/phase1/runs" / ("tai60b-" + arm)
    state = json.loads((folder / "status.json").read_text())
    inc = json.loads((folder / "incumbent.json").read_text())
    perm = inc["perm"]
    check(state["status"] == "finished" and not any(state["queue"].values()), arm)
    check(sorted(perm) == list(range(N)) and [x+1 for x in perm] == PERM, arm)
    check(state["incumbent"] == inc["obj"] == OPT == objective(DATA, perm), arm)
    nodes, children = {}, Counter()
    with gzip.open(folder / "nodes.txt.gz", "rt") as f:
        for r in map(str.split, f):
            path = () if r[2] == "-" else tuple(r[2].split(","))
            check(len(r) == 12 and r[0] == "node" and r[7] in ("B", "C", "D"), r)
            check(len(path) == int(r[1]) and path not in nodes, r)
            if path:
                ij = [list(map(int, x.split(":"))) for x in path]
                check(all(len(x) == 2 for x in ij), path)
                for side in zip(*ij):
                    check(len(set(side)) == len(path) and min(side) >= 0 and max(side) < N, path)
                children[path[:-1]] += 1
            nodes[path] = r
    check(() in nodes and len(nodes) == state["nodes"] and children.keys() <= nodes.keys(), arm)
    for p, r in nodes.items():
        check(children[p] == (int(r[10]) if r[7] == "B" else 0), p)
        if p:
            i, j = p[-1].split(":")
            check(nodes[p[:-1]][9] in ("r" + i, "c" + j), p)
    if report:
        results = (folder / "results.txt").read_text()
        wall = float(re.search(r"wall ([0-9.]+) s", results)[1])
        steps = list(folder.glob("hosts/*/out/steps.txt"))
        logs = [f.read_text() for f in steps]
        coord, = [s for s in logs if " init: run " in s]
        def stamp(marker):
            line, = [l for l in coord.splitlines() if marker in l]
            return datetime.fromisoformat(line.split()[0].replace("Z", "+00:00"))
        elapsed = stamp(" finished: ") - stamp(" init: run ")
        spots = sum(s.count("Spot interruption notice") for s in logs)
        releases = sum(f.read_text().count(" -> released") for f in folder.glob("hosts/*/out/worker.log"))
        print(f"{arm:5}  objective {OPT}  nodes {len(nodes):4}  CPU h {state['cpu_s']/3600:.4f}  "
              f"coordinator s {wall:.2f}  init through finish {elapsed}  "
              f"Spot notices {spots}  released units {releases}")
    return nodes, state["cpu_s"]


def hours(tree, paths):
    return fsum(float(tree[p][11]) for p in paths) / 3600


def main(lines):
    a, before = load("live", not lines)
    b, after = load("retry", not lines)
    check(b.keys() <= a.keys(), "retry introduced a new path")
    parents = {p for p in b if b[p][7] == "B"}
    changed = {p for p in parents if a[p][10] != b[p][10]}
    same_cut = {p for p in b if a[p][6] == b[p][6]}
    for p, r in b.items():
        check(a[p][:4] == r[:4] and a[p][7:10] == r[7:10], p)
        if p in same_cut:
            check(a[p][4:6] == r[4:6], p)
        if p in changed:
            check(int(r[10]) < int(a[p][10]) <= min(10, (N-len(p))//4), p)
    # The first absent edge identifies the one retained parent to charge.
    missing = a.keys() - b.keys()
    absent = defaultdict(list)
    for p in missing:
        q = p[:-1]
        while q not in b:
            q = q[:-1]
        absent[q].append(p)
    check(set(absent) == changed, "different shortening points")
    direct = {p for p in missing if p[:-1] in b}
    kept = defaultdict(list)
    for p in b:
        if p:
            kept[p[:-1]].append(p)
    if lines:
        out = csv.writer(sys.stdout, lineterminator="\n")
        out.writerow("parent,free,line,live_children,retry_children,matched_cutoff,absent_nodes,"
                     "absent_live_cpu_s,remaining_leaves,remaining_leaf_retry_cpu_s".split(","))
        for p in sorted(parents, key=lambda x: (len(x),x)):
            leaves = [q for q in kept[p] if q not in parents]
            out.writerow([a[p][2], N-len(p), a[p][9], a[p][10], b[p][10], int(p in same_cut),
                          len(absent[p]), f"{hours(a, absent[p])*3600:.6f}", len(leaves),
                          f"{hours(b, leaves)*3600:.6f}"])
        return

    print(f"Saved {(before-after)/3600:.4f} CPU h ({1-after/before:.2%})")
    print(f"Shared {len(b)}, same cutoff {len(same_cut)}, same outcomes and lines {len(b)}")
    print(f"Absent {len(missing)}, immediate {len(direct)}, deeper {len(missing-direct)}")
    for label, paths in [("Immediate", direct), ("Deeper", missing-direct), ("All absent", missing)]:
        counts = Counter(a[p][7] for p in paths)
        print(f"{label:10} D {counts['D']:3}  C {counts['C']:2}  B {counts['B']}  "
              f"baseline CPU h {hours(a, paths):.4f}")
    diff = hours(b,b) - hours(a,b)
    print(f"Common-node CPU change {diff:+.4f} h, change outside node timers "
          f"{(after-before)-3600*(hours(b,b)-hours(a,a)):+.3f} s")
    for kind in ("D", "C", "B"):
        subset = {p for p in b if a[p][7] == kind}
        print(f"Shared {kind}  {len(subset):3} nodes  CPU h {hours(a,subset):.4f} -> {hours(b,subset):.4f}")
    for tree in (a,b):
        def chain(p):
            return fsum(float(tree[p[:i]][11]) for i in range(1,len(p)+1))
        longest = max(tree, key=chain)
        print(f"Longest post-root CPU chain {chain(longest):.2f} s  {tree[longest][2]}")

    print("\nRetained parents grouped by free assignments or recorded live child count")
    print("group       lines shorter direct deeper absent_h kept_D kept_C kept_B kept_leaf_h")
    def row(label, group):
        lost = [q for p in group for q in absent[p]]
        cnt = sum(q in direct for q in lost)
        kids = [q for p in group for q in kept[p]]
        counts = Counter(b[q][7] for q in kids)
        cost = hours(b, (q for q in kids if q not in parents))
        print(f"{label:11} {len(group):5} {len(group & changed):7} {cnt:6} {len(lost)-cnt:6} "
              f"{hours(a,lost):8.4f} {counts['D']:6} {counts['C']:6} {counts['B']:6} {cost:11.4f}")
    row("all", parents)
    row("same cutoff", parents & same_cut)
    row("new cutoff", parents - same_cut)
    for lo, hi in [(58,60),(57,57),(51,56),(41,50),(40,40)]:
        row(f"m {lo}-{hi}", {p for p in parents if lo <= N-len(p) <= hi})
    for lo, hi in [(1,1),(2,5),(6,10),(11,20),(21,60)]:
        row(f"width {lo}-{hi}", {p for p in parents if lo <= int(a[p][10]) <= hi})
    row("11..m/4", {p for p in parents if 11 <= int(a[p][10]) <= (N-len(p))//4})
    row("A29 + B29", {p for p in parents if len(p) == 3 and p[-1] == "1:29"})
    row("both 6:35", {p for p in parents if len(p) == 4 and p[-2:] == ("1:33", "6:35")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lines", action="store_true", help="CSV with one row per retained branch")
    main(parser.parse_args().lines)
