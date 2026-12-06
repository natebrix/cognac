"""The trade at sko49: what a gate sb.gap = d:G costs and what it can save, by depth, from the estimate's work
law (sko49_law.tsv, sko49_law.py) and a firing's cost from sko49's own child solves.

For a depth d and gate G:
  fires  = N_d x (share of the traced branched depth-d nodes with relative gap >= G), N_d the branched depth-d
           nodes of the whole tree (the estimate's depth-(d+1) nodes over 49 - d children each);
  cost   = fires x C_d(G), a firing's CPU (below);
  reach  = (share of the traced depth-d nodes' work under those nodes) x W_d, W_d the estimate's CPU below
           depth d;
  break-even g = cost / reach: the fraction of the reached work the firings must save to pay.
The marginal node, from the law's fit by depth (ln mean W = a + b x gap, as sko49_law.py prints it): the gap G*
at which g x W(G*) equals a firing's cost, the gate that fires exactly where a firing pays for a gain g.
A gain g (the subtree under the firing's line over the rule's, less one, work-weighted) is not measured on sko49;
the table shows the gate that maximizes g x reach - cost for several g.

A firing's cost at sko49 (c7a CPU of the run's workers). Measured at depth 1 (sko49-est-261204, results: 10
firings, 1,652 child solves, 247,800 iterations, 136,043 s: 82 s a solve at 150 iterations; the trace's depth-1
lines: three nodes without symmetry, 8 lines x 48 cells, 26,600-33,100 s each, and seven with it, 4 rows x 27
or 9 cells, 4,200-10,100 s; so sb.early = 2 left 1,652 of about 1,836 cells, 0.90, under the plain sum there).
Below depth 1 [e]: EARLY x 8 lines x (49 - d) cells; a cell is the child's first solve where the trace has the
child fathomed by it (the cap is not reached), else 150 iterations at the child depth's rate (DNN bound by
level, time / iterations), scaled by CAL so that a 150-iteration cell at depth 1's children costs the measured
82 s; cells from the traced children of nodes in the same gap bin, and where a bin has none, the bin below's
(lower: an underestimate there). EARLY: 0.6, from 0.4 to 0.9: wil50's depth-2 firings under sb.exp = 5 and
sb.early = 2 solved 154 to 263 of 384 cells (line_truth/d2/solver.txt on claude/cool-babbage-ilnogj), sko42's
depth-1 firings under the plain sum 2,133 of about 2,990 (sko42-261202-base), sko49's 0.90.

  python3 -I experiments/sb_gate/sko49_law.py && python3 -I experiments/sb_gate/econ.py
"""
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tracelib import read_trace  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = "infra/phase1/runs/sko49-est-261204"
N = 49
INC = 23388.0
# sko49-est-261204 readout: nodes and CPU h by depth, done + estimated rest
NODES = {0: 1, 1: 10, 2: 293, 3: 12065, 4: 284535, 5: 1062273, 6: 2048982, 7: 2730453, 8: 2030772,
         9: 1734009, 10: 4140180, 11: 10478}
CPU_H = {0: 5.51, 1: 41.79, 2: 41.27, 3: 934.43, 4: 4852.90, 5: 9935.67, 6: 12244.12, 7: 10986.54,
         8: 7592.74, 9: 10316.68, 10: 6477.79, 11: 16.47}
TOTAL_H = 65871.2   # the readout's tree, with the 13 unmerged units imputed
# DNN bound by level, time / iterations (results_partial.txt): seconds an iteration at a node of that depth
RATE = {2: 13740.48 / 20680, 3: 272298.08 / 468403, 4: 1822462.52 / 3490904, 5: 1674434.92 / 3706380,
        6: 428177.22 / 1075051}
EARLY = 0.6         # share of a firing's cells solved under sb.early = 2 (0.4 to 0.9; see above)
EARLY_RANGE = (0.4, 0.9)
LINES = 8           # sb.k = 4 rows and 4 columns
CAL = 82.0 / (150 * RATE[2])   # a measured 150-iteration child solve at depth 1 over the model's


def load_law():
    rows = []
    with open(os.path.join(HERE, "sko49_law.tsv")) as f:
        head = f.readline().split()
        for ln in f:
            r = dict(zip(head, ln.rstrip("\n").split("\t")))
            rows.append(dict(depth=int(r["depth"]), key=r["node"], rel=float(r["relgap"]), W=float(r["W_cpu"])))
    return rows


def cell_costs():
    """mean cell cost (s) by (depth, gap bin) from the traced children"""
    T = read_trace(f"{RUN}/nodes.txt.gz")
    G = INC - T[()].qpb
    kids = {}
    for k, n in T.items():
        if k:
            kids.setdefault(k[:-1], []).append(n)
    out = {}
    for k, n in T.items():
        if n.outcome != "B" or n.depth not in (2, 3, 4):
            continue
        rel = (INC - n.best()) / G
        b = bin_of(n.depth, rel)
        cap = 150 * RATE[n.depth + 1] * CAL
        for c in kids.get(k, []):
            out.setdefault((n.depth, b), []).append(min(c.cpu * CAL, cap) if c.outcome == "D" else cap)
    return {k: (statistics.fmean(v), len(v)) for k, v in out.items()}


