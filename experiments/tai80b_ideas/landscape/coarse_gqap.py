#!/usr/bin/env python3
"""Diagnostic: how well does a 7-cluster "generalised QAP" objective (flows times mean
inter-cluster distance, facilities assigned to clusters) predict the true excess of a
membership change? Uses the 2,607 single swaps (NAME.atoms: best cost found per swap).

  coarse_gqap.py NAME WORKDIR
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import load, cost

name, W = sys.argv[1:3]
n, A, B = load(name)
p = np.loadtxt(f"{W}/{name}.ref", dtype=int)
cl = np.loadtxt(f"{W}/{name}.cl", dtype=int)
K = cl.max() + 1
ref = cost(A, B, p)
fcl = cl[np.argsort(p)]
D = np.zeros((K, K))
for c in range(K):
    for d in range(K):
        i, j = np.where(cl == c)[0], np.where(cl == d)[0]
        M = A[np.ix_(i, j)].astype(float)
        D[c, d] = M.sum() / (len(i) * len(j) - (len(i) if c == d else 0))  # off-diagonal mean inside a cluster


def coarse(f):
    return float((B * D[np.ix_(f, f)]).sum() - sum(B[a, a] * D[f[a], f[a]] for a in range(n)))


base = coarse(fcl)
print(f"{name}: coarse objective at the reference membership {base:,.0f} against the true cost {ref:,} (ratio {base / ref:.4f})")
at = np.loadtxt(f"{W}/{name}.atoms", dtype=np.int64)
ce = []
for x, y, e in at:
    f = fcl.copy(); f[x], f[y] = fcl[y], fcl[x]
    ce.append(coarse(f) - base)
ce = np.array(ce); te = at[:, 2].astype(float)
print(f"  {len(at)} single swaps: correlation of coarse excess with true excess {np.corrcoef(ce, te)[0, 1]:.3f}; "
      f"coarse excess negative on {int((ce < 0).sum())} swaps (the true excess is always positive)")
err = ce - te
print(f"  coarse minus true: mean {err.mean():,.0f}, sd {err.std():,.0f}, min {err.min():,.0f}, max {err.max():,.0f}")
for g in (0.0025, 0.005, 0.01, 0.020105):
    G = g * ref
    t, c = te <= G, ce <= G
    print(f"  within {100 * g:.2f}%: true {int(t.sum())}, coarse {int(c.sum())}, both {int((t & c).sum())}")
