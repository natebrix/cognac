"""Compare the complete 200k and 2M tai60b solves and rank extended probes."""
from collections import Counter, defaultdict
import csv
from itertools import groupby, product
from math import fsum
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "selective"), str(HERE.parents[1] / "sko42_ab")]
from full_solve import ROOT, OPT, load, check, hours
from budget import Carry, ratio
from arms_by_depth import factor, read

RUNS = ROOT / "infra/phase1/runs"
BASE, CAP = 200000, 2000000
STEPS = (100, 250, 500, 750)
DIAGNOSTICS = ("cutoff", "frozen", "best", "gl", "gl_loss", "ready")


def hit(rows):
    """CP iteration of first live proof, or zero for no live proof."""
    return next((s for s, r in rows.items() if r["outcome"] != "miss"), 0)


def audit(arm, cap):
    tree, cpu = load(arm, True)
    folder = RUNS / ("tai60b-" + arm)
    # One DNN line per node in these solves, in export order. Verify the join.
    paths = list(tree)
    check(all(n[4] != "-" for n in tree.values()), arm)
    checks = {}
    with (folder / "live_progress.csv").open() as f:
        raw = list(csv.DictReader(f))
    for line, batch in groupby(raw, lambda r: int(r["node"])):
        check(0 < line <= len(paths), line)
        path = paths[line-1]
        node, batch = tree[path], list(batch)
        check(path not in checks and tuple(int(r["step"]) for r in batch) == STEPS[:len(batch)], path)
        checks[path] = {int(r["step"]): r for r in batch}
        exact = batch[-1]["outcome"] == "exact"
        for r in batch:
            cutoff = float(r["cutoff"])
            check(int(r["depth"]) == len(path) and abs(float(r["frozen"])-float(node[4])) < .000051
                  and cutoff == float(node[6])+int(exact) and r["ready"] == "1", path)
            if r["outcome"] == "miss":
                check(int(r["visits"]) == cap, r)
            else:
                check(r is batch[-1] and node[7] == "C" and 0 <= int(r["visits"]) <= cap, r)
        if exact:
            check(float(node[5]) == OPT and cutoff == OPT+.05, path)
            print(f"  exact at {batch[-1]['step']} after {batch[-1]['visits']} visits on {node[2]}")
    for line in (folder / "live.txt").read_text().splitlines()[3:]:
        k, n, cut, exact, miss, visits, secs, miss_secs = line.split()
        rows = raw if k == "total" else [r for r in raw if r["step"] == k]
        c = Counter(r["outcome"] for r in rows)
        check([len(rows), c["cutoff"], c["exact"], c["miss"], sum(int(r["visits"]) for r in rows)]
              == list(map(int, [n, cut, exact, miss, visits])), line)
        for group, value in ((rows, secs), ([r for r in rows if r["outcome"] == "miss"], miss_secs)):
            check(abs(fsum(float(r["cpu_s"]) for r in group)-float(value)) < .00001, line)
    return tree, cpu, checks, read(str(folder))


def probe_hours(trace, paths):
    return fsum(float(r["cpu_s"]) for p in paths for r in trace.get(p, {}).values()) / 3600


