"""The standard tree's nodes with disaggregated interchange rows (disagg.py), at equal budgets.

usage: tree2.py N depth1 | depth2 PARENT[,PARENT...] [LIMIT]
Each node: the tree's own solve (60 + 250 from the parent's state). A node that stays open gets
up to STEPS priced solves of the same budget: a Polyak step on the violated rows of every fixed
assignment, quartered from the best point when the certified value falls; when none fathoms, the
best multipliers once more with 60 + 750. The node holding the best-known permutation is the
control: same rule at 1/16 and 1/4 of the Polyak step, asserted to stay open with lb' <= opt.
Also records the aggregated swap cuts' violations (tree.py's families) at the same Y.
Appends to results/tree2_tai{N}b.jsonl; finished nodes are skipped.
"""
import json
import sys
import numpy as np
from swap import *
from disagg import rows, values, lifted

n, mode = int(sys.argv[1]), sys.argv[2]
STEPS, LONG = 4, 750
out_path = Path(__file__).parent / "results" / f"tree2_tai{n}b.jsonl"
done = {json.loads(s)["node"] for s in open(out_path)} if out_path.exists() else set()
P = Probe(n, "swap_probe_l")
pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
rng = np.random.default_rng(n)


def study(fixes):
    node = ",".join(f"{i}:{a}" for i, a in fixes)
    if node in done:
        return
    onpath = bool(all(pi[i] == a for i, a in fixes))
    base = P.solve(fixes, 60, 250, ydump=True)
    gap = P.cutoff - base["best"]
    rec = {"node": node, "depth": len(fixes), "onpath": onpath, "first": base["first"], "best": base["best"],
           "fathomed": base["fathomed"], "iters": base["first_iters"] + base["cut_iters"], "cpu": base["cpu"],
           "cutoff": P.cutoff, "evals": []}
    line = f"{node:14s} {'ON ' if onpath else '   '}{'D' if base['fathomed'] else 'B'} gap {gap/1e6:7.3f}M"
    for side, name in ((0, "L"), (1, "F")):
        g = violations(P, base, side, perms_through(n, [f[side] for f in fixes]))
        rec["g" + name] = {"violated": int((g > 0).sum()), "max": float(g.max())}
        line += f" | {name} {int((g > 0).sum())} max {g.max()/1e6:+.3f}M"
    if not base["fathomed"]:
        fam = rows(P, fixes)
        v = values(base["Y"], fam)
        rec["rows"] = {"n": int(v.size), "violated": int((v > 0).sum()), "max": float(v.max()),
                       "sumpos": float(np.maximum(v, 0).sum())}
        line += f" | rows {int((v > 0).sum())}/{v.size} max {v.max()/1e6:+.3f}M"
        cur, cur_mu, scale = base, np.zeros_like(v), (1 / 16 if onpath else 1.0)
        best_mu = None
        for k in range(2 if onpath else STEPS):
            if cur["fathomed"]:
                break
            v = values(cur["Y"], fam)
            d = np.where((v > 0) | (cur_mu > 0), v, 0.0)
            if not (d > 0).any():
                break
            mu = np.maximum(0, cur_mu + scale * (P.cutoff - cur["best"]) / (d ** 2).sum() * d)
            total, L = lifted(mu, fam)
            r = P.solve(fixes, 60, 250, ladd=(total, L), ydump=True)
            rec["evals"].append({"best": r["best"], "fathomed": r["fathomed"], "iters": r["first_iters"] + r["cut_iters"],
                                 "priced": int((mu > 0).sum()), "scale": scale, "cpu": r["cpu"]})
            if onpath:
                assert not r["fathomed"] and r["best"] <= P.opt + 1e-6, "the optimal node was cut off"
                scale *= 4
            elif r["best"] > cur["best"]:
                cur, cur_mu, best_mu = r, mu.copy(), mu.copy()
            else:
                scale /= 4
        if rec["evals"]:
            b = max(rec["evals"], key=lambda e: e["best"])
            line += f" -> {(b['best']-base['best'])/1e6:+.3f}M ({100*(b['best']-base['best'])/gap:.0f}%)" \
                    f"{' FATHOMED at ' + str(b['iters']) if b['fathomed'] else ''} [{len(rec['evals'])} solves]"
            if not onpath and not b["fathomed"] and best_mu is not None:
                total, L = lifted(best_mu, fam)
                r = P.solve(fixes, 60, LONG, ladd=(total, L))
                rec["long"] = {"best": r["best"], "fathomed": r["fathomed"], "iters": r["first_iters"] + r["cut_iters"],
                               "cpu": r["cpu"]}
                line += f" long {'FATHOMED at ' + str(rec['long']['iters']) if r['fathomed'] else format((r['best']-P.cutoff)/1e6, '+.3f') + 'M'}"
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
