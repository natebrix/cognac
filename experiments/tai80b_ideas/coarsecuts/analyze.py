"""Falsification tests for exact coarse (cluster-level) inequalities on a saved root Y.

  python3 -I analyze.py NAME WARM_DIR_OR_TOKEN [--K 3,4,...] [--regions FILE] [--bound LB] [--fast]

NAME is the QAPLIB name (tai30b ...). Reads only the stored iterate. Every number is a diagnostic
on that iterate; "min" values are heuristic (local search) unless marked exact, so a positive
slack against a heuristic minimum kills the cut (the true minimum is no larger), while a negative
slack is only a lead. The 3-facility test (e) is an exact LP: an infeasible triple is a valid cut.
"""
import argparse
import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coarse  # noqa: E402


def say(*a):
    print(*a, flush=True)


def lifted_objective(A, B, Y, n):
    T = Y[1:, 1:].reshape(n, n, n, n) if Y.ndim == 2 else Y
    return float(np.einsum("ij,iajb,ab->", A, T, B, optimize=True))


def residuals(Y, n, T):
    X0 = Y[0, 1:].reshape(n, n)
    Xd = np.diagonal(Y)[1:].reshape(n, n)
    # sum_b Y[ia,jb] = Y[ia,ia] for j != i (assignment identity in the lifted space)
    rs = T.sum(axis=3) - Xd[:, :, None]
    rs[np.arange(n), :, np.arange(n)] = 0
    return dict(row=np.abs(X0.sum(1) - 1).max(), col=np.abs(X0.sum(0) - 1).max(),
                diag=np.abs(X0 - Xd).max(), lift=np.abs(rs).max(), lift_rms=float(np.sqrt((rs**2).mean())),
                neg=float(Y.min()))


def region_moments(Y, n, S):
    T = Y[1:, 1:].reshape(n, n, n, n) if Y.ndim == 2 else Y
    e = np.zeros(n); e[np.asarray(S)] = 1
    M = np.tensordot(np.tensordot(e, T, axes=(0, 0)), e, axes=(1, 0))      # sum_{i,j in S} T[i,a,j,b]
    z = e @ np.einsum("iaia->ia", T)
    return z, M


def triangle_violation(z, M):
    """Largest violation of the four regional triangle types (dnncut.h) and the count above 1e-3."""
    n = len(z)
    Ms = (M + M.T)/2
    a = Ms[:, :, None] + Ms[:, None, :] - Ms[None, :, :] - z[:, None, None]   # apex i: W_ij + W_ik - W_jk - p_i
    s = z[:, None, None] + z[None, :, None] + z[None, None, :] - Ms[:, :, None] - Ms[:, None, :] - Ms[None, :, :] - 1
    i, j, k = np.ogrid[:n, :n, :n]
    distinct = (i != j) & (i != k) & (j != k)
    a = np.where(distinct, a, -1); s = np.where(distinct, s, -1)
    return max(a.max(), s.max()), int((a > 1e-3).sum()//2 + (s > 1e-3).sum()//6)


def hypermetric(z, M, rng, starts=300):
    """min over b in {-1,0,1}^n, integer k of (b.z-k)(b.z-k-1) with second moments M: valid >= 0.

    q(b) = b'Cov b - f(1-f), f = frac(b.z), Cov = M - zz' with diag z - z^2. Returns the most negative
    value by support size (3 = a triangle type up to sign patterns; larger = hypermetric / clique type).
    Moves stay among the facilities with 0.02 < z < 0.98 (when there are 6 or more): the others change
    neither f nor, at an exact point, the variance, and at an ADMM iterate (Cov not exactly PSD) a
    long tail of them only collects negative noise (tai35b: -0.25 on 35 facilities, 10 ambiguous).
    """
    n = len(z)
    Ms = (M + M.T)/2
    np.fill_diagonal(Ms, z)
    C = Ms - np.outer(z, z)

    def val(bq, s):
        f = s - np.floor(s)
        return bq - f*(1 - f)

    best = {}
    amb = np.where((z > 0.02) & (z < 0.98))[0]
    pool = amb if len(amb) >= 6 else np.arange(n)
    out = np.ones(n, dtype=bool); out[pool] = False
    for _ in range(starts):
        b = np.zeros(n)
        t = rng.choice(pool, size=min(len(pool), rng.integers(3, 7)), replace=False)
        b[t] = rng.choice([-1.0, 1.0], size=len(t))
        while True:
            Cb = C @ b; bq = b @ Cb; s = b @ z
            cur = val(bq, s)
            cand = []
            for d in (-1.0, 1.0):
                nb = b + d
                ok = np.abs(nb) <= 1
                q = val(bq + 2*d*Cb + np.diag(C), s + d*z)
                q[~ok | (out & (b == 0))] = np.inf
                cand.append(q)
            cand = np.array(cand)
            i = np.argmin(cand)
            if cand.flat[i] >= cur - 1e-12:
                break
            d, a = divmod(i, n)
            b[a] += (-1.0, 1.0)[d]
        size = int(np.abs(b).sum())
        if size >= 3 and cur < best.get(size, (-1e-5,))[0]:
            best[size] = (cur, b.copy())
    return best


_LP = {}


def triple_lp(P_ab, P_ac, P_bc):
    """min t: a joint law q[k,l,m] >= 0 whose three pair marginals are within t (Linf) of the given ones.

    Exact LP (HiGHS). t > 0 beyond the iterate's own inconsistency means no joint law exists: the dual
    ray is a valid cut on Y, with no combinatorial minimum to compute.
    """
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix, hstack, vstack
    K = P_ab.shape[0]
    nv = K**3
    if K not in _LP:
        idx = np.arange(nv).reshape(K, K, K)
        rows, cols = [], []
        r = 0
        for k in range(K):
            for l in range(K):
                for sel in (idx[k, l, :], idx[k, :, l], idx[:, k, l]):
                    rows.extend([r]*K); cols.extend(sel.tolist()); r += 1
        Aeq = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(r, nv)).tocsr()
        one = coo_matrix(np.ones((r, 1)))
        _LP[K] = vstack([hstack([Aeq, -one]), hstack([-Aeq, -one])]).tocsr()
    b = np.stack([P_ab, P_ac, P_bc], axis=2).reshape(-1)     # order (k,l,which) as the rows
    c = np.zeros(nv + 1); c[-1] = 1
    res = linprog(c, A_ub=_LP[K], b_ub=np.concatenate([b, -b]), bounds=(0, None), method="highs")
    return res.fun, res


