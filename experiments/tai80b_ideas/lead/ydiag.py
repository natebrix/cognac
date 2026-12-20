"""Where does a root DNN iterate underpay? Read a saved 32-bit DNN state (no solver run).

    python3 -I ydiag.py INSTANCE.dat SOLUTION.sln WARM.dnn [--gap G]

Prints, for the saved Y of an unfixed root: the cluster membership it implies, its
objective by cluster pair against the reference permutation's, and the same by
flow size. Clusters come from single linkage on the first (distance) matrix, cut
at --gap (default: the largest jump in sorted merge distances).
These are diagnostics on one ADMM iterate. None of them is a bound.
"""
import argparse
from base64 import b64decode
from pathlib import Path
import numpy as np


def read_instance(path):
    t = Path(path).read_text().split()
    n = int(t[0])
    v = np.array(t[1:1+2*n*n], dtype=np.int64)
    return n, v[:n*n].reshape(n, n), v[n*n:].reshape(n, n)


def read_y(path, n):
    """Y (n^2+1 square, symmetric) from a dnn32 state: fp32 triu(Z) then triu(Y), latest/state.C."""
    raw = Path(path).read_bytes()
    head = raw[:96].split(b":", 4)
    if len(head) != 5 or head[0] != b"dnn32" or int(head[1]) != n or head[3] != b"1":
        raise ValueError("Expected a 32-bit DNN state containing Y")
    body = np.frombuffer(b64decode(raw[96-len(head[4]):].strip()), dtype="<f4")
    size = n*n + 1
    tri = size*(size+1)//2
    if body.size < 2*tri:
        raise ValueError("State too short")
    y = np.zeros((size, size))
    y[np.triu_indices(size)] = body[tri:2*tri]
    return y + np.triu(y, 1).T


def clusters(a, gap=None):
    """Single linkage on distances; components of the graph with edges <= threshold."""
    n = len(a)
    edges = sorted((a[i, j], i, j) for i in range(n) for j in range(i))
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    merges = []
    for d, i, j in edges:
        i, j = find(i), find(j)
        if i != j:
            parent[i] = j
            merges.append(d)
    if gap is None:
        jumps = np.diff(merges)
        tail = len(merges)//2  # ignore jumps among the tight merges
        k = tail + int(np.argmax(jumps[tail:]))
        gap = (merges[k] + merges[k+1]) / 2
    parent = list(range(n))
    for d, i, j in edges:
        if d <= gap:
            parent[find(i)] = find(j)
    roots = sorted({find(i) for i in range(n)}, key=lambda r: min(i for i in range(n) if find(i) == r))
    return [[i for i in range(n) if find(i) == r] for r in roots], gap


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("instance")
    p.add_argument("solution")
    p.add_argument("warm")
    p.add_argument("--gap", type=float)
    a = p.parse_args()
    n, A, B = read_instance(a.instance)
    perm = np.array(Path(a.solution).read_text().split()[2:2+n], dtype=int) - 1
    best = int((A * B[np.ix_(perm, perm)]).sum())
    cl, gap = clusters(A, a.gap)
    K = len(cl)
    of = np.empty(n, int)
    for k, m in enumerate(cl):
        of[m] = k
    print(f"{K} clusters at distance {gap:g}, sizes {[len(m) for m in cl]}; reference {best:,}")

    Y = read_y(a.warm, n)
    x = Y[0, 1:].reshape(n, n)            # x[i, a]: location i, facility a
    print(f"row sums {x.sum(1).min():.4f}..{x.sum(1).max():.4f}  column sums {x.sum(0).min():.4f}..{x.sum(0).max():.4f}")
    Yp = Y[1:, 1:].reshape(n, n, n, n)    # Yp[i, a, j, b]
    cost = np.einsum("ij,ab,iajb->", A, B, Yp, optimize=True)
    print(f"objective of the iterate {cost:,.0f}   reference minus iterate {best-cost:,.0f}")

    # membership: z[a, k] = sum over locations in cluster k
    z = np.stack([x[m].sum(0) for m in cl], 1)
    ref = of[np.argsort(perm)]            # ref[a]: reference cluster of facility a
    top = z.max(1)
    print(f"membership: mean largest share {top.mean():.3f}; facilities whose largest share is the reference "
          f"cluster {int((z.argmax(1) == ref).sum())}/{n}; mean share on the reference cluster {z[np.arange(n), ref].mean():.3f}")
    print("largest share, deciles", np.round(np.quantile(top, np.linspace(0, 1, 11)), 2))

    # objective by cluster pair: iterate vs reference
    M = np.einsum("ab,iajb->ij", B, Yp, optimize=True)   # expected flow from location i to j
    Mref = B[np.ix_(perm, perm)]
    print("cost by cluster pair, millions: reference / iterate (difference)")
    tot = 0
    for h in range(K):
        cells = []
        for g in range(h, K):
            blk = np.ix_(cl[h], cl[g])
            blt = np.ix_(cl[g], cl[h])
            r = (A[blk]*Mref[blk]).sum() + ((A[blt]*Mref[blt]).sum() if g != h else 0)
            y = (A[blk]*M[blk]).sum() + ((A[blt]*M[blt]).sum() if g != h else 0)
            tot += r - y
            cells.append(f"{r/1e6:7.1f}/{y/1e6:7.1f}({(r-y)/1e6:+6.1f})")
        print("  "*0 + " ".join([" "*23]*h + cells))
    intra_r = sum((A[np.ix_(m, m)]*Mref[np.ix_(m, m)]).sum() for m in cl)
    intra_y = sum((A[np.ix_(m, m)]*M[np.ix_(m, m)]).sum() for m in cl)
    print(f"within clusters: reference {intra_r/1e6:.1f}M, iterate {intra_y/1e6:.1f}M; "
          f"between: reference {(best-intra_r)/1e6:.1f}M, iterate {(cost-intra_y)/1e6:.1f}M")

    # coarse view: same-cluster probability and mean distance paid, by flow size
    W = B + B.T
    D = np.einsum("ij,iajb->ab", A, Yp, optimize=True)   # expected distance between a and b
    same = np.zeros((n, n))
    for m in cl:
        same += Yp[np.ix_(m, range(n), m, range(n))].sum((0, 2))
    Dref = A[np.ix_(np.argsort(perm), np.argsort(perm))]
    sref = (ref[:, None] == ref[None, :]).astype(float)
    iu = np.triu_indices(n, 1)
    w = W[iu]
    order = np.argsort(-w)
    print("pairs by flow (both directions): flow share, cost reference/iterate (M), same-cluster reference/iterate")
    nz = int((w > 0).sum())
    bounds = [b for b in (0, 25, 100, 300, 1000) if b < nz] + [nz]
    for lo, hi in zip(bounds, bounds[1:]):
        sel = order[lo:hi]
        ia, ib = iu[0][sel], iu[1][sel]
        cr = (W[ia, ib]*Dref[ia, ib]).sum()
        cy = (B[ia, ib]*D[ia, ib] + B[ib, ia]*D[ib, ia]).sum()
        print(f"  pairs {lo:4d}-{hi:4d}: flow {w[sel].sum()/w.sum():6.1%}  cost {cr/1e6:7.1f}/{cy/1e6:7.1f} ({(cr-cy)/1e6:+6.1f})"
              f"  same {sref[ia, ib].mean():.3f}/{same[ia, ib].mean():.3f}")


if __name__ == "__main__":
    main()
