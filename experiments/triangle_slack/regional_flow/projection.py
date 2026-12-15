"""What can the conditional flow cut add after all regional triangles?

See projection.md for the lift of the rational witness and the LP dual check.
Use Python 3 with NumPy and SciPy. Assertions are part of the verification.
"""
from fractions import Fraction
from itertools import combinations
from math import ceil
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.optimize import linprog

ROOT = Path(__file__).resolve().parents[3]
N, K, KEY = 80, 6, 49
BEST, EXCL = 185318, 199859
T = [7, 42, 49, 59, 63, 79]


def inputs():
    n, *raw = map(int, (ROOT / "qaplib/tai80b.dat").read_text().split())
    assert n == N and len(raw) == 2*n*n
    b = np.array(raw[n*n:], dtype=np.int64).reshape(n, n)
    flow = b + b.T
    assert not np.diag(flow).any()
    assert flow[np.ix_(T, sorted(set(range(n)) - set(T)))].sum() == BEST
    return flow


def witness():
    # Six types of nonzero facility rows. This point was found by solving
    # the triangle LP restricted to 14 high-marginal facilities.
    groups = [[0, 37], [7, 42, 63, 79], [19, 33], [29, 45], [51, 58, 67], [59]]
    gram = np.array([[3, 0, 1, 2, 1, 3], [0, 6, 1, 2, 0, 6], [1, 1, 2, 0, 0, 2],
                     [2, 2, 0, 4, 0, 4], [1, 0, 0, 0, 1, 1], [3, 6, 2, 4, 1, 9]])
    # Integer Schur complements, with a positive scalar factor at each step.
    a = gram.astype(object)
    rank = 0
    while a.any():
        assert a[0, 0] > 0
        a = a[0, 0]*a[1:, 1:] - np.outer(a[1:, 0], a[0, 1:])
        rank += 1
    assert rank == 4
    m = np.zeros((N, N), dtype=np.int64)
    for i, g in enumerate(groups):
        for j, h in enumerate(groups):
            m[np.ix_(g, h)] = gram[i, j]
    assert np.array_equal(m, m.T) and m[KEY, KEY] == 0
    return m, 9


def rows(indices, coeff, size):
    # Each array is the variable index in one position of every row.
    ii = np.array(indices)
    rr = np.broadcast_to(np.arange(ii.shape[1]), ii.shape)
    val = np.broadcast_to(np.array(coeff)[:, None], ii.shape)
    return sparse.csr_matrix((val.ravel(), (rr.ravel(), ii.ravel())), (ii.shape[1], size))


def polytope(n, k):
    # Variables x are the upper triangle of M. z is its diagonal.
    t = np.triu_indices(n)
    size = len(t[0])
    idx = np.empty((n, n), dtype=int)
    idx[t] = idx[t[::-1]] = np.arange(size)
    z = np.diag(idx)
    eq = sparse.vstack([rows([*idx, z], [1]*n+[-k], size),
                        rows(z[:, None], [1]*n, size)], format="csr")
    rhs = np.r_[np.zeros(n, int), k]
    p, q = np.triu_indices(n, 1)
    pq = idx[p, q]
    mc = sparse.vstack([rows([pq, z[p]], [1, -1], size), rows([pq, z[q]], [1, -1], size),
                        rows([z[p], z[q], pq], [1, 1, -1], size)], format="csr")
    bmc = np.r_[np.zeros(2*len(p), int), np.ones(len(p), int)]
    # Exactly cp_cut_terms, types 0,1,2,3 in latest/dnncut.C.
    i, j, l = np.array(list(combinations(range(n), 3))).T
    def apex(a, b, c):
        return rows([idx[a,b], idx[a,c], idx[b,c], z[a]], [1, 1, -1, -1], size)
    total = rows([z[i], z[j], z[l], idx[i,j], idx[i,l], idx[j,l]], [1]*3+[-1]*3, size)
    tri = sparse.vstack([apex(i,j,l), apex(j,i,l), apex(l,i,j), total], format="csr")
    btri = np.r_[np.zeros(3*len(i), int), np.ones(len(i), int)]
    return t, eq, rhs, mc, bmc, tri, btri


def dual_lower(cost, sol, eq, rhs, a, b):
    # Quantize floating multipliers. Recompute the entire dual bound using
    # Python integers, paying for residuals by minimizing over the unit box.
    scale = 10**10
    residual = [int(c)*scale for c in cost]
    lower = 0
    for mat, bounds, dual, ineq in [(eq, rhs, sol.eqlin.marginals, False),
                                     (a, b, sol.ineqlin.marginals, True)]:
        for i in np.flatnonzero(dual):
            v = round(float(dual[i])*scale)
            if ineq:
                v = min(0, v)
            lower += v*int(bounds[i])
            for t in range(mat.indptr[i], mat.indptr[i+1]):
                residual[mat.indices[t]] -= v*int(mat.data[t])
    return Fraction(lower + sum(min(0, v) for v in residual), scale)


def solve(cost, model, tilt):
    _, eq, rhs, a, b, tri, btri = model
    n0 = len(b)
    for step in range(40):
        sol = linprog(cost + tilt, A_ub=a, b_ub=b, A_eq=eq, b_eq=rhs, bounds=(0,1))
        if not sol.success:
            raise RuntimeError(sol.message)
        violated = np.flatnonzero(tri @ sol.x - btri > 1e-7)
        if step == 0 or not len(violated):
            lower = dual_lower(cost, sol, eq, rhs, a, b)
            print(f"  {len(b)-n0:5d} triangle rows used   exact dual LB {lower} ({float(lower):.9f})")
        if not len(violated):
            return lower
        a = sparse.vstack([a, tri[violated]], format="csr")
        b = np.r_[b, btri[violated]]
    raise RuntimeError("triangle separation did not finish")


def main():
    if not __debug__:
        raise SystemExit("Run without -O so that exact checks are enabled")
    flow = inputs()
    model = polytope(N, K)
    t, eq, rhs, mc, bmc, tri, btri = model
    cost = -2*flow
    np.fill_diagonal(cost, flow.sum(axis=1))
    plain = cost[t]
    cost[KEY, KEY] += EXCL - BEST
    cond = cost[t]
    m, den = witness()
    x = m[t]
    assert np.all((0 <= x) & (x <= den))
    assert np.array_equal(eq @ x, den*rhs)
    assert (mc @ x <= den*bmc).all() and (tri @ x <= den*btri).all()
    h = Fraction(int(cond @ x), den)
    assert h < EXCL
    print(f"tai80b   {len(x)} variables   {len(btri)} triangles checked")
    print(f"Rank 4 witness   z49 = 0   F = {h}   violation = {EXCL-h} ({float(EXCL-h):.9f})")

    # Tilt toward competitors to leave strict reduced costs at T, then
    # evaluate the dual on the original, untilted objective.
    ref = np.zeros((N, N), int)
    ref[np.ix_(T,T)] = 1
    print("F")
    base = solve(plain, model, 2*ref[t]-1)
    print("F + 14541 z49")
    lb = solve(cond, model, 0)
    assert base == BEST and lb <= h
    print(f"Max violation between {EXCL-h} and {EXCL-lb} flow units")
    print(f"At weight 301, objective gain at most {ceil(301*(EXCL-lb))} on the full triangle relaxation")


if __name__ == "__main__":
    main()
