"""Where the work is, by depth and gap: the work under each node a run branched against the node's relative
gap. For sko49 from its estimate (infra/phase1/runs/sko49-est-261204): the solve phase's trace plus the
estimator's open nodes below it. For a closed run (sko42-261202-base, ...) from its trace alone, exactly.

The work under a traced node v (its own bound excluded) is the CPU of every traced node below it plus, for
every sampled open node u below it, u's estimated subtree (the stratum's exact part and the mean of its
dives) over u's sampling probability pi (coord/dives.py, combine). That is a Horvitz-Thompson estimate:
unbiased by node, noisy for one node (most depth-4 open nodes are sampled at 0.1, depth 5 and below at 0.03),
so the law is read from means over bins of the gap, not node by node. The 13 dives units that never merged
are missing (the readout's SLOW PENDING): their subtrees, which are the largest, are not in any node's work.

Relative gap: (incumbent - the node's last DNN bound) / (incumbent - root QPB), the sb.gap quantity, the
incumbent being the node's cutoff + 1.95 (every objective value of these instances is even). sko49: the
estimate's incumbent 23,388 and the root's QPB 21,003.23 (results_partial.txt), 2,384.8 units.

  python3 -I experiments/sb_gate/sko49_law.py                                  # sko49; writes sko49_law.tsv
  python3 -I experiments/sb_gate/sko49_law.py infra/phase1/runs/sko42-261202-base   # a closed run
"""
import gzip
import json
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tracelib import read_trace  # noqa: E402

RUN = "infra/phase1/runs/sko49-est-261204"
STEP = 2.0


