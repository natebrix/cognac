"""Subgradient ascent on the multipliers of one side's relabeling cuts at one node.

usage: ascent.py N FIXES SIDE STEPS [CP [family]]
  SIDE 0 locations, 1 facilities. family: "fixed" (transpositions moving a fixed index,
  default), "fixed3" (those and the 3-cycles through a fixed index).
Every evaluation is one node solve of 60 + CP iterations from the parent's state (CP default 250),
so each priced value is at the base solve's budget. Step: mu <- max(0, mu + t g) on the cuts with
g > 0 or mu > 0, t = (cutoff - lb(mu)) / |g|^2 (Polyak, target the cutoff); when a step lowers the
certified value the step is halved from the best point instead. Prints every evaluation.
Appends a JSON line to results/ascent.jsonl.
"""
import json
import sys
import numpy as np
from swap import *

n = int(sys.argv[1])
fixes = [tuple(map(int, x.split(":"))) for x in sys.argv[2].split(",")]
side, steps = int(sys.argv[3]), int(sys.argv[4])
cp = int(sys.argv[5]) if len(sys.argv) > 5 else 250
family = sys.argv[6] if len(sys.argv) > 6 else "fixed"
P = Probe(n)
pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
onpath = all(pi[i] == a for i, a in fixes)
fixed = [f[side] for f in fixes]
perms = perms_through(n, fixed, family == "fixed3")


def moved(p):
    return [int(x) for x in np.nonzero(p != np.arange(n))[0]]


base = P.solve(fixes, 60, cp)
gap = P.cutoff - base["best"]
print(f"tai{n}b {sys.argv[2]} side {side} onpath {onpath}: base {base['best']:.0f} gap {gap/1e6:.3f}M "
      f"fathomed {base['fathomed']} iters {base['first_iters']+base['cut_iters']}", flush=True)
rec = {"instance": f"tai{n}b", "node": sys.argv[2], "side": side, "cp": cp, "family": family, "onpath": bool(onpath),
       "base": base["best"], "base_fathomed": base["fathomed"], "cutoff": P.cutoff, "evals": []}
mu = np.zeros(len(perms))
cur, cur_mu = base, mu.copy()          # the point the next step starts from (best so far)
scale = 1.0
for k in range(steps):
    if cur["fathomed"]:
        break
    g = violations(P, cur, side, perms)
    d = np.where((g > 0) | (cur_mu > 0), g, 0.0)
    if not (d > 0).any():
        print("  no violated cut at the current point")
        break
    t = scale * (P.cutoff - cur["best"]) / (d ** 2).sum()
    mu = np.maximum(0, cur_mu + t * d)
    D, F = priced(P, side, perms, mu)
    r = P.solve(fixes, 60, cp, data=(D, F))
    priced_opt = float((D * F[np.ix_(pi, pi)]).sum())
    act = sorted(((float(m), moved(p)) for p, m in zip(perms, mu) if m > 0), reverse=True)
    print(f"  step {k+1}: violated {int((g > 0).sum())} max g {g.max()/1e6:.3f}M | {len(act)} priced, top "
          f"{[(round(m, 2), c) for m, c in act[:4]]} | lb' {r['best']:.0f} gain {(r['best']-base['best'])/1e6:+.3f}M "
          f"= {100*(r['best']-base['best'])/gap:.0f}% of gap{' FATHOMED' if r['fathomed'] else ''} "
          f"iters {r['first_iters']+r['cut_iters']} | f'(pi*)-opt {priced_opt-P.opt:.0f}", flush=True)
    rec["evals"].append({"mu": act, "best": r["best"], "fathomed": r["fathomed"],
                         "iters": r["first_iters"] + r["cut_iters"], "cpu": r["cpu"], "maxg": float(g.max())})
    if onpath:
        assert not r["fathomed"] and r["best"] <= P.opt + 1e-6, "an optimal node was cut off"
    if r["best"] > cur["best"]:
        cur, cur_mu, scale = r, mu.copy(), 1.0
    else:
        scale /= 2
rec["best"] = max([base["best"]] + [e["best"] for e in rec["evals"]])
rec["fathomed"] = int(any(e["fathomed"] for e in rec["evals"]))
with open(Path(__file__).parent / "results" / "ascent.jsonl", "a") as f:
    f.write(json.dumps(rec) + "\n")
P.close()