BINS = [0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 1.0]


def bin_of(d, rel):
    for lo, hi in zip(BINS, BINS[1:]):
        if lo <= rel < hi:
            return lo
    return BINS[-2]


def fit(rows):
    """ln(mean W, CPU h) = a + b x gap over equal-count bins of the gap, as sko49_law.py prints it"""
    k = max(3, len(rows) // 12)
    hs = sorted(rows, key=lambda r: r["rel"])
    xs, ys = [], []
    for i in range(0, len(hs) - k + 1, k):
        b = hs[i:i + k]
        m = statistics.fmean(r["W"] for r in b)
        if m > 0:
            xs.append(statistics.fmean(r["rel"] for r in b))
            ys.append(math.log(m / 3600))
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    return my - b * mx, b


def main():
    law = load_law()
    cells = cell_costs()
    print(f"A firing's cost [e], CPU h, by depth and gap bin (from the traced children; cells solved: "
          f"{EARLY} x {LINES} lines x (49 - d) cells; x{EARLY_RANGE[0] / EARLY:.2f} to x{EARLY_RANGE[1] / EARLY:.2f} "
          f"for EARLY {EARLY_RANGE[0]} to {EARLY_RANGE[1]}):")
    cost = {}
    for d in (2, 3, 4):
        line = []
        last = None
        for lo in BINS[:-1]:
            c = cells.get((d, lo))
            if c and c[1] >= 20:
                last = c[0]
                note = f"{c[1]} children"
            else:
                note = "none: the bin below"
            if last is None:
                continue
            h = EARLY * LINES * (N - d) * last / 3600
            cost[(d, lo)] = h
            line.append(f"{lo:.2f}: {h:.2f} ({note})")
        print(f"  depth {d}: " + "; ".join(line))

    print("\nThe marginal node: the gap G* at which g x W(G*) = a firing's cost, W(gap) = exp(a + b x gap) the mean work "
          "under a branched node at that gap (CPU h); fire above G*:")
    for d in (2, 3, 4):
        a, b = fit([r for r in law if r["depth"] == d])
        out = []
        for g in (0.03, 0.05, 0.10, 0.20, 0.30):
            c = max(v for (dd, _), v in cost.items() if dd == d)
            for _ in range(3):
                G = (math.log(c / g) - a) / b
                c = cost.get((d, bin_of(d, G)), c)
            out.append(f"g {g}: {G:.3f}")
        print(f"  depth {d} (ln W = {a:.2f} + {b:.1f} gap): " + "; ".join(out))

    print("\nThe trade by depth and gate (fires and cost over the whole tree; reach = the work under the fired "
          "nodes, CPU h):")
    for d in (2, 3, 4):
        h = sorted([r for r in law if r["depth"] == d], key=lambda r: -r["rel"])
        Nd = NODES[d + 1] / (N - d)
        Wd = TOTAL_H - sum(CPU_H[j] for j in range(d + 1))
        sw = sum(r["W"] for r in h)
        top = max(h, key=lambda r: r["W"])
        sw_drop = sw - top["W"]
        print(f"\n depth {d}: {Nd:,.0f} branched nodes in the tree, {Wd:,.0f} CPU h below depth {d}; "
              f"{len(h)} traced (the largest one {top['W'] / sw:.0%} of their work, at gap {top['rel']:.3f})")
        print(f"  {'G':>6} {'fires':>6} {'cost h':>7} {'% run':>6} {'reach':>7} {'w/o top':>7} {'break-even g':>12}"
              f" {'net, g 0.02':>11} {'0.05':>7} {'0.10':>7} {'0.20':>7}")
        best = {}
        for G in [x / 1000 for x in range(20, 141, 5)]:
            sel = [r for r in h if r["rel"] >= G]
            if not sel:
                continue
            fires = Nd * len(sel) / len(h)
            c = sum(cost.get((d, bin_of(d, r["rel"])), max(v for (dd, _), v in cost.items() if dd == d))
                    for r in sel) / len(sel) * fires
            pw = sum(r["W"] for r in sel) / sw
            pw2 = (sum(r["W"] for r in sel) - (top["W"] if top in sel else 0)) / sw_drop
            reach = pw * Wd
            nets = {g: g * reach - c for g in (0.02, 0.05, 0.10, 0.20)}
            for g, v in nets.items():
                if g not in best or v > best[g][1]:
                    best[g] = (G, v, fires, c, pw)
            print(f"  {G:6.3f} {fires:6.0f} {c:7.0f} {c / TOTAL_H:6.2%} {pw:7.0%} {pw2:7.0%} {c / reach:12.3f}"
                  f" {nets[0.02]:11.0f} {nets[0.05]:7.0f} {nets[0.10]:7.0f} {nets[0.20]:7.0f}")
        print("  the best gate by g: " + "; ".join(
            f"g {g}: G {b[0]:.3f} ({b[2]:.0f} fires, {b[3]:.0f} CPU h, reach {b[4]:.0%}, net {b[1]:,.0f} CPU h)"
            for g, b in sorted(best.items())))


if __name__ == "__main__":
    main()
