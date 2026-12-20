"""Validity checks of priced bounds on real nodes (certified values against known facts).

1. The node holding the best-known optimum must never be fathomed: its priced bound is
   <= f'(pi*) <= opt for every relabeling and every mu >= 0 (random ones here).
2. At a node that the priced bound fathoms, a 2-exchange local search for the minimum of the
   priced objective f' inside the node must never go below the certified value.
"""
import sys
import numpy as np
from swap import *

n = int(sys.argv[1])
P = Probe(n)
rng = np.random.default_rng(1)
pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
assert abs((P.D * P.F[np.ix_(pi, pi)]).sum() - P.opt) < 1e-6


def val(D, F, p):
    return float((D * F[np.ix_(p, p)]).sum())


def local(D, F, fixed, starts=30):
    """Best 2-exchange local minimum of (D, F) with the locations in `fixed` held."""
    free = [i for i in range(n) if i not in fixed]
    used = set(fixed.values())
    best = np.inf
    for _ in range(starts):
        p = np.empty(n, dtype=int)
        for i, a in fixed.items():
            p[i] = a
        p[free] = rng.permutation([a for a in range(n) if a not in used])
        v = val(D, F, p)
        improved = True
        while improved:
            improved = False
            for x in range(len(free)):
                for y in range(x + 1, len(free)):
                    i, j = free[x], free[y]
                    p[i], p[j] = p[j], p[i]
                    w = val(D, F, p)
                    if w < v - 1e-6:
                        v, improved = w, True
                    else:
                        p[i], p[j] = p[j], p[i]
        best = min(best, v)
    return best


on = [(int(sys.argv[2]), int(pi[int(sys.argv[2])]))]
print("on-path node", on, "opt", P.opt)
worst = -np.inf
for trial in range(int(sys.argv[3])):
    side = trial % 2
    fixed = [on[0][side]]
    perms = perms_through(n, fixed)
    k = rng.choice(len(perms), size=rng.integers(1, 4), replace=False)
    mu = rng.choice([0.5, 1, 2, 4], size=len(k))
    D, F = priced(P, side, [perms[x] for x in k], mu)
    assert val(D, F, pi) <= P.opt + 1e-6
    r = P.solve(on, cp=250, data=(D, F), moments=False)
    worst = max(worst, r["best"] - P.opt)
    print(f"  side {side} cuts {[[int(z) for z in np.nonzero(perms[x] != np.arange(n))[0]] for x in k]} mu {mu} "
          f"f'(pi*)-opt {val(D, F, pi)-P.opt:.0f} lb'-opt {r['best']-P.opt:.0f} fathomed {r['fathomed']}", flush=True)
    assert not r["fathomed"] and r["best"] <= val(D, F, pi) + 1e-6
print("largest lb' - opt on the optimal node:", worst)
for spec in sys.argv[4:]:
    fx, side, a, b, mu = spec.split("/")
    fix = [tuple(map(int, x.split(":"))) for x in fx.split(",")]
    D, F = priced(P, int(side), [transposition(n, int(a), int(b))], [float(mu)])
    r = P.solve(fix, cp=250, data=(D, F), moments=False)
    ub = local(D, F, dict(fix))
    ub0 = local(P.D, P.F, dict(fix))
    print(f"node {fx} side {side} ({a} {b}) mu {mu}: certified lb' {r['best']:.0f} fathomed {r['fathomed']}; "
          f"local-search min f' in node {ub:.0f} (>= lb': {ub >= r['best']}), min f in node {ub0:.0f}, cutoff {P.cutoff}")
P.close()
