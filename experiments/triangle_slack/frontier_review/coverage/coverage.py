"""Check mask coincidences and process-local reuse on the two complete tai60b runs."""
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import re
import sys

LAB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(LAB/"selective"))
from full_solve import ROOT, check, hours, load


def unit_check(folder, tree):
    """Check the committed DFS trace and unit outcomes underlying the local-cache argument."""
    status = json.loads((folder/"status.json").read_text())
    check("GUIDE=none" in (folder/"spec.txt").read_text().splitlines(), "guided")
    logs = [p.read_text() for p in folder.glob("hosts/*/out/steps.txt")]
    roots = re.findall(r"frontier at depth 0 has (\d+) open nodes, (\d+) units, (\d+) slots",
                       "\n".join(logs))
    check(roots == [("52", "52", "260")], roots)
    workers = "\n".join(p.read_text() for p in folder.glob("hosts/*/out/worker.log"))
    outcomes = re.findall(r"unit (u[\d.]+) attempt \d+ -> (done|returned)$", workers, re.M)
    units = dict(outcomes)
    check(len(outcomes) == len(units) == status["units_merged"] == len(tree)-1, "unit coverage")
    check("result discarded" not in workers, "lost result")
    # Unit IDs record ancestry. Compare unlabeled tree shapes as a consistency
    # check, without assigning any ambiguous sibling ID to a particular node.
    jobs, nodes = defaultdict(list), defaultdict(list)
    for u in units:
        jobs[u.rpartition(".")[0]].append(u)
    for p in tree:
        if p:
            nodes[p[:-1]].append(p)

    def shape(graph, root):
        return tuple(sorted(shape(graph, q) for q in graph[root]))

    check(shape(jobs, "") == shape(nodes, ()), "unit and node shapes differ")
    check(all(bool(jobs[u]) == (units[u] == "returned") for u in units), "unit outcome")
    check(all(bool(nodes[p]) == (r[7] == "B") for p,r in tree.items()), "empty branch")
    leaves = sum(r[7] != "B" for r in tree.values())
    check(leaves == sum(x == "done" for x in units.values()), "terminal count")
    print(f"{len(tree)} nodes, {len(units)} merged units, {leaves} done = {leaves} leaves,"
          f" {len(units)-leaves} returned, matching unit and node tree shapes")


def masks(path):
    """Equality of fixed sets is equivalent to equality of their complements."""
    return tuple(frozenset(axis) for axis in zip(*(pair.split(":") for pair in path)))


def window(tree, order, groups, label):
    cells = [p for g in groups for p in g]
    pairs = [pq for g in groups for pq in combinations(g, 2)]
    cross = sum(p[0] != q[0] for p,q in pairs)
    fate = Counter(tree[p][7] for p in cells)
    # At least one node per group must supply the first certificate. Let it
    # be the cheapest and give every other node a free successful transfer.
    ceiling = sum(hours(tree,g)-min(float(tree[p][11]) for p in g)/3600 for g in groups)
    earlier = {q for p,q in pairs if tree[p][7] == "B"}
    early = {q for p,q in pairs if tree[p][7] == "B" and order[p] < order[q[:-1]]}
    print(f"{label:>5} {len(groups):6} {len(pairs):5} {cross:5} {len(cells):5}"
          f" {fate['B']:3} {fate['C']:3} {fate['D']:3} {hours(tree,cells):7.3f} {ceiling:8.3f}"
          f" {len(earlier):5} {hours(tree,earlier):7.3f} {len(early):6} {hours(tree,early):8.3f}")
    if label == "2-6":
        cp = {q for p,q in pairs if tree[p][5] != "-" and order[p] < order[q[:-1]]}
        print(f"  Earlier B targets by outcome {dict(sorted(Counter(tree[p][7] for p in earlier).items()))}")
        print(f"  Any cut phase before target parent  {len(cp)} targets, {hours(tree,cp):.3f} h")
        for p,q in pairs:
            if tree[p][7] == "B" and tree[q][7] != "B":
                print(f"  B to leaf  {tree[p][2]} -> {tree[q][2]}  {tree[q][7]}  {float(tree[q][11]):.2f} s")


def archives(tree, order):
    """Match the nine actual archived fixed pairs, allowing different fix order."""
    index = {frozenset(p):p for p in tree}
    check(len(index) == len(tree), "duplicate fixed set")
    swap = {"44:45":"44:58", "43:58":"43:45", "44:58":"44:45", "43:45":"43:58"}

    def describe(p):
        return "-" if p is None else f"{tree[p][7]}@{order[p]}"

    n = 0
    print("Historical cases  source target  target CPU s  (fate@merge-index, root = 0)")
    for folder in (LAB/"warm", LAB/"heldout"):
        with (folder/"cases.csv").open() as f:
            for r in csv.DictReader(f):
                if r["instance"] != "tai60b":
                    continue
                for child in r["children"].split(","):
                    name = r["tag"]+"."+child
                    if not (folder/"data"/(name.replace(":", "-")+".pool.rc.gz")).exists():
                        continue
                    n += 1
                    fixed = frozenset(r["parent"].split(",")+[child])
                    check(len(fixed.intersection(swap)) == 2, name)
                    other = frozenset(swap.get(pair,pair) for pair in fixed)
                    check(masks(fixed) == masks(other), name)
                    p,q = index.get(fixed),index.get(other)
                    seconds = "-" if q is None else f"{float(tree[q][11]):.3f}"
                    print(f"{name:18} {describe(p):>6} {describe(q):>6} {seconds:>13}")
    check(n == 9, "archived case count")


def main(arm):
    tree, cpu = load(arm, False)
    order = {p:i for i,p in enumerate(tree)}
    check(all(order[p[:-1]] < order[p] for p in tree if p), "merge order")
    print(f"tai60b-{arm}   {cpu/3600:.3f} total solver CPU h")
    unit_check(ROOT/"infra/phase1/runs"/("tai60b-"+arm), tree)
    groups = defaultdict(list)
    for p in tree:
        groups[masks(p)].append(p)
    repeated = [g for g in groups.values() if len(g) > 1]
    print("depth groups pairs cross nodes   B   C   D  node_h    max_h   B_1   B_1_h    B_2    B_2_h")
    for d in range(2,7):
        window(tree, order, [g for g in repeated if len(g[0]) == d], str(d))
    window(tree, order, [g for g in repeated if len(g[0]) <= 6], "2-6")
    window(tree, order, [g for g in repeated if len(g[0]) > 6], "7+")
    window(tree, order, repeated, "all")
    archives(tree, order)


if __name__ == "__main__":
    main("live")
    print()
    main("retry")
