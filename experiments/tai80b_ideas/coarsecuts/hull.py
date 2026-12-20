"""All coarse inequalities at once: is the root Y's coarse moment matrix a mixture of real cluster assignments?

  python3 -I hull.py NAME WARM_DIR_OR_TOKEN --K 3[,4..] [--bound LB] [--fw 300] [--out DIR]

For the K single-linkage clusters of the locations, x[a,k] = 1 when facility a sits in cluster k.
Every inequality that depends on a permutation only through cluster membership and is linear in Y
(crossing flows, coarse QAPs with any Delta, triangles and hypermetrics on any union of clusters,
3-facility consistency, ...) is valid exactly when it holds on H_K = conv{x x'}. So if the coarse
moments v of Y lie in H_K no such inequality is violated at Y, whatever its coefficients.

1. v is cleaned: projected on the linear identities of H_K (the ADMM iterate satisfies them to 1e-5).
2. Fully corrective Frank-Wolfe gives an explicit mixture sum_t lam_t x_t x_t' and its distance to v.
   The distance is attained (rigorous as "v is within d of H_K"); "outside" verdicts rest on a
   heuristic oracle.
3. Each x_t is completed to a permutation by local search inside the clusters. The mixture's mean
   cost against <L,Y> and the optimum says where the bound's gap lives: the same coarse moments, but
   real placements inside the clusters.
4. theta: the smallest mix (1-theta) v + theta v_int that reaches H_K, v_int the coarse moments of
   near-optimal permutations. A relaxation with EVERY valid K-cluster inequality added still contains
   (1-theta) Y + theta Y_int, so it can gain at most theta (cost_int - <L,Y>) over this iterate.
"""
import argparse
import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coarse  # noqa: E402
from analyze import lifted_objective, say  # noqa: E402


def identities(n, K, sizes):
    """Sparse E with E vec(u) = E vec(x x') for every assignment x: the linear identities used for cleaning."""
    from scipy.sparse import coo_matrix
    N = n*K
    rows, cols, vals = [], [], []
    r = 0

    def idx(a, k, b, l):
        return (a*K + k)*N + (b*K + l)

    ak = np.arange(n)[:, None]*K + np.arange(K)[None, :]          # (a,k) -> index
    # I1: gangster, same facility in two clusters
    for a in range(n):
        for k in range(K):
            for l in range(K):
                if k != l:
                    rows.append(r); cols.append(idx(a, k, a, l)); vals.append(1.0); r += 1
    # I2: sum_l u[(a,k),(b,l)] = u[(a,k),(a,k)] for b != a, and its transpose
    A_, B_, K_ = np.meshgrid(np.arange(n), np.arange(n), np.arange(K), indexing="ij")
    m = A_ != B_
    a_, b_, k_ = A_[m], B_[m], K_[m]
    cnt = len(a_)
    for tr in (0, 1):
        base = r + np.arange(cnt)
        for l in range(K):
            c = (a_*K + k_)*N + (b_*K + l) if not tr else (b_*K + l)*N + (a_*K + k_)
            rows.extend(base.tolist()); cols.extend(c.tolist()); vals.extend([1.0]*cnt)
        rows.extend(base.tolist()); cols.extend(((a_*K + k_)*N + (a_*K + k_)).tolist()); vals.extend([-1.0]*cnt)
        r += cnt
    # I3: sum_{b != a} u[(a,k),(b,l)] = (s_l - [k=l]) u[(a,k),(a,k)], and its transpose
    for tr in (0, 1):
        for a in range(n):
            for k in range(K):
                for l in range(K):
                    for b in range(n):
                        if b != a:
                            rows.append(r); cols.append(idx(a, k, b, l) if not tr else idx(b, l, a, k)); vals.append(1.0)
                    rows.append(r); cols.append(idx(a, k, a, k)); vals.append(-(sizes[l] - (k == l))); r += 1
    # I4: each facility in one cluster, each cluster full
    for a in range(n):
        for k in range(K):
            rows.append(r); cols.append(idx(a, k, a, k)); vals.append(1.0)
        r += 1
    for k in range(K):
        for a in range(n):
            rows.append(r); cols.append(idx(a, k, a, k)); vals.append(1.0)
        r += 1
    return coo_matrix((vals, (rows, cols)), shape=(r, N*N)).tocsr()


