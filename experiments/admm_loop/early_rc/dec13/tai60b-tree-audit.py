#!/usr/bin/env python3
"""Reproduce the tai60b tree comparison from Cognac commit d8aad228 or later.

From a checkout, run python3 -I /path/to/tai60b-tree-audit.py [checkout].
Uses the published QAPLIB permutation only to identify its path after the solve.
Checks the objective and tree structure. Does not reverify numerical certificates.
"""
import argparse
import gzip
import json
import math
import sys
from collections import Counter
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def tree(run):
    nodes = {}
    children = Counter()
    with gzip.open(run / "nodes.txt.gz", "rt") as rows:
        for line in rows:
            x = line.split()
            check(len(x) == 12 and x[0] == "node", "unexpected node format")
            path = () if x[2] == "-" else tuple(map(sys.intern, x[2].split(",")))
            check(len(path) == int(x[1]) and path not in nodes, f"bad path {path}")
            nodes[path] = x
            if path:
                children[path[:-1]] += 1
    status = json.loads((run / "status.json").read_text())
    check(status["status"] == "finished" and len(nodes) == status["nodes"], "incomplete trace")
    check(() in nodes and children.keys() <= nodes.keys(), "missing parent")
    for path, x in nodes.items():
        expected = int(x[10]) if x[7] == "B" else 0
        check(children[path] == expected, f"child count {path}")
    print(f"{run.name}: {len(nodes):,} nodes, max depth {max(map(len, nodes))}, "
          f"{status['cpu_s']/3600:,.2f} coordinator-reported CPU h")
    return nodes


def compare(old, new):
    check(new.keys() <= old.keys(), "RC tree is not a subset by ordered fixings")
    outcomes = Counter((old[p][7], new[p][7]) for p in new)
    check(set(outcomes) <= {("B","C"), ("D","D"), ("C","C"), ("B","B")}, "unexpected transition")
    print("Outcomes on common paths (old, RC)", dict(outcomes))
    lines = [p for p in new if new[p][7] == "B"]
    check(all(old[p][9] == new[p][9] for p in lines), "branching line changed")
    check(all(old[p][3] == new[p][3] for p in new), "reported QPB changed")
    for p in new:
        if old[p][7] == "B" and new[p][7] == "C":
            check(float(new[p][5]) == math.floor(float(new[p][6])) + 1, "unexpected target")
    a, b = (sum(int(t[p][10]) for p in lines) for t in (old, new))
    print(f"Same {len(lines)} lines: {a:,} -> {b:,} children ({1-b/a:.1%} omitted)")
    groups = {"C": [], "B": [], "shared": []}
    for p, x in old.items():
        ancestor = p
        while ancestor not in new:
            ancestor = ancestor[:-1]
        group = "shared" if ancestor == p else new[ancestor][7]
        groups[group].append(float(x[11]))
    hours = {k: math.fsum(values)/3600 for k, values in groups.items()}
    for k, label in (("C", "Descendants of closed parents"), ("B", "Omitted children and descendants"),
                     ("shared", "Shared nodes")):
        print(f"{label}: {len(groups[k]):,} nodes, {hours[k]:,.2f} old CPU h")
    rc = math.fsum(float(x[11]) for x in new.values()) / 3600
    share = (hours["C"] + hours["B"]) / (sum(hours.values()) - rc)
    print(f"Trace CPU h: {sum(hours.values()):,.2f} -> {rc:.2f}, removed subtrees explain {share:.1%} of difference")


def main(root):
    runs = root / "infra/phase1/runs"
    rc = runs / "tai60b-rc"
    inc = json.loads((rc / "incumbent.json").read_text())
    p = inc["perm"]
    n, *data = map(int, (root / "qaplib/tai60b.dat").read_text().split())
    size, opt, *sol = map(int, (root / "QAPSOLN/tai60b.sln").read_text().split())
    check(n == size and len(data) == 2*n*n and sorted(p) == list(range(n)), "invalid input")
    cost = sum(data[i*n+j]*data[n*n+p[i]*n+p[j]] for i in range(n) for j in range(n))
    check(cost == inc["obj"] == opt and [v+1 for v in p] == sol, "solution mismatch")
    print(f"Exact QAP objective {cost:,}, identical to published permutation")
    old, new = tree(runs / "tai60b-261205"), tree(rc)
    compare(old, new)
    fixed = {f"{i}:{v}" for i, v in enumerate(p)}
    for nodes in (old, new):
        path = max((q for q in nodes if fixed.issuperset(q)), key=len)
        print(f"Solution path ends at depth {len(path)} ({nodes[path][7]})")

    def seconds(q):
        return sum(float(new[q[:i]][11]) for i in range(1, len(q)+1))

    longest = max(new, key=seconds)
    common = 0
    for a, b in zip(path, longest):
        if a != b:
            break
        common += 1
    print(f"Post-root CPU seconds on RC paths: solution {seconds(path):,.2f}, "
          f"longest {seconds(longest):,.2f}, shared through depth {common} {seconds(path[:common]):,.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, nargs="?", default=Path.cwd())
    main(parser.parse_args().checkout)