_LP4 = {}


def quad_lp(M, f):
    """The same for four facilities f: min Linf misfit of a joint law q[k1..k4] to the six pair marginals M[:,a,:,b]."""
    from itertools import combinations
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix, hstack, vstack
    K = M.shape[0]
    nv = K**4
    pairs = list(combinations(range(4), 2))
    if K not in _LP4:
        idx = np.arange(nv).reshape(K, K, K, K)
        rows, cols = [], []
        r = 0
        for (x, y) in pairs:
            for k in range(K):
                for l in range(K):
                    sl = [slice(None)]*4; sl[x] = k; sl[y] = l
                    sel = idx[tuple(sl)].reshape(-1)
                    rows.extend([r]*len(sel)); cols.extend(sel.tolist()); r += 1
        Aeq = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(r, nv)).tocsr()
        one = coo_matrix(np.ones((r, 1)))
        _LP4[K] = vstack([hstack([Aeq, -one]), hstack([-Aeq, -one])]).tocsr()
    b = np.concatenate([M[:, f[x], :, f[y]].reshape(-1) for (x, y) in pairs])
    c = np.zeros(nv + 1); c[-1] = 1
    res = linprog(c, A_ub=_LP4[K], b_ub=np.concatenate([b, -b]), bounds=(0, None), method="highs")
    return res.fun


