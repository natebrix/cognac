"""Question 3: does pricing relabeling cuts raise the certified bound at equal budgets?

usage: price.py N depth1|depth2 [limit per parent] [parents i:a,...]

For every listed node of the standard tree (60 first iterations + 250 cut-phase iterations):
  base    the tree's own bound, and g at its final Y for the transpositions that move a fixed
          location (L) or a fixed facility (F), and the 3-cycles through them.
For a node that stays open ("branched"), each arm is ONE more solve of the same budget from
the same parent state, with replacement data:
  L1, F1  the single most violated cut of that side, mu = gap / (2 g)   (half a Polyak step)
  Lk, Fk  every violated transposition of that side, mu_k = gap g_k / (2 sum g+^2)
  C1      "cheap": g from the node's first solve only (60 iterations, original data), the most
          violated cut of either side, then 60 + 190 iterations priced: 310 in all, as base.
  L2, F2  a second step from the better single-cut arm's final Y when it is still open:
          every violated cut of that side at the new Y, added with the same half Polyak rule.
The node holding the best-known permutation gets the same arms as a control (it must stay open
and its priced bound must stay <= opt): there the largest g cuts are used even if g <= 0.
Appends one JSON line per node to results/tai{N}b.jsonl; finished nodes are skipped.
"""
import json
import sys
import numpy as np
from swap import *

n = int(sys.argv[1])
mode = sys.argv[2]
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0
only = sys.argv[4].split(",") if len(sys.argv) > 4 else None
FIRST, CP = 60, 250
out_path = Path(__file__).parent / "results" / f"tai{n}b.jsonl"
out_path.parent.mkdir(exist_ok=True)
done = {json.loads(s)["node"] for s in open(out_path)} if out_path.exists() else set()
P = Probe(n)
pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
assert abs((P.D * P.F[np.ix_(pi, pi)]).sum() - P.opt) < 1e-6
rng = np.random.default_rng(n)


def moved(p):
    return [int(x) for x in np.nonzero(p != np.arange(n))[0]]


def half_polyak(g, gap):
    gp = np.maximum(g, 0)
    return gap * gp / (2 * (gp ** 2).sum())


def arm(fixes, side, perms, mu, first=FIRST, cp=CP):
    r = P.solve(fixes, first, cp, data=priced(P, side, perms, mu))
    D, F = priced(P, side, perms, mu)
    return r, {"side": side, "cuts": [moved(p) for p, m in zip(perms, mu) if m > 0],
               "mu": [float(m) for m in mu if m > 0], "best": r["best"], "fathomed": r["fathomed"],
               "iters": r["first_iters"] + r["cut_iters"], "cpu": r["cpu"],
               "opt_priced": float((D * F[np.ix_(pi, pi)]).sum())}


