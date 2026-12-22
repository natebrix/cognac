"""Swap-cut violations on a SAVED node state, without running the solver.

usage: state_cuts.py PROBLEM TOKEN.dnn [i:a,i:a,...] [--rows] [--check]
PROBLEM e.g. tai80b; TOKEN.dnn a 32-bit DNN state holding Y (QAP_DNN_WARM_DIR, latest/state.C);
the fixes of the node the state belongs to (location:facility, 0-based; none for the root).
Prints g = f(Y) - f(Y relabeled) for every transposition that moves a fixed location or a fixed
facility (at the root: every transposition): g > 0 is a violated optimality cut. A diagnostic on
a stored iterate, never a bound. Memory O(n^2); time about a minute for tai80b in numpy.
--rows: also the disaggregated interchange rows v[s,b] of each fixed assignment (disagg.py);
this holds Y in memory as float32 (160 MB at 79 free).
"""
import sys
from base64 import b64decode
import numpy as np
from qaplib import read, sym, relabel, transposition


def rows_of_y(path, m):
    """fp32 rows of triu(Y) after triu(Z) (as experiments/triangle_slack/regional_flow/warm.py)."""
    with open(path, "rb") as f:
        head = f.read(96).split(b":", 4)
        if len(head) != 5 or head[0] != b"dnn32" or int(head[1]) != m or head[3] != b"1":
            raise ValueError("Expected a 32-bit DNN state containing Y for this node's size")
        size = m*m + 1
        offset = 4 * (size*(size+1)//2)
        header = 96 - len(head[4])
        for length in range(size, 0, -1):
            blocks, skip = divmod(offset, 3)
            f.seek(header + 4*blocks)
            data = b64decode(f.read(4*((skip + 4*length + 2)//3)), validate=True)
            yield np.frombuffer(data, dtype="<f4", count=length, offset=skip).astype(float)
            offset += 4*length


def moments(D, F, path, fixes):
    """X, M[i,j] = sum_kl F[k,l] Y[ik,jl], N[k,l] = sum_ij D[i,j] Y[ik,jl] in original indices."""
    n = len(D)
    p = dict(fixes)
    fr = [i for i in range(n) if i not in p]
    fc = [a for a in range(n) if a not in p.values()]
    m = len(fr)
    Dr, Fr = D[np.ix_(fr, fr)], F[np.ix_(fc, fc)]
    it = rows_of_y(path, m)
    x = next(it)[1:].reshape(m, m)
    Mr, Nr = np.zeros((m, m)), np.zeros((m, m))
    for t, row in enumerate(it):
        i, k = divmod(t, m)
        full = np.zeros(m*m)
        full[t:] = row
        full[t] /= 2                      # the diagonal entry once after symmetrizing
        y = full.reshape(m, m)            # y[j, l] = Y[ik, jl] for (j, l) >= (i, k)
        a = y @ Fr[k]                     # over l
        Mr[i] += a
        Mr[:, i] += a
        b = Dr[i] @ y                     # over j
        Nr[k] += b
        Nr[:, k] += b
    X, M, N = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n))
    X[np.ix_(fr, fc)] = x
    M[np.ix_(fr, fr)] = Mr
    N[np.ix_(fc, fc)] = Nr
    for i, a in p.items():
        X[i, a] = 1
    for i, a in p.items():                # pairs with a fixed location
        for j in range(n):
            if j == i:
                continue
            row = F[a] @ X[j]             # sum_l F[a,l] X[j,l]
            M[i, j] += row
            if j not in p:
                M[j, i] += row
        for l in range(n):
            if l == a:
                continue
            col = D[i] @ X[:, l]
            N[a, l] += col
            if l not in p.values():
                N[l, a] += col
    return X, M, N


def full_y(path, m):
    """Y (m^2+1 square, float32, symmetric) from the state."""
    d = m*m + 1
    Y = np.zeros((d, d), dtype=np.float32)
    for t, row in enumerate(rows_of_y(path, m)):
        Y[t, t:] = row
        Y[t:, t] = row
    return Y


def row_values(D, F, Y, fixes):
    """v[t, s, b] = 2 sum_jl (D[r,j]-D[s,j]) (F[a,l]-F[b,l]) Y[sb,jl] (+ other fixes) per fixed (r, a)."""
    n = len(D)
    p = dict(fixes)
    fr = [i for i in range(n) if i not in p]
    fc = [a for a in range(n) if a not in p.values()]
    m = len(fr)
    Y4 = Y[1:, 1:].reshape(m, m, m, m)
    x = np.diagonal(Y)[1:].reshape(m, m)
    out = []
    for r, a in fixes:
        delta = D[r][fr][None, :] - D[np.ix_(fr, fr)]
        np.fill_diagonal(delta, 0)
        phi = F[a][fc][None, :] - F[np.ix_(fc, fc)]
        v = np.zeros((m, m))
        for s in range(m):
            w = np.tensordot(Y4[s], delta[s], axes=([1], [0]))      # [b, l]
            v[s] = 2 * (w * phi).sum(1)
        for r2, a2 in fixes:
            if r2 != r:
                v += 2 * np.outer(D[r, r2] - D[fr, r2], F[a, a2] - F[fc, a2]) * x
        out.append(v)
    return np.array(out), fr, fc


if __name__ == "__main__":
    name, path = sys.argv[1], sys.argv[2]
    fixes = [tuple(map(int, s.split(":"))) for s in sys.argv[3].split(",")] if len(sys.argv) > 3 and ":" in sys.argv[3] else []
    D, F, opt = read(name)
    D, F = sym(D), sym(F)
    n = len(D)
    X, M, N = moments(D, F, path, fixes)
    f = (D * M).sum()
    print(f"{name} fixes {fixes or 'none'}: f(Y) = {f:.1f} (from N: {(F*N).sum():.1f}), best known {opt}")
    if "--check" in sys.argv:             # against swap_probe's moments for the same state (root only)
        from swap import Probe
        P = Probe(n)
        r = P.solve([])
        P.close()
        print("max abs difference to swap_probe's X, M, N:", abs(X-r["X"]).max(), abs(M-r["M"]).max(), abs(N-r["N"]).max())
    R = np.abs(D[:, None, :] - D[None, :, :]).sum(2) / D.sum(1).mean()
    for side, label, fixed in ((0, "location", [i for i, _ in fixes]), (1, "facility", [a for _, a in fixes])):
        pairs = [(r, s) for r in fixed for s in range(n) if s != r] if fixes else \
                [(r, s) for r in range(n) for s in range(r)]
        g = []
        for r, s in pairs:
            q = transposition(n, r, s)
            g.append(f - ((relabel(D, q) * M).sum() if side == 0 else (F[np.ix_(q, q)] * N).sum()))
        g = np.array(g)
        o = np.argsort(-g)[:6]
        print(f"  {label} swaps: {int((g > 0).sum())} of {len(g)} violated; largest g: " +
              ", ".join(f"({pairs[k][0]} {pairs[k][1]}) {g[k]:+.0f}" + (f" [row diff {100*R[pairs[k]]:.1f}%]" if side == 0 else "")
                        for k in o))
    if "--rows" in sys.argv and fixes:
        v, fr, fc = row_values(D, F, full_y(path, n - len(fixes)), fixes)
        o = np.dstack(np.unravel_index(np.argsort(-v, axis=None)[:8], v.shape))[0]
        print(f"  interchange rows: {int((v > 0).sum())} of {v.size} violated, sum of positive {np.maximum(v, 0).sum():.0f}; largest: " +
              ", ".join(f"[{fixes[t][0]}:{fixes[t][1]} | {fr[si]}:{fc[bi]}] {v[t, si, bi]:+.0f}" for t, si, bi in o))
