"""Combinatorial only: how many children of a branching line hold a permutation within G of
the best known value (a witness; such a child can never be fathomed at that node, whatever the
bound)? For each facility j: single-location children (j at location i) and cluster children
(j somewhere in cluster c). Witness: the best known permutation with j exchanged into the
target location, then pairwise-exchange descent that keeps j in the target (cell or cluster).
An upper bound on each child's optimum, so the counts are lower bounds on the survivors.

  python3 children80.py tai80b 2.0 [frac=0.09] [descent=1]"""
import sys
import numpy as np
import mlib

name, G = sys.argv[1], float(sys.argv[2])
frac = float(sys.argv[3]) if len(sys.argv) > 3 else 0.1
A, B = mlib.read_instance(name)
opt, p = mlib.read_solution(name)
n = len(A)
cl = mlib.clusters(A, frac)
lab = np.empty(n, int)
for c, rows in enumerate(cl):
    lab[rows] = c
gap = G / 100 * opt
loc = np.argsort(p)
As = A + A.T


def swap_delta(p, i, k):
    """Cost change of exchanging the facilities at locations i and k (A symmetric, O(n))."""
    a, b = p[i], p[k]
    d = 0.0
    idx = np.ones(n, bool)
    idx[[i, k]] = False
    q = p[idx]
    d += ((A[i, idx] - A[k, idx]) * (B[b, q] - B[a, q])).sum() + ((A[idx, i] - A[idx, k]) * (B[q, b] - B[q, a])).sum()
    d += (A[i, k] - A[k, i]) * (B[b, a] - B[a, b])
    return d


def descend(p, frozen_ok):
    """First-improvement pairwise exchanges allowed by frozen_ok(i, k, p)."""
    p = p.copy()
    v = mlib.objective(A, B, p)
    improved = True
    while improved:
        improved = False
        for i in range(n):
            for k in range(i + 1, n):
                if frozen_ok(i, k, p):
                    d = swap_delta(p, i, k)
                    if d < -1e-6:
                        p[i], p[k] = p[k], p[i]
                        v += d
                        improved = True
    return v, p


assert abs(swap_delta(p, 0, 5) - (mlib.objective(A, B, np.array([p[5] if t == 0 else p[0] if t == 5 else p[t] for t in range(n)])) - opt)) < 1e-3
F = B.sum(0) + B.sum(1)
order = np.argsort(-F)
print(f"{name}: clusters {[len(c) for c in cl]}, G = {G}% = {gap:.0f}")
cell_w = np.full((n, n), np.inf)       # [facility, location]: witness value minus best known
for j in range(n):
    for i in range(n):
        cell_w[j, i] = 0.0 if i == loc[j] else swap_delta(p, loc[j], i)
clus_raw = np.array([[cell_w[j, rows].min() for rows in cl] for j in range(n)])
cells_in = (cell_w < gap).sum(1)
clus_in = (clus_raw < gap).sum(1)
print(f"by one exchange (no descent): cells within G per facility: mean {cells_in.mean():.1f} "
      f"(min {cells_in.min()}, max {cells_in.max()}) of {n}; clusters within G: mean {clus_in.mean():.2f} of {len(cl)}")
print(f"  within G/2: cells {(cell_w < gap / 2).sum(1).mean():.1f}, clusters {(clus_raw < gap / 2).sum(1).mean():.2f};"
      f"  within G/4: cells {(cell_w < gap / 4).sum(1).mean():.1f}, clusters {(clus_raw < gap / 4).sum(1).mean():.2f}")
for label, js in (("10 heaviest facilities", order[:10]), ("10 lightest", order[-10:])):
    print(f"  {label}: cells within G {cells_in[js].mean():.1f}, clusters within G {clus_in[js].mean():.2f}")
# the same by location (a row line): facilities that can sit at location i within G
rows_in = (cell_w < gap).sum(0)
print(f"  by location: facilities within G per location: mean {rows_in.mean():.1f} (min {rows_in.min()}, max {rows_in.max()})")
if name == "tai80b":
    print(f"  location 6 (the run's depth-1 row; 70 of 80 children branched by bound): {rows_in[6]} facilities within G by one exchange")
if len(sys.argv) > 4 and sys.argv[4] == "1":
    # with descent, for the heaviest facilities: clusters as children
    for j in order[:12]:
        vals = []
        for c, rows in enumerate(cl):
            if c == lab[loc[j]]:
                vals.append(0.0)
                continue
            i = rows[int(np.argmin(cell_w[j, rows]))]
            q = p.copy()
            q[loc[j]], q[i] = p[i], j
            inside = set(rows)

            def ok(a, b, q):
                # facility j stays inside the target cluster
                if q[a] == j:
                    return b in inside
                if q[b] == j:
                    return a in inside
                return True
            v, _ = descend(q, ok)
            vals.append(v - opt)
        print(f"  facility {j} (flow rank {list(order).index(j) + 1}, home cluster {lab[loc[j]]}): cluster children, witness excess / G:",
              " ".join(f"{v / gap:.2f}" for v in vals), f"-> {sum(v < gap for v in vals)} of {len(cl)} within G")