def study(fixes):
    node = ",".join(f"{i}:{a}" for i, a in fixes)
    if node in done:
        return
    onpath = all(pi[i] == a for i, a in fixes)
    base = P.solve(fixes, FIRST, CP)
    rec = {"node": node, "depth": len(fixes), "onpath": bool(onpath), "first": base["first"], "best": base["best"],
           "fathomed": base["fathomed"], "iters": base["first_iters"] + base["cut_iters"], "cpu": base["cpu"],
           "cutoff": P.cutoff, "primal": primal(P, base)}
    rows, cols = [i for i, _ in fixes], [a for _, a in fixes]
    fam = {0: perms_through(n, rows), 1: perms_through(n, cols)}
    fam3 = {0: perms_through(n, rows, True)[len(fam[0]):], 1: perms_through(n, cols, True)[len(fam[1]):]}
    g = {s: violations(P, base, s, fam[s]) for s in (0, 1)}
    g3 = {s: violations(P, base, s, fam3[s]) for s in (0, 1)}
    gap = P.cutoff - base["best"]
    for s, name in ((0, "L"), (1, "F")):
        rec[f"g{name}"] = {"n": len(g[s]), "violated": int((g[s] > 0).sum()), "max": float(g[s].max()),
                           "top": moved(fam[s][int(g[s].argmax())]), "sumpos": float(np.maximum(g[s], 0).sum()),
                           "violated3": int((g3[s] > 0).sum()), "max3": float(g3[s].max()), "n3": len(g3[s]),
                           "top3": [int(x) for x in fam3[s][int(g3[s].argmax())]]}
    arms = {}
    if not base["fathomed"]:
        last = {}
        for s, name in ((0, "L"), (1, "F")):
            k = int(g[s].argmax())
            if g[s][k] > 0 or onpath:
                # the control: on the optimal node take the top cut at the multiplier of a violation of gap / 4
                mu = gap / (2 * g[s][k]) if g[s][k] > 0 else 2.0
                last[s], arms[name + "1"] = arm(fixes, s, [fam[s][k]], [mu])
            if (g[s] > 0).sum() >= 2:
                _, arms[name + "k"] = arm(fixes, s, fam[s], half_polyak(g[s], gap))
        # cheap separation: the first solve only
        sep = P.solve(fixes, FIRST, 0)
        if not sep["fathomed"]:
            gs = {s: violations(P, sep, s, fam[s]) for s in (0, 1)}
            s = max((0, 1), key=lambda t: gs[t].max())
            k = int(gs[s].argmax())
            rec["sep"] = {"first": sep["best"], "side": s, "top": moved(fam[s][k]), "g": float(gs[s][k])}
            if gs[s][k] > 0:
                _, arms["C1"] = arm(fixes, s, [fam[s][k]], [(P.cutoff - sep["best"]) / (2 * gs[s][k])], FIRST, CP - FIRST)
                arms["C1"]["iters"] += FIRST
        # a second step on the better side
        open1 = {s: last[s] for s in last if not last[s]["fathomed"]}
        if open1 and len(open1) == len(last) and not onpath:
            s = max(open1, key=lambda t: open1[t]["best"])
            name = "LF"[s]
            mu = np.zeros(len(fam[s]))
            mu[int(g[s].argmax())] = arms[name + "1"]["mu"][0]
            g2 = violations(P, open1[s], s, fam[s])
            if g2.max() > 0:
                mu += half_polyak(g2, P.cutoff - open1[s]["best"])
                _, arms[name + "2"] = arm(fixes, s, fam[s], mu)
    rec["arms"] = arms
    with open(out_path, "a") as f:
        f.write(json.dumps(rec) + "\n")
    done.add(node)
    s = f"{node:14s} {'ON ' if onpath else '   '}{'D' if base['fathomed'] else 'B'} gap {gap/1e6:7.3f}M " \
        f"gL {rec['gL']['max']/1e6:7.3f}M ({rec['gL']['violated']}) gF {rec['gF']['max']/1e6:7.3f}M ({rec['gF']['violated']})"
    for k, a in arms.items():
        s += f" | {k} {(a['best']-base['best'])/1e6:+.3f}M{'*' if a['fathomed'] else ''}"
    print(s, flush=True)


trace = [line.split() for line in open(WORK / f"n{n}/d1.node")]
opened = [t for t in trace if t[7] == "B"]
if mode == "depth1":
    for t in opened:
        study([tuple(map(int, t[2].split(":")))])
else:
    for t in opened:
        if only and t[2] not in only:
            continue
        i, a = map(int, t[2].split(":"))
        line, idx = t[9][0], int(t[9][1:])
        kids = [(idx, b) for b in range(n) if b != a] if line == "r" else [(j, idx) for j in range(n) if j != i]
        if limit and len(kids) > limit:
            keep = set(map(tuple, rng.permutation(kids)[:limit].tolist()))
            keep |= {k for k in kids if pi[k[0]] == k[1] and pi[i] == a}
            kids = [k for k in kids if k in keep]
        for kid in kids:
            study([(i, a), kid])
P.close()