def clean(Mv, feasible, E):
    """Orthogonal projection of Mv on {u : E u = E feasible}."""
    from scipy.sparse.linalg import lsqr
    w = (Mv - feasible).reshape(-1)
    y = lsqr(E.T, w, atol=1e-12, btol=1e-12, iter_lim=5000)[0]
    u = Mv.reshape(-1) - E.T @ y
    u = u.reshape(Mv.shape)
    return (u + u.T)/2


def simplex_qp(Q, b, lam, sweeps=200):
    """min 1/2 lam'Q lam - b'lam on the simplex by pairwise Frank-Wolfe with exact steps (warm start lam)."""
    g = Q @ lam - b
    T = len(lam)
    for it in range(sweeps*T):
        s = int(np.argmin(g))
        act = np.where(lam > 0)[0]
        a_ = int(act[np.argmax(g[act])])
        gap = g[a_] - g[s]
        if gap <= 1e-13*max(1.0, abs(g[s])):
            break
        cur = Q[a_, a_] + Q[s, s] - 2*Q[a_, s]
        step = lam[a_] if cur <= 0 else min(lam[a_], gap/cur)
        lam[s] += step; lam[a_] -= step
        if lam[a_] < 1e-15:
            lam[a_] = 0.0
        g += step*(Q[:, s] - Q[:, a_])
        if it % 2000 == 1999:
            g = Q @ lam - b
    return lam


def fw(Mv, n, K, sizes, rng, iters, seeds, tmax=600.0, tol=0.0):
    """Fully corrective Frank-Wolfe on 1/2 ||P - Mv||^2 over conv{x x'}. Returns dist, margin, cols, lam."""
    cols, keys = [], set()
    for c in seeds:
        x = coarse.onehot(np.asarray(c), K).reshape(-1)
        if x.tobytes() not in keys:
            keys.add(x.tobytes()); cols.append(x)
    t0 = time.time()
    r = np.arange(n)
    lam = np.ones(len(cols))/len(cols)
    d2 = gap = np.inf
    for it in range(iters):
        X = np.array(cols).T
        Q = (X.T @ X)**2
        bq = np.einsum("it,ij,jt->t", X, Mv, X)
        lam = simplex_qp(Q, bq, lam)
        keep = lam > 0
        if not keep.all() and it % 10 == 9:
            for c, k in zip(cols, keep):
                if not k: keys.discard(c.tobytes())
            cols = [c for c, k in zip(cols, keep) if k]; lam = lam[keep]; X = X[:, keep]
        P = (X*lam) @ X.T
        D = P - Mv
        d2 = float((D*D).sum())
        if np.sqrt(d2) <= tol:
            return np.sqrt(d2), 0.0, cols, lam
        G = D.reshape(n, K, n, K).copy()
        lin = np.einsum("akak->ak", G).copy()
        G[r, :, r, :] = 0
        bestv, bestc = np.inf, None
        starts = [np.argmax(X[:, np.argmax(lam)].reshape(n, K), 1), np.argmax(X[:, rng.integers(X.shape[1])].reshape(n, K), 1), None]
        for c0 in starts:
            v, c = coarse.local_search(G, sizes, rng, c0=c0, lin=lin, kicks=6)
            if v < bestv:
                bestv, bestc = v, c
        gap = float((D*P).sum()) - bestv
        x = coarse.onehot(bestc, K).reshape(-1)
        if gap < 1e-10 or gap < 2e-3*d2 or time.time() - t0 > tmax or x.tobytes() in keys:
            break
        keys.add(x.tobytes()); cols.append(x); lam = np.append(lam, 0.0)
    return np.sqrt(d2), d2 - gap, cols, lam