def compare():
    a, old, x, host_a = audit("p36", BASE)
    b, new, y, host_b = audit("probe2m", CAP)
    check(a.keys() == b.keys() and x.keys() == y.keys(), "different paths")
    check(all(a[p][:4] == b[p][:4] and a[p][7:11] == b[p][7:11] for p in a), "different decisions")
    print(f"Same {len(a)} paths, {sum(a[p][7]=='B' for p in a)} branches, {len(y)} nodes with live checks")
    print(f"Changed final cutoffs {sum(a[p][6] != b[p][6] for p in a)}")
    print(f"CPU saved {(old-new)/3600:.4f} h ({1-new/old:.2%})")
    speed = factor(host_b, host_a)
    print(f"Depth 3-6 DNN iteration time factor {speed:.5f}, adjusted CPU {new/speed/3600:.4f} h, "
          f"adjusted saving {1-new/speed/old:.2%}")
    ends = []
    for name, tree in (("p36", a), ("2M", b)):
        longest, path = max((fsum(float(tree[p[:i]][11]) for i in range(1, len(p)+1)), p) for p in tree)
        ends.append(path)
        print(f"{name} longest post-root path {longest:.2f} CPU s ending {','.join(path[-2:])}")
    check(ends[0] == ends[1], "critical path changed")

    groups = defaultdict(list)
    extra, matched, weak = set(), set(), []
    for p in y:
        s, t = hit(x[p]), hit(y[p])
        groups[s, t].append(p)
        check(y[p].keys() <= x[p].keys() and (not s or 0 < t <= s), p)
        if t:
            check((s != t) == (int(y[p][t]["visits"]) > BASE), p)
        if t and s != t:
            extra.add(p)
            if all(x[p][k][key] == y[p][k][key] for k in y[p] for key in DIAGNOSTICS):
                matched.add(p)
        high = -float("inf")
        for r in y[p].values():
            gl = float(r["gl"])
            if gl <= high:
                weak.append(r)
            high = max(gl, high)
    print("\nFirst live proof step (0 means none). Node hours include probe CPU.")
    print("group                  n    old_h    new_h  saved_h  added_probe_h")
    def row(label, ps):
        before, after = hours(a, ps), hours(b, ps)
        delta = probe_hours(y, ps)-probe_hours(x, ps)
        print(f"{label:20} {len(ps):3} {before:8.4f} {after:8.4f} {before-after:8.4f} {delta:14.4f}")

    for (s, t), ps in sorted(groups.items()):
        row(f"{s:3} -> {t:3}", ps)
    row("no live check", a.keys()-x.keys())
    row("all nodes", a)
    print("Subsets")
    row("new", {p for p in extra if not hit(x[p])})
    row("earlier", {p for p in extra if hit(x[p])})
    row("new or earlier", extra)
    row("  matched inputs", matched)
    row("  other inputs", extra-matched)
    row("all other paths", a.keys()-extra)
    row("identical D fields", [p for p in a if a[p][7] == "D" and a[p][:-1] == b[p][:-1]])
    print("Matched inputs compare cutoff, frozen, best, GL and rounding diagnostics through proof.")
    print("2M proof visits for new/earlier hits. These rows exclude unsuccessful extensions.")
    for lo, hi in ((BASE, 500000), (500000, 1000000), (1000000, CAP)):
        row(f"({lo//1000}k, {hi//1000}k]", [p for p in extra if lo < int(y[p][hit(y[p])]["visits"]) <= hi])
    print(f"2M checks below or tied with previous GL high: {len(weak)}, "
          f"{sum(r['outcome'] != 'miss' for r in weak)} hits, "
          f"{fsum(float(r['cpu_s']) for r in weak):.3f} CPU s including setup")
    return y


def ranks(trace):
    # A score is computed before the walk. The outcome is the proof *at this step*.
    print("\n2M checks requiring >200k visits, same-step sibling pairs, lower gap wins, ties count half.")
    print("step  hits  misses  parents  pairs   CP gap   GL gap  GL / first")
    for step in STEPS:
        scores = {}
        siblings = defaultdict(list)
        for p, rows in trace.items():
            if step not in rows or int(rows[step]["visits"]) <= BASE:
                continue
            r = rows[step]
            cutoff = float(r["cutoff"])
            gap = cutoff - float(r["gl"])
            scores[p] = ((cutoff-float(r["best"]))/cutoff, gap/cutoff,
                         gap/(cutoff-float(rows[100]["gl"])))
            siblings[p[:-1]].append(p)
        hits = {p for p in scores if hit(trace[p]) == step}
        pairs = [(p, q) for g in siblings.values() for p, q in product(g, repeat=2)
                 if p in hits and q not in hits]
        def score(i):
            return sum((scores[p][i] < scores[q][i]) + .5*(scores[p][i] == scores[q][i])
                       for p, q in pairs)

        print(f"{step:4} {len(hits):5} {len(scores)-len(hits):7} {len({p[:-1] for p,q in pairs}):8} "
              f"{len(pairs):6} {score(0):8.1f} {score(1):8.1f} {score(2):11.1f}")
    print("\nObserved proof steps covered on the same prefixes (200k base, ratio capped at 1M).")
    print("No inference about later CP work on paths where a smaller allowance misses a proof.")
    covered = Counter()
    for rows in trace.values():
        carry = Carry(BASE)
        first = float(rows[100]["cutoff"]) - float(rows[100]["gl"])
        for r in rows.values():
            cut, gl = float(r["cutoff"]), float(r["gl"])
            limits = (BASE, carry.offer(cut, gl), ratio(BASE, 1000000, first, cut-gl), 1000000, CAP)
            if r["outcome"] != "miss":
                for k, v in zip(("200k", "carry", "ratio", "1M", "2M"), limits):
                    covered[k] += int(r["visits"]) <= v
    print("   ".join(f"{k} {v}" for k, v in covered.items()))


if __name__ == "__main__":
    ranks(compare())
