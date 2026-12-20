"""Small helpers shared by the swap-cut scripts (numpy only)."""
import numpy as np
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def read(name):
    """Return (D, F, opt): first matrix (locations), second (facilities), best known."""
    t = (REPO / "qaplib" / f"{name}.dat").read_text().split()
    n = int(t[0])
    v = np.array(t[1:1 + 2*n*n], dtype=float)
    D, F = v[:n*n].reshape(n, n), v[n*n:].reshape(n, n)
    s = (REPO / "QAPSOLN" / f"{name}.sln").read_text().split()
    return D, F, int(s[1])


def sym(M):
    return (M + M.T) / 2


def relabel(M, perm):
    """M^perm[i,j] = M[perm^-1 i, perm^-1 j]: f(pi o perm; M, F) = f(pi; M^perm, F)."""
    inv = np.argsort(perm)
    return M[np.ix_(inv, inv)]


def transposition(n, a, b):
    p = np.arange(n)
    p[a], p[b] = b, a
    return p


def cost(D, F, pi):
    return float((D * F[np.ix_(pi, pi)]).sum())
