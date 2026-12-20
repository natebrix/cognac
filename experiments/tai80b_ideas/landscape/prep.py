#!/usr/bin/env python3
"""Prepare an instance for land.cpp: reference permutation, location clusters.

  prep.py NAME OUTDIR [K]

Reads qaplib/NAME.dat and QAPSOLN/NAME.sln. The first matrix A is the distance
matrix (rows = locations), the second B the flows. cost(p) = sum A[i,j] B[p[i],p[j]],
p[i] = facility at location i (0-based). Writes OUTDIR/NAME.ref (permutation) and
OUTDIR/NAME.cl (cluster index per location). Clusters are single-linkage components
of A; with no K the cut is at the largest ratio between consecutive merge heights
(among cuts leaving 3 to 12 clusters).
"""
import sys, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def load(name):
    t = open(f"{ROOT}/qaplib/{name}.dat").read().split()
    n = int(t[0])
    v = np.array(t[1:1 + 2 * n * n], dtype=np.int64)
    return n, v[:n * n].reshape(n, n), v[n * n:].reshape(n, n)


def load_sln(name):
    t = open(f"{ROOT}/QAPSOLN/{name}.sln").read().replace(",", " ").split()
    n, val = int(t[0]), int(t[1])
    return val, np.array(t[2:2 + n], dtype=int) - 1


def cost(A, B, p):
    return int((A * B[np.ix_(p, p)]).sum())


def single_linkage(A, K=None):
    """Kruskal on the symmetrised distances; returns labels, merge heights."""
    n = len(A)
    D = np.maximum(A, A.T)
    edges = sorted((D[i, j], i, j) for i in range(n) for j in range(i + 1, n))
    par = list(range(n))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    merges = []  # (height, i, j) of the n-1 merges
    for h, i, j in edges:
        a, b = find(i), find(j)
        if a != b:
            par[a] = b
            merges.append((h, i, j))
    hs = [m[0] for m in merges]
    if K is None:
        best = None
        for k in range(3, 13):  # k clusters: stop before the last k-1 merges
            lo, hi = hs[n - k - 1], hs[n - k]
            r = hi / max(lo, 1)
            if best is None or r > best[0]:
                best = (r, k)
        K = best[1]
    par = list(range(n))
    for h, i, j in merges[:n - K]:
        par[find(i)] = find(j)
    roots = {}
    lab = []
    for i in range(n):
        lab.append(roots.setdefault(find(i), len(roots)))
    return np.array(lab), hs, K


if __name__ == "__main__":
    name, out = sys.argv[1], sys.argv[2]
    K = int(sys.argv[3]) if len(sys.argv) > 3 else None
    n, A, B = load(name)
    val, p = load_sln(name)
    c = cost(A, B, p)
    if c != val:
        q = np.argsort(p)
        c2 = cost(A, B, q)
        assert c2 == val, (c, c2, val)
        p = q
        print("sln is facility->location; inverted")
    print(f"{name}: n={n} reference cost {cost(A, B, p)} (sln {val}); A symmetric {bool((A == A.T).all())}, B symmetric {bool((B == B.T).all())}")
    lab, hs, K = single_linkage(A, K)
    print("last merge heights:", hs[-14:])
    D = np.maximum(A, A.T)
    for k in range(K):
        m = np.where(lab == k)[0]
        diam = D[np.ix_(m, m)].max()
        others = np.where(lab != k)[0]
        sep = D[np.ix_(m, others)].min()
        print(f"  cluster {k}: size {len(m)} diameter {diam} nearest outside {sep} locations {m.tolist()}")
    pc = lab
    inter = sum(int(A[i, j] * B[p[i], p[j]]) for i in range(n) for j in range(n) if pc[i] != pc[j])
    print(f"  inter-cluster share of the reference cost: {inter / c:.4f}")
    np.savetxt(f"{out}/{name}.ref", p[None], fmt="%d")
    np.savetxt(f"{out}/{name}.cl", lab[None], fmt="%d")