def fw_hull(Mv, sizes, rng, iters=400, verbose=False, seeds=()):
    """Distance from the coarse moment matrix Mv[(a,k),(b,l)] to conv{x x' : x a cluster assignment with the sizes}.

    Fully corrective Frank-Wolfe with a local-search oracle. The returned distance is attained by an
    explicit convex combination (rigorous upper bound on the distance); the lower estimate uses the
    heuristic oracle and is not rigorous. Returns (dist, lower_estimate, columns, weights, direction).
    """
    from scipy.optimize import nnls
    n, K = len(sizes) and Mv.shape[0]//len(sizes), len(sizes)
    N = n*K
    cols = []

    def add(c):
        x = coarse.onehot(c, K).reshape(-1)
        cols.append(x)

    for c in seeds:
        add(c)
    if not cols:
        add(np.repeat(np.arange(K), sizes)[rng.permutation(n)])
    lam = np.ones(1)
    w = 1e3
    lower = 0.0
    for it in range(iters):
        X = np.array(cols).T                      # N x T
        Q = (X.T @ X)**2                          # <x_s x_s', x_t x_t'>
        bq = np.einsum("it,ij,jt->t", X, Mv, X)
        T = len(cols)
        # min ||V lam - v||^2 st lam >= 0, sum lam = 1, through the Gram matrix's Cholesky factor
        Qa = Q + w*w + 1e-9*np.eye(T)
        ba = bq + w*w
        L = np.linalg.cholesky(Qa)
        lam, _ = nnls(L.T, np.linalg.solve(L, ba), maxiter=20*T)
        lam = lam/lam.sum()
        keep = lam > 1e-12
        if not keep.all():
            cols = [c for c, k in zip(cols, keep) if k]; lam = lam[keep]; X = X[:, keep]
        P = (X*lam) @ X.T
        D = P - Mv
        d2 = float((D*D).sum())
        G = D.reshape(n, K, n, K).copy()
        r = np.arange(n)
        lin = G[r, :, r, :][:, np.arange(K), np.arange(K)].copy()   # G[a,k,a,k]
        G[r, :, r, :] = 0
        bestv, bestc = np.inf, None
        for s in range(3):
            c0 = None if s else (np.argmax(X[:, np.argmax(lam)].reshape(n, K), 1))
            v, c = coarse.local_search(G, sizes, rng, c0=c0, lin=lin, kicks=10)
            if v < bestv:
                bestv, bestc = v, c
        gap = float((D*P).sum()) - bestv          # FW gap >= 0
        lower = max(lower, d2 - gap if gap < d2 else 0.0) if it else 0.0
        if verbose and (it % 20 == 0):
            say(f"    fw it {it} cols {len(cols)} dist {np.sqrt(d2):.5f} gap {gap:.3e}")
        if gap < 1e-7 or gap < 1e-3*d2:
            break
        add(bestc)
    viol = d2 - gap    # <D, Mv> is below the oracle minimum by this much (heuristic) when positive
    return np.sqrt(d2), viol, cols, lam, D


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("state")
    ap.add_argument("--K", default="")
    ap.add_argument("--regions", default="")
    ap.add_argument("--bound", type=float, default=0.0, help="the root's certified bound, for the gap")
    ap.add_argument("--fast", action="store_true", help="skip the slow parts (for n = 80: fewer restarts)")
    ap.add_argument("--triples", type=int, default=3000)
    ap.add_argument("--quads", type=int, default=200)
    ap.add_argument("--fw", type=int, default=0, help="old in-line hull test; use hull.py")
    a = ap.parse_args()
    rng = np.random.default_rng(1)
    A, B, p, opt = coarse.instance(a.name)
    n = len(A)
    tok = Path(a.state)
    if tok.is_dir():
        tok = coarse.root_token(tok)
    t0 = time.time()
    Y, scale = coarse.read_token(tok, y_only=True)
    T4 = np.ascontiguousarray(Y[1:, 1:]).reshape(n, n, n, n)
    say(f"# {a.name} n {n} state {tok.name} scale {scale:g} read {time.time()-t0:.1f}s")
    res = residuals(Y, n, T4)
    say("residuals of the iterate: " + "  ".join(f"{k} {v:.2e}" for k, v in res.items()))
    fY = lifted_objective(A, B, T4, n)
    lb = a.bound or fY
    say(f"<L,Y> {fY:.0f}   certified bound {lb:.0f}   optimum {opt:.0f}   gap {opt-lb:.0f} ({100*(opt-lb)/opt:.3f}%)")
    W = B + B.T
    q = np.empty(n, dtype=int); q[p] = np.arange(n)      # q[a] = location of facility a at the optimum

    # ---- 1. the existing family at this iterate
    if a.regions:
        regs = [list(map(int, l.split())) for l in Path(a.regions).read_text().splitlines() if l.strip() and l[0] != "#"]
        worst, cnt = 0.0, 0
        for S in regs:
            if len(S) in (0, n):
                continue
            z, M = region_moments(T4, n, S)
            v, c = triangle_violation(z, M)
            worst = max(worst, v); cnt += c
        say(f"\n[1] regional triangles over the {len(regs)} production regions at this Y: "
            f"largest violation {worst:.2e}, triangles violated by more than 1e-3: {cnt}")
        # the same regions, larger supports: what cont.C's MODE 1 separates
        by, neg = {}, 0
        for S in regs:
            if len(S) in (0, n):
                continue
            z, M = region_moments(T4, n, S)
            best = hypermetric(z, M, rng, starts=60 if a.fast else 150)
            neg += any(v[0] < -0.01 for sz, v in best.items() if sz >= 4)
            for sz, v in best.items():
                by[sz] = min(by.get(sz, 0.0), v[0])
        say("[1d] hypermetric rows (b.z-k)(b.z-k-1) >= 0 on the production regions' moments (local search), most negative "
            "value by support size (3 = twice a triangle's violation): "
            + "  ".join(f"|T|={sz}: {by[sz]:.4f}" for sz in sorted(by))
            + f";  regions with a row of support >= 4 below -0.01: {neg} of {len(regs)}")

    Ks = [int(k) for k in a.K.split(",")] if a.K else [3]
    for K in Ks:
        lab, _ = coarse.clusters(A, K=K)
        sizes = np.bincount(lab)
        z, z0, M = coarse.moments(Y, n, lab, T4)   # z[k,a], M[k,a,l,b]
        copt = lab[q]                              # the optimum's cluster of each facility
        say(f"\n===== K = {K}  cluster sizes {sizes.tolist()}")
        # ---- 4. ambiguity of membership
        zmax = z.max(0)
        say(f"[4] membership: facilities with max_k z < 0.99: {(zmax < 0.99).sum()}, < 0.9: {(zmax < 0.9).sum()}, "
            f"< 0.6: {(zmax < 0.6).sum()} of {n};  mean max z {zmax.mean():.4f};  "
            f"mass on the optimum's cluster: mean {z[copt, np.arange(n)].mean():.4f} min {z[copt, np.arange(n)].min():.4f};  "
            f"argmax differs from the optimum's cluster: {(z.argmax(0) != copt).sum()}")
        say("    quantiles of max_k z: " + " ".join(f"{v:.3f}" for v in np.quantile(zmax, [0, .1, .25, .5, .75, 1])))
        Mv = M.transpose(1, 0, 3, 2).reshape(n*K, n*K)      # [(a,k),(b,l)]
        # ---- decomposition of the cost: block-mean distances + remainder
        cnt = sizes[:, None]*sizes[None, :] - np.diag(sizes)
        E = coarse.onehot(lab, K)
        Dsum = E.T @ A @ E
        mean = np.divide(Dsum, cnt, out=np.zeros_like(Dsum), where=cnt > 0)
        mn = np.array([[A[np.ix_(lab == k, lab == l)].min() if k != l else 0.0 for l in range(K)] for k in range(K)])
        deltas = {"mean": mean, "min": mn, "mean-off": mean*(1 - np.eye(K))}
        say("[b] coarse QAP g = sum_ab B_ab Delta[c_a,c_b]: value at Y, at the optimum, heuristic minimum, slack = g(Y) - min")
        for nm, Dl in deltas.items():
            G = coarse.kb_tensor(B, Dl)
            gY = float((G.reshape(n*K, n*K)*Mv).sum())
            gopt = coarse.coarse_value(G, copt)
            hv, hc = coarse.local_search(G, sizes, rng, c0=copt, kicks=40 if not a.fast else 15)
            for _ in range(4 if not a.fast else 1):
                v2, c2 = coarse.local_search(G, sizes, rng, kicks=40 if not a.fast else 15)
                if v2 < hv: hv, hc = v2, c2
            say(f"    Delta {nm:8s} g(Y) {gY:14.0f}  g(opt) {gopt:14.0f}  min~ {hv:14.0f}  slack {gY-hv:+13.0f}"
                f"  ({100*(gY-hv)/(opt-lb):+.1f}% of gap)   remainder: Y {fY-gY:.0f} opt {opt-gopt:.0f}"
                f"   coarse share of gap {(gopt-gY)/(opt-fY):+.3f}")
            if nm == "mean":
                for k in range(K):
                    Dk = np.zeros_like(Dl); Dk[k, :] = Dl[k, :]; Dk[:, k] = Dl[:, k]
                    Gk = coarse.kb_tensor(B, Dk)
                    gk = float((Gk.reshape(n*K, n*K)*Mv).sum())
                    hk, _ = coarse.local_search(Gk, sizes, rng, c0=copt, kicks=20 if not a.fast else 8)
                    h2, _ = coarse.local_search(Gk, sizes, rng, kicks=20 if not a.fast else 8)
                    hk = min(hk, h2)
                    say(f"      row/col {k} only: g(Y) {gk:14.0f}  min~ {hk:14.0f}  slack {gk-hk:+13.0f}")
        # ---- flows between pairs of clusters: the K(K+1)/2 coarse quantities a matrix Delta can price
        Phi = np.einsum("ab,kalb->kl", B, M); Phi = Phi + Phi.T - np.diag(np.diag(Phi))
        Xo = coarse.onehot(copt, K)
        Po = Xo.T @ B @ Xo; Po = Po + Po.T - np.diag(np.diag(Po))
        say("[b2] flow between clusters k <= l: Y / the optimum's assignment / heuristic minimum over assignments (slack = Y - min; flow units)")
        for k in range(K):
            for l in range(k + 1, K):
                Dk = np.zeros((K, K)); Dk[k, l] = Dk[l, k] = 1
                Gk = coarse.kb_tensor(B, Dk)
                hk, _ = coarse.local_search(Gk, sizes, rng, c0=copt, kicks=10)
                h2, _ = coarse.local_search(Gk, sizes, rng, kicks=10)
                hk = min(hk, h2)
                say(f"    ({k},{l}): {Phi[k, l]:11.1f} / {Po[k, l]:11.1f} / {hk:11.1f}   slack {Phi[k, l]-hk:+10.1f}   Y - optimum {Phi[k, l]-Po[k, l]:+10.1f}")
        # the steepest direction at Delta = 0: price the pairs where Y sends less flow than the optimum does
        Dst = ((Po - Phi) > 0).astype(float) * (1 - np.eye(K))
        if Dst.sum() > 0:
            Gs_ = coarse.kb_tensor(B, Dst)
            gy = float((Gs_.reshape(n*K, n*K)*Mv).sum())
            hs, _ = coarse.local_search(Gs_, sizes, rng, c0=copt, kicks=40)
            for _ in range(3):
                h2, _ = coarse.local_search(Gs_, sizes, rng, kicks=40)
                hs = min(hs, h2)
            say(f"    0/1 Delta on the pairs where Y is below the optimum's flow: g(Y) {gy:.1f}  g(opt) {coarse.coarse_value(Gs_, copt):.1f}  min~ {hs:.1f}  slack {gy-hs:+.1f} flow units")
        # ---- (a) crossing flow of each cluster, and the conditional forms
        say("[a] crossing flow of cluster k (flow units): F(Y), heuristic min, slack; worst conditional slack over facilities")
        for k in range(K):
            if sizes[k] in (0, n): continue
            zk = z[k]; Mk = M[k, :, k, :]
            F = float(W.sum(1) @ zk - (W*Mk).sum())      # d'z - sum_ab W_ab M_ab (ordered pairs: 2 sum_{a<b})
            F2 = float((W*(M[k].sum(1) - Mk)).sum())     # direct: sum_ab W_ab P(a in k, b out)
            G2 = coarse.kb_tensor(B, np.array([[0.0, 1.0], [1.0, 0.0]]))
            s2 = np.array([sizes[k], n - sizes[k]])
            c2 = (copt != k).astype(int)
            h, hc = coarse.local_search(G2, s2, rng, c0=c2, kicks=30)
            for _ in range(3):
                v2, c3 = coarse.local_search(G2, s2, rng, kicks=30)
                if v2 < h: h, hc = v2, c3
            worst = (np.inf, -1)
            if not a.fast or True:
                for f in range(n):
                    # facility f forced to the other side than in the minimiser hc
                    cf = hc.copy(); other = 1 - cf[f]
                    cand = np.where(cf == other)[0]
                    best = np.inf
                    fixed = np.zeros(n, bool); fixed[f] = True
                    for g in cand[:: max(1, len(cand)//4)]:
                        c0 = cf.copy(); c0[f], c0[g] = c0[g], c0[f]
                        v, _ = coarse.local_search(G2, s2, rng, c0=c0, kicks=4, fixed=fixed)
                        best = min(best, v)
                    # h is the min with f on its side; best the min with f on the other side
                    h_in, h_out = (h, best) if cf[f] == 0 else (best, h)
                    slack = F + (h_out - h_in)*zk[f] - h_out
                    if slack < worst[0]: worst = (slack, f)
            say(f"    k {k} size {sizes[k]:2d}: F(Y) {F:12.1f} (direct form {F2:12.1f})  min~ {h:12.1f}  slack {F-h:+10.1f}"
                f"   conditional worst {worst[0]:+10.1f} (facility {worst[1]})")
        # ---- (d) hypermetric on one region's membership vector
        say("[d] (b.z-k)(b.z-k-1) >= 0 on one cluster's membership, most negative value by support size (3 = triangle-size)")
        for k in range(K):
            best = hypermetric(z[k], M[k, :, k, :], rng, starts=300 if not a.fast else 100)
            say(f"    k {k}: " + ("  ".join(f"|T|={s}: {v[0]:+.4f}" for s, v in sorted(best.items())) or "none negative"))
        # ---- (e) 3-facility consistency over K clusters (exact LP per triple)
        if K >= 3:
            score = W + 0.0
            tri = []
            order = np.argsort(-W, axis=None)
            top = [divmod(int(t), n) for t in order[:400] if t//n < t % n]
            seen = set()
            for (x, y) in top:
                for c in range(n):
                    if c in (x, y): continue
                    key = tuple(sorted((x, y, c)))
                    if key in seen: continue
                    seen.add(key)
                    tri.append((W[x, y] + W[x, c] + W[y, c], key))
            tri.sort(reverse=True)
            amb = np.where(zmax < 0.98)[0]
            extra = []
            if 3 <= len(amb):
                for _ in range(a.triples//2):
                    key = tuple(sorted(rng.choice(amb, 3, replace=False).tolist()))
                    if key not in seen:
                        seen.add(key); extra.append((0.0, key))
            todo = tri[:a.triples] + extra
            t1 = time.time(); ts = []; noise = []
            for _, (x, y, c) in todo:
                Pab, Pac, Pbc = M[:, x, :, y], M[:, x, :, c], M[:, y, :, c]
                eps = max(np.abs(Pab.sum(1) - Pac.sum(1)).max(), np.abs(Pab.sum(0) - Pbc.sum(1)).max(),
                          np.abs(Pac.sum(0) - Pbc.sum(0)).max())/2
                t, _ = triple_lp(Pab, Pac, Pbc)
                ts.append(t); noise.append(eps)
            ts = np.array(ts); noise = np.array(noise)
            ex = ts - noise
            i = int(np.argmax(ex))
            say(f"[e] 3-facility consistency LP on {len(todo)} triples ({len(tri[:a.triples])} heaviest by mutual flow, "
                f"{len(extra)} random among ambiguous facilities), {time.time()-t1:.0f}s: Linf marginal misfit t: "
                f"max {ts.max():.2e}, above 1e-3: {(ts > 1e-3).sum()}, above 1e-2: {(ts > 1e-2).sum()};  "
                f"1-marginal inconsistency (noise floor) max {noise.max():.2e};  largest t - noise {ex[i]:.2e} at {todo[i][1]}")
            # four facilities: random quadruples among the ambiguous facilities, and among the heaviest
            t1 = time.time(); t4 = []
            heavy = np.argsort(-W.sum(1))[:12]
            for src, cnt4 in ((amb, a.quads), (heavy, a.quads//2)):
                if len(src) < 4: continue
                for _ in range(cnt4):
                    f4 = sorted(rng.choice(src, 4, replace=False).tolist())
                    t4.append((quad_lp(M, f4), f4))
            if t4:
                v4 = np.array([t for t, _ in t4])
                say(f"[e4] 4-facility consistency LP on {len(t4)} quadruples, {time.time()-t1:.0f}s: Linf misfit max {v4.max():.2e} at {max(t4)[1]}, "
                    f"median {np.median(v4):.2e}, above 1e-3: {(v4 > 1e-3).sum()}, above 1e-2: {(v4 > 1e-2).sum()}")
        # ---- every coarse inequality at once: distance to the hull of coarse moment matrices
        if a.fw:
            t1 = time.time()
            # scale of the iterate's own inconsistency in these coordinates
            pair = Mv.reshape(n, K, n, K).sum(axis=(1, 3)); np.fill_diagonal(pair, 1)
            aff = float(np.sqrt(((pair - 1)**2).sum()))
            d, viol, cols, lam, D = fw_hull(Mv, sizes, rng, iters=a.fw, seeds=[copt])
            say(f"[hull] distance of the coarse moments (z, M) to conv{{assignments}}: {d:.5f} (Frobenius; ||M|| {np.linalg.norm(Mv):.2f}; "
                f"per-entry rms {d/(n*K):.2e}); {len(cols)} columns, {time.time()-t1:.0f}s; pair-sum residual of Y in the same norm {aff:.5f}; "
                f"heuristic separation margin {viol:.3e}")
            # the same direction as a cut: what would its violation be worth?  <D,x x'> >= h for assignments, <D,Mv> = h - viol
            pass


if __name__ == "__main__":
    main()