def strata_estimates(path):
    strata, dives = {}, {}
    with gzip.open(path, "rt") as f:
        for ln in f:
            d = json.loads(ln)
            if d["type"] == "stratum":
                strata[d["key"]] = d
            elif d["type"] == "dive":
                dives.setdefault(d["key"], []).append(d)
    est = {}
    for k, s in strata.items():
        pi = float(s.get("pi", 1.0)) or 1.0
        ds = dives.get(k, [])
        own = float(s.get("exact_cpu_by_depth", {}).get(str(s["depth"]), 0.0))
        c = s["exact_cpu"] + (statistics.fmean(x["cpu"] for x in ds) if ds else 0.0)
        n = s["exact_nodes"] + (statistics.fmean(x["nodes"] for x in ds) if ds else 0.0)
        est[tuple(k.split(","))] = dict(cpu=c / pi, nodes=n / pi, below=(c - own) / pi, depth=s["depth"], pi=pi)
    return est


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else RUN
    nodes = read_trace(f"{run}/nodes.txt.gz")
    dv = f"{run}/dives/dives.jsonl.gz"
    est = strata_estimates(dv) if os.path.exists(dv) else {}
    root = nodes[()]
    inc = lambda n: n.cutoff + STEP - 0.05
    G = inc(root) - root.qpb
    # attach each open stratum to its traced ancestors (by prefix of the fixes, in the order made)
    extra_c = {k: 0.0 for k in nodes}
    extra_n = {k: 0.0 for k in nodes}
    unmatched = 0
    for k, e in est.items():
        hit = False
        for j in range(len(k)):
            a = k[:j]
            if a in nodes:
                extra_c[a] += e["cpu"]
                extra_n[a] += e["nodes"]
                hit = True
        if not hit:
            unmatched += 1
    tot = root.sub_cpu + extra_c[()]
    print(f"root gap {G:.1f}; traced CPU {root.sub_cpu / 3600:,.0f} h, open nodes' estimate {extra_c[()] / 3600:,.0f} h, "
          f"total {tot / 3600:,.0f} h; strata not under the root: {unmatched}")
    rows = []
    for k, n in nodes.items():
        if n.outcome != "B" or n.depth < 1 or n.depth > 5:
            continue
        W = (n.sub_cpu - n.cpu) + extra_c[k]
        Wn = (n.sub_nodes - 1) + extra_n[k]
        rows.append(dict(depth=n.depth, key=",".join(k), short=inc(n) - n.best(),
                         rel=(inc(n) - n.best()) / (inc(n) - root.qpb),
                         own=n.cpu, W=W, Wn=Wn, dnn=n.dnn, cut=n.cut, kids=n.kids))
    here = os.path.dirname(os.path.abspath(__file__))
    name = "sko49_law.tsv" if run == RUN else os.path.basename(run.rstrip("/")) + "_law.tsv"
    with open(os.path.join(here, name), "w") as f:
        f.write("depth\tnode\tshort\trelgap\town_cpu\tW_cpu\tW_nodes\tdnn\tcut\tkids\n")
        for r in sorted(rows, key=lambda r: (r["depth"], -r["rel"])):
            f.write(f"{r['depth']}\t{r['key']}\t{r['short']:.2f}\t{r['rel']:.5f}\t{r['own']:.1f}\t{r['W']:.1f}\t"
                    f"{r['Wn']:.1f}\t{r['dnn']}\t{r['cut']}\t{r['kids']}\n")

    for d in (1, 2, 3, 4):
        h = sorted([r for r in rows if r["depth"] == d], key=lambda r: -r["rel"])
        if not h:
            continue
        sw = sum(r["W"] for r in h)
        print(f"\ndepth {d}: {len(h)} branched nodes traced, work under them {sw / 3600:,.0f} CPU h "
              f"({sw / tot:.0%} of the total); gap {h[-1]['rel']:.3f}-{h[0]['rel']:.3f}, own bound "
              f"{statistics.fmean(r['own'] for r in h):,.0f} s a node")
        # bins of the relative gap
        edges = {1: [0.0, 1.0], 2: [0.0, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 1.0],
                 3: [0.0, 0.04, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 1.0],
                 4: [0.0, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10, 1.0]}[d]
        print(f"  {'gap bin':>11} {'nodes':>6} {'mean W h':>9} {'median W h':>10} {'share of W':>10}")
        mids, lw = [], []
        for lo, hi in zip(edges, edges[1:]):
            b = [r for r in h if lo <= r["rel"] < hi]
            if not b:
                continue
            m = statistics.fmean(r["W"] for r in b) / 3600
            print(f"  {lo:.2f}-{hi:.2f} {len(b):>6} {m:9.2f} {statistics.median(r['W'] for r in b) / 3600:10.2f} "
                  f"{sum(r['W'] for r in b) / sw:10.1%}")
        # least squares of ln(mean W) on the gap, over bins of equal count (12 a bin; W > 0)
        k = max(3, len(h) // 12)
        hs = sorted(h, key=lambda r: r["rel"])
        xs, ys = [], []
        for i in range(0, len(hs) - k + 1, k):
            b = hs[i:i + k]
            m = statistics.fmean(r["W"] for r in b)
            if m > 0:
                xs.append(statistics.fmean(r["rel"] for r in b))
                ys.append(math.log(m / 3600))
        if len(xs) >= 3:
            mx, my = statistics.fmean(xs), statistics.fmean(ys)
            sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
            r2 = 1 - sum((y - (my + sl * (x - mx))) ** 2 for x, y in zip(xs, ys)) / sum((y - my) ** 2 for y in ys)
            print(f"  ln(mean W, CPU h) = {my - sl * mx:.2f} + {sl:.1f} x gap over {len(xs)} bins of {k} nodes "
                  f"(R2 {r2:.2f}): a factor e every {1 / sl:.4f} of gap, {1 / sl * G:.0f} units")
        # what a gate at G would fire on
        print(f"  {'gate G':>7} {'fires':>6} {'share of nodes':>14} {'share of W':>10}")
        for q in (0.5, 0.25, 0.10, 0.05, 0.02):
            i = max(1, int(q * len(h)))
            Gq = h[i - 1]["rel"]
            sel = [r for r in h if r["rel"] >= Gq]
            print(f"  {Gq:7.3f} {len(sel):>6} {len(sel) / len(h):14.1%} {sum(r['W'] for r in sel) / sw:10.1%}")


if __name__ == "__main__":
    main()
