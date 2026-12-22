"""Coarse (cluster-level) moments of a saved DNN state, and the combinatorics on them.

Orientation as in latest/dnn.C: lifted index 1 + i*n + a is location i (first matrix A,
distances) with facility a (second matrix B, flows). cost(p) = sum_ij A[i,j] B[p[i],p[j]].
Nothing here is a bound: these are diagnostics on a stored ADMM iterate.
"""
from base64 import b64decode
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[3]


def instance(name):
    """A (distances), B (flows), the reference permutation p (p[i] = facility at location i), its cost."""
    v = np.array((REPO / f"qaplib/{name}.dat").read_text().split(), dtype=np.int64)
    n = int(v[0])
    A = v[1:1 + n*n].reshape(n, n).astype(float)
    B = v[1 + n*n:1 + 2*n*n].reshape(n, n).astype(float)
    s = np.array((REPO / f"QAPSOLN/{name}.sln").read_text().split(), dtype=np.int64)
    assert s[0] == n
    p = s[2:2 + n] - 1
    c = cost(A, B, p)
    if c != s[1]:
        q = np.empty(n, dtype=np.int64); q[p] = np.arange(n)
        assert cost(A, B, q) == s[1], (c, cost(A, B, q), s[1])
        p = q
    return A, B, p, float(s[1])


def cost(A, B, p):
    return float((A * B[np.ix_(p, p)]).sum())


def read_token(path, y_only=False):
    """(Z, Y, scale) of a dnn32/dnn64 state token file (latest/state.C), or (Y, scale) with y_only."""
    if str(path).endswith(".bin"):          # cont.C's CONT_SAVE_Y: raw doubles, Y only
        v = np.fromfile(path, dtype="<f8")
        n1 = int(round(v.size**0.5))
        Y = v.reshape(n1, n1)
        return (Y, 1.0) if y_only else (None, Y, 1.0)
    raw = Path(path).read_bytes().strip()
    head = raw[:120].split(b":", 4)
    bits, m, scale, has_y = int(head[0][3:]), int(head[1]), float(head[2]), int(head[3])
    data = b64decode(raw[len(raw[:120]) - len(head[4]):])
    n1 = m*m + 1
    tri = n1*(n1 + 1)//2
    dt = {32: "<f4", 64: "<f8"}[bits]
    v = np.frombuffer(data, dtype=dt)
    out = []
    for k in ([1] if y_only else range(1 + has_y)):
        if v.size == (1 + has_y)*tri:
            M = np.zeros((n1, n1), dtype=np.float64)
            M[np.triu_indices(n1)] = v[k*tri:(k + 1)*tri]
            M = M + np.triu(M, 1).T
        else:
            M = v[k*n1*n1:(k + 1)*n1*n1].reshape(n1, n1).astype(np.float64)
        out.append(M)
    if y_only:
        return out[0], scale
    return out[0], (out[1] if has_y else None), scale


def root_token(folder):
    """The single state file of a root's warm directory."""
    files = sorted(Path(folder).glob("*.dnn")) or sorted(p for p in Path(folder).iterdir() if p.is_file())
    assert len(files) == 1, files
    return files[0]


def clusters(A, K=None, gap=None):
    """Single-linkage clusters of the locations: cut the K-1 largest merges (or every merge above gap)."""
    n = len(A)
    lab = np.arange(n)
    D = A.copy(); np.fill_diagonal(D, np.inf)
    iu = np.triu_indices(n, 1)
    order = np.argsort(D[iu], kind="stable")
    merges = []
    for t in order:
        i, j = iu[0][t], iu[1][t]
        if lab[i] != lab[j]:
            merges.append((D[i, j], i, j))
            lab[lab == lab[j]] = lab[i]
    merges.sort()
    heights = [h for h, _, _ in merges]
    keep = n - K if K else sum(h <= gap for h in heights)
    lab = np.arange(n)
    for h, i, j in merges[:keep]:
        lab[lab == lab[j]] = lab[i]
    ids = {v: k for k, v in enumerate(sorted(set(lab), key=lambda v: np.where(lab == v)[0][0]))}
    return np.array([ids[v] for v in lab]), heights


