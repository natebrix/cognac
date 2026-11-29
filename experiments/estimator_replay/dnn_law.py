"""What decides a child's subtree, measured on finished trees: the DNN bound (Nov 29).

For every branched node, its children: which of them branch (the search's own test is the child's best
bound, DNN or cut phase, against the cutoff), and how large the subtree of each one that branches is.
Two measures, by depth of the child:
  sep    how well a shortfall separates the children that branch from those fathomed, within siblings:
         the share of (branched, fathomed) sibling pairs the shortfall orders right (an AUC; 0.5 is
         chance). For the best bound (the search's own decision, so near 1 by construction except
         for nodes fathomed by elimination or popped) and for the child's QPB bound (what k1.5 weights by).
  law    within siblings that branch, log(subtree CPU) on the absolute shortfall s = cutoff - best bound:
         the slope beta (per unit of objective), its doubling length ln2 / beta, the within-parent R^2,
         and the slope in units of the depth's median shortfall (b of QAP_EST_SURV), as size_model.py.
A dive weight proportional to a survivor's subtree is exp(beta s): the zero-variance choice if the law
held exactly.
    python3 -I dnn_law.py TRACE [TRACE ...]      (a node trace, or a directory of tree shards)
"""
import math, os, statistics, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay


def auc(pos, neg):
    if not pos or not neg: return None
    good = 0.0
    for p in pos:
        for q in neg: good += 1.0 if p > q else 0.5 if p == q else 0.0
    return good / (len(pos) * len(neg))


def main(path):
    T = replay.Tree(replay.load_shards(path) if os.path.isdir(path) else replay.load_trace(path))
    n = len(T.depth)
    short = [T.cutoff[i] - T.best[i] for i in range(n)]
    qshort = [T.cutoff[i] - T.qpb[i] for i in range(n)]
    med = defaultdict(list)
    for i in range(n):
        if T.branched[i]: med[T.depth[i]].append(short[i])
    med = {d: max(statistics.median(v), 1e-9) for d, v in med.items()}
    sep = defaultdict(lambda: [0.0, 0.0, 0])            # depth: sum AUC best, sum AUC qpb, parents
    law = defaultdict(lambda: [[], [], []])              # depth: demeaned s, demeaned log C, demeaned x
    nb = defaultdict(int); nk = defaultdict(int)
    for i in range(n):
        if not T.branched[i]: continue
        ks = [j for j in T.kids[i] if T.out[j] != "P"]
        if not ks: continue
        d = T.depth[i] + 1
        nk[d] += len(ks)
        br = [j for j in ks if T.branched[j]]; fa = [j for j in ks if not T.branched[j]]
        nb[d] += len(br)
        a1 = auc([short[j] for j in br], [short[j] for j in fa])
        a2 = auc([qshort[j] for j in br if not math.isnan(qshort[j])], [qshort[j] for j in fa if not math.isnan(qshort[j])])
        if a1 is not None and a2 is not None:
            sep[d][0] += a1; sep[d][1] += a2; sep[d][2] += 1
        sv = [j for j in br if T.C[j] > 0]
        if len(sv) < 2: continue
        s = [short[j] for j in sv]; y = [math.log(T.C[j]) for j in sv]
        ms, my = statistics.fmean(s), statistics.fmean(y)
        law[d][0] += [v - ms for v in s]; law[d][1] += [v - my for v in y]
        law[d][2] += [(v - ms) / med.get(d, 1e-9) for v in s]
    name = os.path.basename(path.rstrip("/")).replace("nodes.txt.gz", "") or path
    if name.endswith("/") or not name: name = path
    tot = T.C[T.root] / 3600
    print(f"## {path}: {T.N[T.root]:,} nodes, {tot:,.1f} CPU h, deepest {T.maxd[T.root]}")
    print("| depth | children | branched | sep: best | sep: QPB | survivors in fit | beta /unit | doubling | R^2 | b (median units) | median s |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    allx, ally = [], []
    for d in sorted(set(nk) | set(law)):
        sb = f"{sep[d][0] / sep[d][2]:.2f}" if sep[d][2] else "-"
        sq = f"{sep[d][1] / sep[d][2]:.2f}" if sep[d][2] else "-"
        xs, ys, zs = law[d]
        if len(xs) >= 5:
            sxx = sum(v * v for v in xs); sxy = sum(a * b for a, b in zip(xs, ys)); syy = sum(v * v for v in ys)
            szz = sum(v * v for v in zs); szy = sum(a * b for a, b in zip(zs, ys))
            beta = sxy / sxx if sxx else float("nan"); r2 = sxy * sxy / (sxx * syy) if sxx and syy else float("nan")
            bm = szy / szz if szz else float("nan")
            dbl = f"{math.log(2) / beta:,.0f}" if beta > 0 else "-"
            fit = f"{len(xs)} | {beta:.4f} | {dbl} | {r2:.2f} | {bm:.2f} | {med.get(d, float('nan')):,.0f}"
            allx += xs; ally += ys
        else:
            fit = f"{len(xs)} | - | - | - | - | {med.get(d, float('nan')):,.0f}"
        print(f"| {d} | {nk[d]:,} | {nb[d]:,} | {sb} | {sq} | {fit} |")
    if allx:
        sxx = sum(v * v for v in allx); sxy = sum(a * b for a, b in zip(allx, ally)); syy = sum(v * v for v in ally)
        print(f"all depths pooled (within parent): beta {sxy / sxx:.4f}, R^2 {sxy * sxy / (sxx * syy):.2f}, {len(allx)} survivors")
    print()


if __name__ == "__main__":
    for p in sys.argv[1:]: main(p)