def complete(A, B, labloc, c, p0, rng, kicks=12):
    """A good permutation whose facility-to-cluster map is c: swaps of locations inside one cluster only.

    labloc[i] the cluster of location i; p0 a start permutation (p[i] = facility at i) matched to c
    greedily; returns (cost, p).
    """
    n = len(A)
    p = -np.ones(n, dtype=int)
    used = np.zeros(n, bool)
    for i in range(n):                              # keep p0 where it agrees with c
        f = p0[i]
        if c[f] == labloc[i]:
            p[i] = f; used[f] = True
    for k in range(labloc.max() + 1):
        slots = [i for i in range(n) if labloc[i] == k and p[i] < 0]
        fac = [f for f in range(n) if c[f] == k and not used[f]]
        assert len(slots) == len(fac), (k, len(slots), len(fac))
        for i, f in zip(slots, rng.permutation(fac)):
            p[i] = f
    same = labloc[:, None] == labloc[None, :]

    def descend(p):
        while True:
            Bp = B[np.ix_(p, p)]
            # delta of swapping the facilities at locations i and j (general asymmetric formula)
            S = A @ Bp.T + A.T @ Bp                   # S[i,j] = sum_k A[i,k]Bp[j,k] + A[k,i]Bp[k,j]
            dg = np.diag(S)
            d = S + S.T - dg[:, None] - dg[None, :] + (A + A.T)*(Bp + Bp.T)   # zero diagonals assumed
            d = np.where(same, d, 0.0)
            np.fill_diagonal(d, 0.0)
            i = np.argmin(d)
            if d.flat[i] > -1e-6:
                return p
            a, b = divmod(i, n)
            q = p.copy(); q[a], q[b] = q[b], q[a]
            # exact check guards the closed form
            if coarse.cost(A, B, q) >= coarse.cost(A, B, p) - 1e-9:
                return p
            p = q

    best = descend(p); bc = coarse.cost(A, B, best)
    for _ in range(kicks):
        q = best.copy()
        pairs = np.argwhere(np.triu(same, 1))
        for t in rng.choice(len(pairs), size=min(3, len(pairs)), replace=False):
            i, j = pairs[t]; q[i], q[j] = q[j], q[i]
        q = descend(q); qc = coarse.cost(A, B, q)
        if qc < bc:
            best, bc = q, qc
    return bc, best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("state")
    ap.add_argument("--K", default="3")
    ap.add_argument("--bound", type=float, default=0.0)
    ap.add_argument("--fw", type=int, default=300)
    ap.add_argument("--tmax", type=float, default=600.0)
    ap.add_argument("--thetas", default="0.02,0.05,0.1,0.2,0.4")
    ap.add_argument("--near", type=int, default=60, help="near-optimal permutations in the interior point")
    a = ap.parse_args()
    rng = np.random.default_rng(7)
    A, B, p, opt = coarse.instance(a.name)
    n = len(A)
    tok = Path(a.state)
    if tok.is_dir():
        tok = coarse.root_token(tok)
    Y, _ = coarse.read_token(tok, y_only=True)
    fY = lifted_objective(A, B, Y, n)
    lb = a.bound or fY
    q = np.empty(n, dtype=int); q[p] = np.arange(n)
    say(f"# {a.name}  <L,Y> {fY:.0f}  certified bound {lb:.0f}  optimum {opt:.0f}  gap {opt-lb:.0f} ({100*(opt-lb)/opt:.3f}%)")
    for K in [int(k) for k in a.K.split(",")]:
        lab, _ = coarse.clusters(A, K=K)
        sizes = np.bincount(lab)
        _, _, M = coarse.moments(Y, n, lab)
        Mv = M.transpose(1, 0, 3, 2).reshape(n*K, n*K)
        copt = lab[q]
        xo = coarse.onehot(copt, K).reshape(-1)
        t0 = time.time()
        E = identities(n, K, sizes)
        v = clean(Mv, np.outer(xo, xo), E)
        say(f"\n===== K = {K} sizes {sizes.tolist()}: cleaning moved the moments by {np.linalg.norm(v-Mv):.5f} "
            f"(Frobenius; ||v|| {np.linalg.norm(v):.2f}), residual of the identities {np.abs(E @ v.reshape(-1) - E @ np.outer(xo, xo).reshape(-1)).max():.1e}, "
            f"most negative entry {v.min():.1e}  [{time.time()-t0:.0f}s]")
        t0 = time.time()
        d, margin, cols, lam = fw(v, n, K, sizes, rng, a.fw, [copt], tmax=a.tmax)
        say(f"[hull] distance to H_K {d:.5f} (per-entry rms {d/(n*K):.1e}); heuristic separation margin {margin:+.2e}; "
            f"{len(cols)} assignments in the mixture, largest weight {lam.max():.3f}, weight of the optimum's assignment "
            f"{sum(l for c, l in zip(cols, lam) if np.array_equal(c, xo)):.3f}  [{time.time()-t0:.0f}s]")
        # completions: the mixture as real permutations
        t0 = time.time()
        costs = []
        order = np.argsort(-lam)
        covered = 0.0
        for t in order:
            if covered > 0.98 and len(costs) >= 5:
                break
            c = np.argmax(cols[t].reshape(n, K), 1)
            cc, _ = complete(A, B, lab, c, p, rng)
            costs.append((lam[t], cc)); covered += lam[t]
        wsum = sum(w for w, _ in costs)
        mean = sum(w*c for w, c in costs)/wsum
        below = sum(w for w, c in costs if c <= opt + 0.5)/wsum
        say(f"[placement] the mixture completed to permutations ({len(costs)} assignments, weight {wsum:.3f}): mean cost {mean:.0f} "
            f"= optimum {mean-opt:+.0f} ({100*(mean-opt)/opt:+.3f}%); min {min(c for _, c in costs):.0f}; weight at the optimum's cost {below:.3f}. "
            f"<L,Y> is {mean-fY:.0f} below that mean ({100*(mean-fY)/opt:.3f}% of the optimum)  [{time.time()-t0:.0f}s]")
        # theta: mix towards near-optimal permutations
        if d > 0 and a.thetas:
            near = [p]
            cs = [opt]
            for _ in range(a.near):
                qq = p.copy()
                for _ in range(rng.integers(1, 4)):
                    i, j = rng.choice(n, 2, replace=False); qq[i], qq[j] = qq[j], qq[i]
                cq, qq = complete(A, B, np.zeros(n, dtype=int), np.zeros(n, dtype=int), qq, rng, kicks=0)
                near.append(qq); cs.append(cq)
            vint = np.zeros_like(v)
            for qq in near:
                inv = np.empty(n, dtype=int); inv[qq] = np.arange(n)
                x = coarse.onehot(lab[inv], K).reshape(-1)
                vint += np.outer(x, x)/len(near)
            cint = float(np.mean(cs))
            say(f"[theta] interior point: {len(near)} near-optimal permutations, mean cost {cint:.0f} (optimum {100*(cint-opt)/opt:+.3f}%)")
            seeds = [np.argmax(c.reshape(n, K), 1) for c in cols]
            for th in [float(t) for t in a.thetas.split(",")]:
                t0 = time.time()
                dm, mg, cm, _ = fw((1 - th)*v + th*vint, n, K, sizes, rng, a.fw, seeds, tmax=a.tmax/3)
                say(f"    theta {th:.2f}: distance {dm:.5f} ({dm/d:.2f} of theta=0; no-violation line {(1-th):.2f}); "
                    f"gain cap theta x (cost_int - <L,Y>) = {th*(cint-fY):.0f} ({100*th*(cint-fY)/(opt-lb):.0f}% of the gap)  [{time.time()-t0:.0f}s]")


if __name__ == "__main__":
    main()
