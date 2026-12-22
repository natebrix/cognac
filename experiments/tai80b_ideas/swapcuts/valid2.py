"""Validity checks for the disaggregated rows on real nodes (certified values against facts).

usage: valid2.py N FIXES SCALE [MU]
  A node off the optimal path: one Polyak step (times SCALE) on its violated rows, the priced
  certified bound lb', then a 2-exchange local search (15 starts) for the minimum of the priced objective
      f'(pi) = f(pi) + sum_s mu[s, pi(s)] (f(pi) - f(pi with locations r, s exchanged))
  inside the node: it must never fall below lb'.
  The node holding the best-known permutation: every violated row at the uniform multiplier MU
  (default 0.4, the size that fathoms its siblings); f'(pi*) <= opt and lb' <= opt are asserted.
"""
import sys
import numpy as np
from swap import *
from disagg import rows, values, lifted

n = int(sys.argv[1])
fixes = [tuple(map(int, x.split(":"))) for x in sys.argv[2].split(",")]
scale = float(sys.argv[3])
P = Probe(n, "swap_probe_l")
rng = np.random.default_rng(3)
pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
onpath = all(pi[i] == a for i, a in fixes)
p = dict(fixes)
fr = [i for i in range(n) if i not in p]
fc = [a for a in range(n) if a not in p.values()]
col = {a: k for k, a in enumerate(fc)}
fam = rows(P, fixes)
base = P.solve(fixes, 60, 250, ydump=True)
v = values(base["Y"], fam)
if onpath:
    mu = np.where(v > 0, float(sys.argv[4]) if len(sys.argv) > 4 else 0.4, 0.0)
else:
    d = np.maximum(v, 0)
    mu = scale * (P.cutoff - base["best"]) / (d ** 2).sum() * d


def plain(q):
    return float((P.D * P.F[np.ix_(q, q)]).sum())


def priced_value(q):
    f = plain(q)
    out = f
    for t, (r, a) in enumerate(fixes):
        for si, s in enumerate(fr):
            m = mu[t, si, col[q[s]]]
            if m > 0:
                z = q.copy()
                z[r], z[s] = q[s], q[r]
                out += m * (f - plain(z))
    return out


total, L = lifted(mu, fam)
res = P.solve(fixes, 60, 250, ladd=(total, L))
print(f"tai{n}b {sys.argv[2]} onpath {onpath}: base {base['best']:.0f}, {int((mu > 0).sum())} rows priced (max mu {mu.max():.3g}), "
      f"lb' {res['best']:.0f} fathomed {res['fathomed']} cutoff {P.cutoff}", flush=True)
if onpath:
    fp = priced_value(pi)
    print(f"  f'(pi*) - opt = {fp - P.opt:.1f}; lb' - opt = {res['best'] - P.opt:.1f}")
    assert fp <= P.opt + 1e-6 and res["best"] <= P.opt + 1e-6 and not res["fathomed"]
else:
    # consistency of the lifted term with the direct formula on a random point of the node
    q = np.empty(n, dtype=int)
    for i, a in fixes:
        q[i] = a
    q[fr] = rng.permutation(fc)
    x = np.zeros(len(fr) * len(fc) + 1)
    x[0] = 1
    for i, loc in enumerate(fr):
        x[1 + i * len(fc) + col[q[loc]]] = 1
    assert abs((plain(q) + x @ L @ x) - priced_value(q)) < 1e-6 * abs(plain(q)), "lifted term differs from the formula"
    best = np.inf
    starts = [None] * 15
    for _ in starts:
        q[fr] = rng.permutation(fc)
        val = priced_value(q)
        improved = True
        while improved:
            improved = False
            for x1 in range(len(fr)):
                for y1 in range(x1 + 1, len(fr)):
                    i, j = fr[x1], fr[y1]
                    q[i], q[j] = q[j], q[i]
                    w = priced_value(q)
                    if w < val - 1e-6:
                        val, improved = w, True
                    else:
                        q[i], q[j] = q[j], q[i]
        best = min(best, val)
    print(f"  local-search minimum of the priced objective in the node: {best:.0f}  (>= lb': {best >= res['best']}; "
          f"above the cutoff: {best > P.cutoff})")
    assert best >= res["best"]
P.close()
