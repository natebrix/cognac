#!/usr/bin/env python3
"""Item 4: with the reference membership fixed, is the rest a linear assignment problem?

  linear.py NAME WORKDIR

First-order model: L[a,i] = sum_b B[a,b] * mean_j A[i,j] + B[b,a] * mean_j A[j,i], j over the
locations of b's reference cluster (other than i). It is E[cost | a at i] up to a constant when the
others are placed uniformly at random inside their clusters: it uses the memberships of the others
only. One LAP per cluster minimises the model. Compare with the reference arrangement.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import load, cost


def lap(C):
    """Hungarian algorithm (minimise), square matrix. Returns col assigned to each row."""
    n = len(C)
    INF = float("inf")
    u = [0.0] * (n + 1); v = [0.0] * (n + 1); p = [0] * (n + 1); way = [0] * (n + 1)
    for i in range(1, n + 1):
        p[0] = i; j0 = 0
        minv = [INF] * (n + 1); used = [False] * (n + 1)
        while True:
            used[j0] = True; i0 = p[j0]; delta = INF; j1 = 0
            for j in range(1, n + 1):
                if not used[j]:
                    cur = C[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]: minv[j] = cur; way[j] = j0
                    if minv[j] < delta: delta = minv[j]; j1 = j
            for j in range(n + 1):
                if used[j]: u[p[j]] += delta; v[j] -= delta
                else: minv[j] -= delta
            j0 = j1
            if p[j0] == 0: break
        while True:
            j1 = way[j0]; p[j0] = p[j1]; j0 = j1
            if j0 == 0: break
    ans = [0] * n
    for j in range(1, n + 1): ans[p[j] - 1] = j - 1
    return ans


def main():
    name, W = sys.argv[1], sys.argv[2]
    n, A, B = load(name)
    p = np.loadtxt(f"{W}/{name}.ref", dtype=int)
    cl = np.loadtxt(f"{W}/{name}.cl", dtype=int)
    K = cl.max() + 1
    mem = [np.where(cl == k)[0] for k in range(K)]
    pos = np.argsort(p)
    fcl = cl[pos]                       # cluster of each facility
    ref = cost(A, B, p)
    # mean distance from location i to the other locations of cluster k
    Aout = np.zeros((n, K)); Ain = np.zeros((K, n))
    for i in range(n):
        for k in range(K):
            m = mem[k][mem[k] != i]
            if len(m):
                Aout[i, k] = A[i, m].mean(); Ain[k, i] = A[m, i].mean()
    # L[a,i]
    L = np.zeros((n, n))
    for a in range(n):
        others = np.arange(n) != a
        for k in range(K):
            sel = others & (fcl == k)
            L[a] += B[a, sel].sum() * Aout[:, k] + B[sel, a].sum() * Ain[k, :]

    def model(q):  # first-order prediction up to a constant
        return sum(L[q[i], i] for i in range(n))

    rng = np.random.default_rng(1)

    def shuffled():
        q = p.copy()
        for m in mem:
            q[m] = q[rng.permutation(m)]
        return q
    xs, ys = [], []
    for _ in range(4000):
        q = shuffled(); xs.append(model(q)); ys.append(cost(A, B, q))
    xs, ys = np.array(xs), np.array(ys)
    r = np.corrcoef(xs, ys)[0, 1]
    slope = np.polyfit(xs, ys, 1)[0]
    resid = ys - (xs - xs.mean() + ys.mean())  # slope fixed at 1
    print(f"{name}: reference {ref}; random within-cluster arrangements: mean excess {ys.mean() - ref:.0f} ({100 * (ys.mean() - ref) / ref:.2f}%), sd {ys.std():.0f}")
    print(f"  first-order model vs true cost over 4000 random arrangements: R^2 {r * r:.4f}, fitted slope {slope:.3f}, residual sd at slope 1 {resid.std():.0f}")
    # the LAPs
    q = p.copy()
    for m in mem:
        facs = p[m]
        C = [[L[a, i] for i in m] for a in facs]
        col = lap(C)
        for t, a in enumerate(facs):
            q[m[col[t]]] = a
    cq = cost(A, B, q)
    same = int((q == p).sum())
    print(f"  7 LAPs on the first-order model: true cost {cq}, excess {cq - ref} ({100 * (cq - ref) / ref:.4f}%), {same}/{n} locations agree with the reference")
    print(f"  model value of the reference minus model optimum: {model(p) - model(q):.0f}")

    # linearise at the current point and re-solve (each cluster's LAP given the others' actual places)
    def relinearise(q):
        for it in range(50):
            changed = False
            for m in mem:
                facs = q[m]
                out = np.setdiff1d(np.arange(n), m)
                # exact cost of facility a at location i against everything outside the cluster
                C = np.array([[(A[i, out] * B[a, q[out]]).sum() + (A[out, i] * B[q[out], a]).sum() for i in m] for a in facs], dtype=float)
                # plus first-order treatment of the cluster's own facilities
                for t, a in enumerate(facs):
                    ob = np.array([b for b in facs if b != a])
                    for s, i in enumerate(m):
                        C[t, s] += B[a, ob].sum() * Aout[i, cl[i]] + B[ob, a].sum() * Ain[cl[i], i]
                col = lap(C.tolist())
                new = q.copy()
                for t, a in enumerate(facs):
                    new[m[col[t]]] = a
                if cost(A, B, new) < cost(A, B, q):
                    q = new; changed = True
            if not changed:
                break
        return q
    q2 = relinearise(q.copy())
    c2 = cost(A, B, q2)
    print(f"  then block-coordinate LAPs (exact against other clusters, first-order inside): cost {c2}, excess {c2 - ref} ({100 * (c2 - ref) / ref:.4f}%), {int((q2 == p).sum())}/{n} agree")
    hits = 0; exs = []
    for _ in range(20):
        q3 = relinearise(shuffled()); e = cost(A, B, q3) - ref; exs.append(e); hits += e == 0
    print(f"  block-coordinate LAPs from 20 random within-cluster arrangements: {hits} reach the reference, excess median {int(np.median(exs))}, max {max(exs)}")
    # Decomposition: cost = intra-cluster part (7 small QAPs) + inter-cluster part. Is the inter part linear?
    samecl = cl[:, None] == cl[None, :]
    Ai, Ax = A * samecl, A * ~samecl
    Lx = np.zeros((n, n))   # first-order model of the inter-cluster part alone
    for a in range(n):
        for k in range(K):
            sel = fcl == k
            if k != fcl[a]:
                Lx[a] += B[a, sel].sum() * Aout[:, k] + B[sel, a].sum() * Ain[k, :]
    tot, intra, inter, mx = [], [], [], []
    for _ in range(4000):
        q = shuffled(); Bq = B[np.ix_(q, q)]
        ci, cx = int((Ai * Bq).sum()), int((Ax * Bq).sum())
        tot.append(ci + cx); intra.append(ci); inter.append(cx); mx.append(sum(Lx[q[i], i] for i in range(n)))
    tot, intra, inter, mx = map(np.array, (tot, intra, inter, mx))
    res = inter - mx; res = res - res.mean()
    print(f"  over 4000 random arrangements: sd total {tot.std():.0f}, sd intra-cluster part {intra.std():.0f}, sd inter-cluster part {inter.std():.0f}")
    print(f"  inter-cluster part vs its first-order model: R^2 {np.corrcoef(mx, inter)[0, 1] ** 2:.5f}, residual sd {res.std():.0f}, max |residual| {np.abs(res).max():.0f}")
    Bp = B[np.ix_(p, p)]
    r0 = int((Ax * Bp).sum()) - sum(Lx[p[i], i] for i in range(n)) - (inter - mx).mean()
    print(f"  the same residual at the reference arrangement: {r0:.0f}")

    # model 2: exact intra-cluster cost + linear inter-cluster cost; 2-swap descent inside clusters from the reference
    def m2(q):
        return int((Ai * B[np.ix_(q, q)]).sum()) + sum(Lx[q[i], i] for i in range(n))

    def descend2(q):
        cur = m2(q)
        while True:
            best = (0, None)
            for m in mem:
                for x in range(len(m)):
                    for y in range(x + 1, len(m)):
                        q[m[x]], q[m[y]] = q[m[y]], q[m[x]]
                        d = m2(q) - cur
                        q[m[x]], q[m[y]] = q[m[y]], q[m[x]]
                        if d < best[0] - 1e-6: best = (d, (m[x], m[y]))
            if best[1] is None: return q
            i, j = best[1]; q[i], q[j] = q[j], q[i]; cur += best[0]
    q4 = descend2(p.copy())
    print(f"  separable model (exact inside each cluster, linear between clusters), 2-swap descent from the reference: "
          f"{int((q4 != p).sum())} locations change, true excess {cost(A, B, q4) - ref}")
    exs = []
    for _ in range(3):
        q5 = descend2(shuffled()); exs.append(cost(A, B, q5) - ref)
    print(f"  the same descent from 3 random arrangements: true excess {exs}")
    # share of the reference cost inside clusters
    intra = sum(int(A[i, j] * B[p[i], p[j]]) for i in range(n) for j in range(n) if cl[i] == cl[j])
    print(f"  intra-cluster share of the reference cost {intra / ref:.4f}")


if __name__ == "__main__":
    main()
