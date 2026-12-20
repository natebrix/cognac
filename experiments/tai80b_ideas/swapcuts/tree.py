"""Questions 2-4 on the nodes of the standard tree: violations, then priced bounds.

usage: tree.py N depth1 | depth2 PARENT[,PARENT...] [LIMIT]
Every node gets the tree's own solve (60 + 250 iterations from its parent's state). A node that
stays open ("branched") gets, per side with a violated cut among the transpositions that move a
fixed index, up to STEPS = 3 priced solves of the same budget (swap.ascend; the facility side
starts at a quarter step), and when none fathoms, the best multipliers once more with 60 + 750. The node holding the best-known permutation is the control: it gets
the most-violated (least-satisfied) cut of each side at the multipliers other nodes used, and
its priced bound is asserted <= opt.
Appends JSON lines to results/tree_tai{N}b.jsonl; nodes already there are skipped.
"""
import json
import sys
import numpy as np
from swap import *

n, mode = int(sys.argv[1]), sys.argv[2]
STEPS = 3
LONG = 750
out_path = Path(__file__).parent / "results" / f"tree_tai{n}b.jsonl"
out_path.parent.mkdir(exist_ok=True)
done = {json.loads(s)["node"] for s in open(out_path)} if out_path.exists() else set()
P = Probe(n)
pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
rng = np.random.default_rng(n)
CONTROL = {0: [2.0, 20.0], 1: [0.25, 1.0]}


def study(fixes):
    node = ",".join(f"{i}:{a}" for i, a in fixes)
    if node in done:
        return
    onpath = bool(all(pi[i] == a for i, a in fixes))
    base = P.solve(fixes, 60, 250)
    gap = P.cutoff - base["best"]
    rec = {"node": node, "depth": len(fixes), "onpath": onpath, "first": base["first"], "best": base["best"],
           "fathomed": base["fathomed"], "iters": base["first_iters"] + base["cut_iters"], "cpu": base["cpu"],
           "cutoff": P.cutoff, "primal": primal(P, base), "sides": {}}
    line = f"{node:14s} {'ON ' if onpath else '   '}{'D' if base['fathomed'] else 'B'} gap {gap/1e6:7.3f}M"
    for side, name in ((0, "L"), (1, "F")):
        fixed = [f[side] for f in fixes]
        perms = perms_through(n, fixed)
        g = violations(P, base, side, perms)
        cyc = perms_through(n, fixed, True)[len(perms):]
        g3 = violations(P, base, side, cyc)
        order = np.argsort(-g)
        s = {"n": len(g), "violated": int((g > 0).sum()), "max": float(g.max()),
             "top": [(moved(perms[k]), float(g[k])) for k in order[:3]],
             "violated3": int((g3 > 0).sum()), "max3": float(g3.max()), "evals": []}
        line += f" | {name} {s['violated']}/{len(g)} max {g.max()/1e6:+.3f}M"
        if not base["fathomed"]:
            if onpath:
                for mu in CONTROL[side]:
                    D, F = priced(P, side, [perms[order[0]]], [mu])
                    r = P.solve(fixes, 60, 250, data=(D, F), moments=False)
                    assert not r["fathomed"] and r["best"] <= P.opt + 1e-6, "the optimal node was cut off"
                    s["evals"].append({"mu": [(mu, moved(perms[order[0]]))], "best": r["best"], "fathomed": 0,
                                       "iters": r["first_iters"] + r["cut_iters"], "cpu": r["cpu"]})
            elif g.max() > 0:
                s["evals"] = ascend(P, fixes, side, perms, base, STEPS, scale=1.0 if side == 0 else 0.25)
            if s["evals"]:
                b = max(s["evals"], key=lambda e: e["best"])
                if not onpath and not b["fathomed"] and b["best"] > base["best"]:
                    # the best multipliers once more with LONG cut-phase iterations (stops when it fathoms)
                    mu = dict((tuple(c), m) for m, c in b["mu"])
                    r = P.solve(fixes, 60, LONG, data=priced(P, side, perms, [mu.get(tuple(moved(p)), 0.0) for p in perms]),
                                moments=False)
                    s["long"] = {"best": r["best"], "fathomed": r["fathomed"], "iters": r["first_iters"] + r["cut_iters"],
                                 "cpu": r["cpu"]}
                    line += f" long {'FATHOMED at ' + str(s['long']['iters']) if r['fathomed'] else format((r['best']-P.cutoff)/1e6, '+.3f') + 'M'}"
                line += f" -> {(b['best']-base['best'])/1e6:+.3f}M ({100*(b['best']-base['best'])/gap:.0f}%)" \
                        f"{' FATHOMED at ' + str(b['iters']) if b['fathomed'] else ''} [{len(s['evals'])} solves]"
        rec["sides"][name] = s
    with open(out_path, "a") as f:
        f.write(json.dumps(rec) + "\n")
    done.add(node)
    print(line, flush=True)


trace = [t.split() for t in open(WORK / f"n{n}/d1.node")]
opened = [t for t in trace if t[7] == "B"]
if mode == "depth1":
    for t in opened:
        study([tuple(map(int, t[2].split(":")))])
else:
    parents = sys.argv[3].split(",")
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    for t in opened:
        if t[2] not in parents:
            continue
        i, a = map(int, t[2].split(":"))
        kind, idx = t[9][0], int(t[9][1:])
        kids = [(idx, b) for b in range(n) if b != a] if kind == "r" else [(j, idx) for j in range(n) if j != i]
        if limit and len(kids) > limit:
            keep = set(map(tuple, rng.permutation(kids)[:limit].tolist()))
            keep |= {k for k in kids if pi[k[0]] == k[1] and pi[i] == a}
            kids = [k for k in kids if k in keep]
        for kid in kids:
            study([(i, a), kid])
P.close()
