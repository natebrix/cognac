"""2-exchange neighbours of the best-known permutation (pure data, no solve).

The permutation "best known with the contents of locations r and s exchanged" lies in the
depth-one node r:pi*(s). A bound can fathom that node only by exceeding a value that close to
the optimum; the interchange cut (r s) excludes that permutation by itself once r is fixed.
Prints how many such neighbours lie within given fractions of the optimum, and for one row
(the depth-one branching row) the excess of each child's neighbour.
usage: neighbors.py PROBLEM [ROW]
"""
import sys
import numpy as np
from qaplib import read, sym, cost, REPO

name = sys.argv[1]
D, F, opt = read(name)
n = len(D)
pi = np.array(open(REPO / "QAPSOLN" / f"{name}.sln").read().split()[2:], dtype=int) - 1
assert cost(D, F, pi) == opt
ex = np.full((n, n), np.inf)
for r in range(n):
    for s in range(r):
        q = pi.copy()
        q[r], q[s] = pi[s], pi[r]
        ex[r, s] = ex[s, r] = cost(D, F, q) - opt
pairs = ex[np.tril_indices(n, -1)]
print(f"{name}: best known {opt}; {len(pairs)} exchanges; smallest excess {pairs.min():.0f} ({100*pairs.min()/opt:.4f}%)")
for frac in (0.0005, 0.001, 0.002, 0.005, 0.01, 0.02):
    print(f"  within {100*frac:.2f}% of the optimum: {int((pairs < frac*opt).sum())} exchanges, "
          f"touching {int((ex < frac*opt).any(1).sum())} of {n} locations")
if len(sys.argv) > 2:
    r = int(sys.argv[2])
    e = np.sort(ex[r][np.isfinite(ex[r])]) / opt * 100
    print(f"  row {r}: excess of its {n-1} children's neighbours, % of optimum: min {e[0]:.3f}, "
          f"quartiles {e[len(e)//4]:.2f} / {e[len(e)//2]:.2f} / {e[3*len(e)//4]:.2f}; "
          f"below 0.5%: {int((e < 0.5).sum())}, below 2%: {int((e < 2).sum())}")
