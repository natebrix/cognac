"""Question 2: are relabeling cuts violated at the nodes of the standard tree?

usage: violate.py N [depth-1 trace] : every depth-1 child at the tree's budget (60 + 250).
Prints per node: status, gap to cutoff, primal-minus-bound of the final iterate (the noise
scale of g), then for each family the number violated, the largest g and the sum of positive g.
"""
import sys
import numpy as np
from swap import *


def families(n, rows, cols):
    """name -> (side, perms). rows: fixed locations, cols: fixed facilities."""
    return {
        "L-fixed": (0, perms_through(n, rows)),
        "F-fixed": (1, perms_through(n, cols)),
        "L-free": (0, free_transpositions(n, rows)),
        "F-free": (1, free_transpositions(n, cols)),
        "L-3cyc": (0, perms_through(n, rows, True)[len(perms_through(n, rows)):]),
        "F-3cyc": (1, perms_through(n, cols, True)[len(perms_through(n, cols)):]),
    }


def report(P, res, label, out=sys.stdout):
    n = P.n
    rows = [i for i, _ in res["fixes"]]
    cols = [a for _, a in res["fixes"]]
    best = res.get("best", float("nan"))
    gap = P.cutoff - best
    prim = primal(P, res)
    s = f"{label:14s} gap {gap/1e6:8.3f}M  primal-lb {(prim-best)/1e6:8.3f}M |"
    stats = {}
    for name, (side, perms) in families(n, rows, cols).items():
        if not perms:
            continue
        g = violations(P, res, side, perms)
        stats[name] = g
        s += f" {name} {int((g > 0).sum())}/{len(g)} max {g.max()/1e6:.3f}M sum+ {np.maximum(g, 0).sum()/1e6:.3f}M |"
    print(s, file=out, flush=True)
    return stats


if __name__ == "__main__":
    n = int(sys.argv[1])
    P = Probe(n)
    root = P.solve([])
    root["best"] = float(open(WORK / f"n{n}/trace").read().split()[5])
    # at the root "fixed" is empty: report all transpositions on both sides
    g0 = violations(P, root, 0, free_transpositions(n, []))
    g1 = violations(P, root, 1, free_transpositions(n, []))
    prim = primal(P, root)
    print(f"root  gap {(P.cutoff-root['best'])/1e6:.3f}M primal-lb {(prim-root['best'])/1e6:.3f}M | "
          f"L {int((g0>0).sum())}/{len(g0)} max {g0.max()/1e6:.3f}M | F {int((g1>0).sum())}/{len(g1)} max {g1.max()/1e6:.3f}M")
    for line in open(WORK / f"n{n}/d1.node"):
        t = line.split()
        i, a = map(int, t[2].split(":"))
        res = P.solve([(i, a)])
        report(P, res, f"{t[2]} {t[7]}")
    P.close()