def moments(Y, n, lab, T=None):
    """z[k,a] = sum_{i in S_k} Y[ia,ia]; z0 the same from row 0; M[k,a,l,b] = sum_{i in S_k, j in S_l} Y[ia,jb]."""
    K = int(lab.max()) + 1
    E = np.zeros((K, n)); E[lab, np.arange(n)] = 1
    if T is None:
        T = np.ascontiguousarray(Y[1:, 1:]).reshape(n, n, n, n)
    M = np.tensordot(E, T, axes=(1, 0))                 # k a j b
    M = np.tensordot(M, E, axes=(2, 1)).transpose(0, 1, 3, 2)   # k a b l -> k a l b
    z = E @ np.diagonal(Y)[1:].reshape(n, n)
    z0 = E @ Y[0, 1:].reshape(n, n)
    return z, z0, M


def onehot(c, K):
    X = np.zeros((len(c), K)); X[np.arange(len(c)), c] = 1
    return X


def coarse_value(G, c, lin=None):
    """sum_ab G[a,c_a,b,c_b] (+ sum_a lin[a,c_a]) for a cluster assignment c of the facilities."""
    n = len(c); r = np.arange(n)
    v = G[r[:, None], c[:, None], r[None, :], c[None, :]].sum()
    return float(v + (lin[r, c].sum() if lin is not None else 0))


def local_search(G, sizes, rng, c0=None, lin=None, kicks=30, fixed=None):
    """Heuristic min of sum_ab G[a,c_a,b,c_b] + sum_a lin[a,c_a] over assignments with the cluster sizes.

    G is (n,K,n,K) with G[a,k,a,l] ignored (set to 0 by the caller). Best-improvement swaps, then
    iterated random kicks. fixed: boolean mask of facilities that may not move. Returns (value, c).
    """
    n, K = G.shape[0], G.shape[1]
    Gs = (G + G.transpose(2, 3, 0, 1)).reshape(n*K, n*K)
    r = np.arange(n)
    if c0 is None:
        c0 = np.repeat(np.arange(K), sizes)[rng.permutation(n)]
    free = np.ones(n, bool) if fixed is None else ~fixed
    mask = ~(free[:, None] & free[None, :])

    def descend(c):
        while True:
            x = onehot(c, K).reshape(-1)
            H = (Gs @ x).reshape(n, K)
            if lin is not None:
                H = H + lin
            own = H[r, c]
            # swap a<->b: H[a,c_b]-own[a] + H[b,c_a]-own[b] - pair correction
            cross = H[:, c]                       # cross[a,b] = H[a,c_b]
            g4 = Gs.reshape(n, K, n, K)
            # pair terms counted in H: with b still at c_b, a moved to c_b: Gs[a,c_b,b,c_b]; true new pair: Gs[a,c_b,b,c_a]
            ca, cb = c[:, None], c[None, :]
            ra, rb = r[:, None], r[None, :]
            old = g4[ra, ca, rb, cb]
            new = g4[ra, cb, rb, ca]
            hpair = g4[ra, cb, rb, cb] + g4[ra, ca, rb, ca]
            d = cross - own[:, None] + cross.T - own[None, :] + new + old - hpair
            d[ca == cb] = 0
            d[mask] = 0
            i = np.argmin(d)
            if d.flat[i] > -1e-9*max(1.0, abs(own).max()):
                return c
            a, b = divmod(i, n)
            c = c.copy(); c[a], c[b] = c[b], c[a]

    best = descend(np.array(c0))
    bv = coarse_value(G, best, lin)
    cur, cv = best, bv
    idx = np.where(free)[0]
    for _ in range(kicks):
        c = cur.copy()
        for _ in range(3):
            a, b = rng.choice(idx, 2, replace=False)
            c[a], c[b] = c[b], c[a]
        c = descend(c)
        v = coarse_value(G, c, lin)
        if v < cv - 1e-9:
            cur, cv = c, v
        if v < bv - 1e-9:
            best, bv = c, v
    return bv, best


def kb_tensor(B, Delta):
    """G[a,k,b,l] = B[a,b] Delta[k,l]: the coarse Koopmans-Beckmann cost."""
    G = np.einsum("ab,kl->akbl", B, Delta)
    n = len(B)
    G[np.arange(n), :, np.arange(n), :] = 0
    return G
