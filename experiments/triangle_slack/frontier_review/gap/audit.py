"""Audit CPU exposure and historical coverage using only the committed run archives."""
import gzip
from pathlib import Path
import sys

LAB = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(LAB/"selective"), str(LAB/"tai80b"), str(LAB.parent/"sko42_ab")]
from full_solve import check, load
from peak import fields, records
from rc_scale import RUNS, load as grid_run


def gap(row):
    cutoff = float(row[6])
    return (cutoff - float(row[5])) / max(1, abs(cutoff))


def probes():
    print("tai60b    checks  hits  step 250 s  all live s  share live  share solve  CP branches  max final gap")
    for arm in ("live", "retry"):
        tree, cpu = load(arm, False)
        bs = [r for r in tree.values() if r[7] == "B" and r[5] != "-"]
        steps = (RUNS/f"tai60b-{arm}"/"live.txt").read_text().splitlines()[3:]
        times = {t[0]: t[1:] for t in map(str.split, steps)}
        n, cut, exact, miss, visits, cost, failed = times["250"]
        check(int(n) == int(miss) and int(visits) == int(n)*200000 and cost == failed, arm)
        total = float(times["total"][5])
        check(abs(total-sum(float(t[5]) for k,t in times.items() if k != "total")) < 1e-5, arm)
        print(f"{arm:7} {n:8} {int(cut)+int(exact):5} {float(cost):11.3f} {total:11.3f}"
              f" {float(cost)/total:11.2%} {float(cost)/cpu:12.3%} {len(bs):12} {max(map(gap,bs)):14.4%}")


def pilot():
    root, children = records()
    print("\ntai80b   pre-RC gap   LB gain  frozen s   live s    exit s   total RC s")
    frozen = live = post = cpu = 0.
    for data in [root, *children.values()]:
        t, rc = data["node"].split(), fields(data["rc"])
        if t[7] != "B":
            check(t[2] == "6:1" and t[7] == "C", t)
            continue
        cutoff = float(t[6])
        base = float(rc["base"])
        gain = float(rc["bound"]) - base
        rel = (cutoff-base) / abs(cutoff)
        prior = [float(v) for k,v in rc.items() if k.startswith(("best", "frozen_best"))]
        check(all(cutoff - v > .01 * abs(cutoff) for v in prior), t)
        check(rel > .01 and int(rc["excluded"]) == 0 and
              rc["children"] == rc["child_limited"] == rc["m"] == t[10], t)
        check(all(int(rc.get(k, 0)) == 0 for k in ("probe_hit","frozen_hit")), t)
        f,l,p = (float(rc.get(k,0)) for k in ("frozen_cpu", "probe_cpu", "cpu"))
        frozen += f
        live += l
        post += p
        cpu += data["solver_cpu_s"]
        print(f"{rc['fixes']:7} {rel:11.4%} {gain:9.1f} {f:9.3f} {l:8.3f} {p:9.3f} {f+l+p:12.3f}")
    total = frozen + live + post
    print(f"All open nodes {total:.3f} RC s / {cpu:.3f} solver s ({total/cpu:.2%})")


def grids():
    base, before = grid_run("base")[:2]
    auto, after = grid_run("auto")[:2]
    bs = {k for k in after if auto[k][5] != "-"}
    matched = {k for k in bs & before.keys()
               if base[k][6] == auto[k][6] and base[k][9] == auto[k][9]}
    wide = {k for k in bs if gap(auto[k]) > .003}
    gone = [base[c] for k in matched for c in before[k]-after[k] if base[c][7] != "P"]
    lost = [r for r in gone if r[2].rpartition(",")[0] in wide]
    check(all(r[7] == "D" for r in lost), "Expected only first-solve closures")
    cost = sum(float(r[11]) for r in lost)
    print(f"\nsko42 auto, above 0.003  {len(wide)}/{len(bs)} CP branches,"
          f" {len(wide & matched)}/{len(matched)} matched")
    print(f"Matched CP bounds differ at printed precision on {sum(base[k][5]!=auto[k][5] for k in matched)}")
    print(f"Missing processed children within 0.003  {len(gone)-len(lost)}/{len(gone)}")
    print(f"Above 0.003  {len(lost)} missing DNN leaves costing {cost:.3f} base CPU s,"
          f" break-even {1000*cost/len(wide & matched):.1f} ms per matched wide line")
    with gzip.open(RUNS/"sko49-est-261204/nodes.txt.gz", "rt") as f:
        rows = [r for r in map(str.split,f) if r[7] == "B" and r[5] != "-"]
    check(len({r[2] for r in rows}) == len(rows), "Repeated estimate path")
    cutoff, = {float(r[6]) for r in rows}
    print(f"sko49 estimator, cutoff {cutoff:.2f}, above 0.003  "
          f"{sum(gap(r) > .003 for r in rows)}/{len(rows)} CP branches")


if __name__ == "__main__":
    probes()
    pilot()
    grids()
