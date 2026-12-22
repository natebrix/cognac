"""Reproduce the paired tai60b retry comparison and fixed-trace probe audit."""
from collections import Counter, defaultdict
import csv
from itertools import groupby, product
from math import fsum
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "probe_budget")]
from full_solve import ROOT, N, OPT, load, check, hours
from budget import Carry, ratio

RUN = ROOT / "infra/phase1/runs/tai60b-p36"
BASE = 200000


def tree():
    _, live = load("live", True)
    a, old = load("retry", True)
    b, new = load("p36", True)
    print(f"Total solver CPU saved {(old-new)/3600:.4f} h ({1-new/old:.2%}), "
          f"vs live {(live-new)/3600:.4f} h ({1-new/live:.2%})")
    check(b.keys() <= a.keys(), "additional path")
    missing = a.keys() - b.keys()
    gone = defaultdict(set)
    for p in missing:
        check(p[:-1] in b and a[p][7] in ("D", "C"), p)
        gone[p[:-1]].add(p)
    branches = {p for p in b if b[p][7] == "B"}
    for p in b:
        check(a[p][:4] == b[p][:4] and a[p][7:10] == b[p][7:10], p)
    width = {p: int(a[p][10]) for p in branches}
    pct = {p: (100*width[p] + N-len(p)-1)//(N-len(p)) for p in branches}
    changed = {p for p in branches if width[p] != int(b[p][10])}
    check(changed == set(gone) == {p for p in branches if width[p] > 10 and pct[p] <= 36},
          "unexpected set of shorter lines")
    same = {p for p in b if a[p][6] == b[p][6]}
    check(all(a[p][4:6] == b[p][4:6] for p in changed), "different parent bounds")
    check(all(float(a[p][6]) < float(b[p][6]) for p in changed - same), "cutoff direction")
    print(f"Shared {len(b)} including {len(branches)} branches, cutoff equal on {len(same)}")
    print(f"Shared nodes saved {hours(a,b)-hours(b,b):.4f} h, "
          f"outside timers {old-new-3600*(hours(a,a)-hours(b,b)):+.3f} s")
    for k in ("D", "C"):
        lost = [q for q in missing if a[q][7] == k]
        identical = [p for p in b if b[p][7] == k and a[p][:-1] == b[p][:-1]]
        print(f"{k} leaves absent {len(lost):3} {hours(a,lost):.4f} h, "
              f"identical fields except CPU {len(identical):3} "
              f"{hours(a,identical):.4f} -> {hours(b,identical):.4f} h")
    print("Line group       parents  old  new  gone   gone_h   parent_delta_s  net_h")
    def show(label, parents):
        leaves = set().union(*(gone[p] for p in parents))
        x, y = sum(width[p] for p in parents), sum(int(b[p][10]) for p in parents)
        check(x-y == len(leaves), label)
        delta = hours(b,parents) - hours(a,parents)
        saved = hours(a,leaves)
        print(f"{label:17} {len(parents):6} {x:4} {y:4} {x-y:5} {saved:8.4f} "
              f"{delta*3600:16.2f} {saved-delta:7.4f}")
    show("all shortened", changed)
    show("equal cutoff", changed & same)
    show("cap only", {p for p in changed if pct[p] <= 25})
    show("over 25%", {p for p in changed if pct[p] > 25})
    show("exactly 36%", {p for p in changed if pct[p] == 36})
    print("Recorded width is a proxy for interrupted first-pass searches.")
    print("First pct  free  before  after  line  omitted CPU s  parent")
    for p in sorted(changed, key=lambda p: (pct[p], p)):
        print(f"{pct[p]:8} {N-len(p):5} {width[p]:7} {b[p][10]:>6} {b[p][9]:>5} "
              f"{hours(a,gone[p])*3600:14.2f}  {b[p][2]}")
    print("Next distinct candidates by recorded width")
    for p in sorted((p for p in branches if 36 < pct[p] < 65), key=pct.get):
        leaves = {q for q in b if q and q[:-1] == p and b[q][7] != "B"}
        print(f"{pct[p]}% {width[p]}/{N-len(p)} {b[p][9]} {len(leaves)} direct leaves "
              f"{hours(b,leaves):.4f} h  {b[p][2]}")
    for arm, nodes in (("retry", a), ("p36", b)):
        def chain(p):
            return fsum(float(nodes[p[:i]][11]) for i in range(1, len(p)+1))
        end = max(nodes, key=chain)
        print(f"{arm} longest post-root CPU chain {chain(end):.2f} s  {nodes[end][2]}")
    return list(b.values())


def probes(nodes):
    # coord/export.py emits one line per node that ran DNN, in node order.
    check(all(n[4] != "-" for n in nodes), "incomplete DNN coverage")
    with (RUN / "live_progress.csv").open() as f:
        raw = list(csv.DictReader(f))
    seen = set()
    by_step = defaultdict(list)
    observations = []
    for key, parts in groupby(raw, lambda r: int(r["node"])):
        check(0 < key <= len(nodes) and key not in seen, key)
        seen.add(key)
        node = nodes[key-1]
        rows = list(parts)
        steps = [int(r["step"]) for r in rows]
        check(steps == [100,250,500,750][:len(rows)], key)
        exact = rows[-1]["outcome"] == "exact"
        carry = Carry(BASE)
        first = float(rows[0]["cutoff"]) - float(rows[0]["gl"])
        high = best = -float("inf")
        for r in rows:
            step, v = int(r["step"]), int(r["visits"])
            cut, gl = float(r["cutoff"]), float(r["gl"])
            check(node[1] == r["depth"] and abs(float(node[4])-float(r["frozen"])) < .000051
                  and cut == float(node[6])+int(exact) and r["ready"] == "1", key)
            hit = r["outcome"] != "miss"
            check((not hit and v == BASE) or
                  (hit and r is rows[-1] and node[7] == "C" and 0 <= v <= BASE), key)
            if exact:
                check(float(node[5]) == OPT and cut == OPT+.05, key)
            c, q = carry.offer(cut, gl), ratio(BASE, 1000000, first, cut-gl)
            check(not hit or v <= min(c,q), key)
            if gl < high:
                check(float(r["best"]) > best, key)
            obs = dict(step=step, depth=int(r["depth"]), hit=hit, outcome=r["outcome"],
                       visits=v, cpu=float(r["cpu_s"]), record=gl > high, below=gl < float(r["best"]),
                       carry=c, ratio=q, later=rows[-1]["outcome"] != "miss" and not hit,
                       branch=node[7] == "B", path=node[2], parent=tuple(node[2].split(",")[:-1]),
                       cp_gap=(cut-float(r["best"]))/cut, gl_gap=(cut-gl)/cut, relative=(cut-gl)/first)
            observations.append(obs)
            by_step[step].append(obs)
            high, best = max(gl, high), float(r["best"])
    print(f"\nObserved checks {len(raw)} at {len(seen)} nodes")
    print("Step   total   hits  new_GL  nonrecord  hits_on_record  nonrecord_s")
    for line in (RUN / "live.txt").read_text().splitlines()[3:]:
        k, n, cut, exact, misses, v, cpu, miss_cpu = line.split()
        group = observations if k == "total" else by_step[int(k)]
        hit = [r for r in group if r["hit"]]
        count = Counter(r["outcome"] for r in group)
        check([len(group), count["cutoff"], count["exact"], count["miss"], sum(r["visits"] for r in group)]
              == list(map(int, (n,cut,exact,misses,v))), k)
        check(abs(fsum(r["cpu"] for r in group)-float(cpu)) < .00001 and
              abs(fsum(r["cpu"] for r in group if not r["hit"])-float(miss_cpu)) < .00001, k)
        weak = [r for r in group if not r["record"]]
        print(f"{k:5} {len(group):6} {len(hit):6} {len(group)-len(weak):7} {len(weak):10} "
              f"{sum(r['record'] for r in hit):15} {fsum(r['cpu'] for r in weak):12.3f}")
    print("Depth   attempts   hits")
    for lo, hi in ((1,3),(4,8),(9,18),(19,21)):
        group = [r for r in observations if lo <= r["depth"] <= hi]
        print(f"{lo:2}-{hi:2} {len(group):10} {sum(r['hit'] for r in group):6}")
    hits = [r for r in observations if r["hit"]]
    print("Hits with live GL below running CP best", sum(r["below"] for r in hits))
    largest = max(hits, key=lambda r: r["visits"])
    print("Costliest hit by visits", largest["path"], largest["step"], largest["visits"])
    actual = sum(r["visits"] for r in observations)
    print(f"Original visits {actual}")
    for rule in ("carry", "ratio"):
        more = [r for r in observations if not r["hit"] and r[rule] > BASE]
        total = sum(r["visits"] if r["hit"] else r[rule] for r in observations)
        print(f"{rule}: all {len(hits)} hits fit, {len(more)} extended misses, "
              f"{total} visits if every extension misses ({total/actual-1:+.2%})")
        for step in (500,750):
            misses = [r for r in by_step[step] if not r["hit"]]
            for want in (True, False):
                chosen = [r for r in misses if (r[rule] > BASE) == want]
                print(f"  {step} {'extend' if want else 'other ':6} {len(chosen):3}, "
                      f"later live hits {sum(r['later'] for r in chosen):2}, "
                      f"eventual branches {sum(r['branch'] for r in chosen):3}")

    print("\nStep-500 extensions and later live proofs, conditional on depth")
    for rule in ("carry", "ratio"):
        groups = defaultdict(list)
        for r in by_step[500]:
            if not r["hit"]:
                groups[r["depth"]].append(r)
        # Select equally many per depth uniformly. The expectation is exact,
        # with no independence assumption across related branches.
        expected = fsum(sum(x[rule] > BASE for x in g) * sum(x["later"] for x in g) / len(g)
                        for g in groups.values())
        actual = sum(x["later"] and x[rule] > BASE for g in groups.values() for x in g)
        print(f"{rule:5} expected at random within depth {expected:.3f}, observed {actual}")
    print("\nMatched hit/miss pairs. Smaller gap ranks first. Ties count half.")
    print("group    score  outcome  groups  pairs    CP gap    GL gap   GL / first")
    for key in ("depth", "parent"):
        for step, target in ((100,100), (500,500), (750,750), (500,750)):
            # For the last comparison look only at nodes that missed at
            # 500 and actually reached 750. Score with step-500 fields only.
            eligible = {r["path"] for r in by_step[target]}
            groups = defaultdict(list)
            for r in by_step[step]:
                if r["path"] in eligible:
                    groups[r[key]].append(r)
            flag = "hit" if step == target else "later"
            pairs = [(a, b) for g in groups.values() for a, b in product(g, repeat=2)
                     if a[flag] and not b[flag]]
            contributing = {a[key] for a, b in pairs}

            def rank(metric):
                return sum((a[metric] < b[metric]) + .5*(a[metric] == b[metric])
                           for a, b in pairs)

            print(f"{key:7} {step:6} {target:8} {len(contributing):7} {len(pairs):6}",
                  *(f"{rank(metric):9.1f}" for metric in ("cp_gap", "gl_gap", "relative")))


if __name__ == "__main__":
    probes(tree())
