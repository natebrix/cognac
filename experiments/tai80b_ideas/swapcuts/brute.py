"""Brute-force check of the relabeling optimality cuts on small random instances.

f(pi) = sum_ij D[i,j] F[pi(i),pi(j)].  For a location relabeling s and a facility
relabeling t the cut at a global optimum pi* is f(pi*) <= f(pi* o s), f(pi*) <= f(t o pi*).
Checks, by enumeration:
  1. f(pi o s) = <D^s (x) F, Y(pi)> (the relabeled data, and the lifted moment form);
  2. for random mu >= 0, f'(pi*) <= f(pi*) at every global optimum, so
     min_{pi in N} f'(pi) <= opt for every node N holding an optimum (no optimum cut off);
  3. how many nodes NOT holding an optimum the exact modified minimum closes that the
     exact original minimum of a weaker "bound" would not: here only as an illustration,
     the exact node minimum is always >= opt, so we report the node Lagrangian
     max_mu min_{pi in N} f'(pi) against min_{pi in N} f(pi).
"""
import itertools
import numpy as np
from qaplib import relabel, transposition, cost

rng = np.random.default_rng(7)


def instance(n):
    pts = rng.integers(0, 30, (n, 2))
    D = np.abs(pts[:, None, :] - pts[None, :, :]).sum(-1).astype(float)
    F = rng.integers(0, 10, (n, n)).astype(float) * (rng.random((n, n)) < .6)
    np.fill_diagonal(F, 0)
    return D, F


def lifted(n, pi):
    x = np.zeros((n, n))
    x[np.arange(n), pi] = 1
    return np.outer(x.ravel(), x.ravel()).reshape(n, n, n, n)  # Y[i,k,j,l]


for n in (6, 7, 8):
    D, F = instance(n)
    perms = np.array(list(itertools.permutations(range(n))))
    vals = np.einsum("ij,pij->p", D, F[perms[:, :, None], perms[:, None, :]])
    opt = vals.min()
    optima = perms[vals == opt]
    # 1. identities on random permutations and relabelings
    for _ in range(200):
        pi = rng.permutation(n)
        s = rng.permutation(n)
        Y = lifted(n, pi)
        M = np.einsum("kl,ikjl->ij", F, Y)      # location-pair moments
        Nn = np.einsum("ij,ikjl->kl", D, Y)     # facility-pair moments
        assert abs(cost(D, F, pi[s]) - (relabel(D, s) * M).sum()) < 1e-9
        # facility side: (t o pi); F^t[k,l] = F[t k, t l]
        t = rng.permutation(n)
        assert abs(cost(D, F, t[pi]) - (F[np.ix_(t, t)] * Nn).sum()) < 1e-9
        # the interchange form used by the disaggregated rows (symmetrized F, zero diagonals)
        Fs = (F + F.T) / 2
        r, s2 = rng.choice(n, 2, replace=False)
        a, b = pi[r], pi[s2]
        others = [j for j in range(n) if j not in (r, s2)]
        delta = 2 * sum((D[r, j] - D[s2, j]) * (Fs[a, pi[j]] - Fs[b, pi[j]]) for j in others)
        q = pi.copy()
        q[r], q[s2] = b, a
        assert abs(delta - (cost(D, F, pi) - cost(D, F, q))) < 1e-9
    # 2. modified data, both sides, random nonnegative multipliers on transpositions and 3-cycles
    worst = -np.inf
    closed = total = 0
    for trial in range(60):
        Dm, Fm = D.copy(), F.copy()
        side = trial % 2
        for _ in range(rng.integers(1, 6)):
            if rng.random() < .7:
                p = transposition(n, *rng.choice(n, 2, replace=False))
            else:
                a, b, c = rng.choice(n, 3, replace=False)
                p = np.arange(n); p[a], p[b], p[c] = b, c, a
            mu = rng.exponential(1.0)
            if side == 0:
                Dm += mu * (D - relabel(D, p))       # + mu (f(pi) - f(pi o p))
            else:
                Fm += mu * (F - F[np.ix_(p, p)])     # + mu (f(pi) - f(p o pi))
        mod = np.einsum("ij,pij->p", Dm, Fm[perms[:, :, None], perms[:, None, :]])
        # at every optimum the modified value is no larger
        gap = (mod[vals == opt] - opt).max()
        worst = max(worst, gap)
        assert gap <= 1e-9
        # depth-1 and depth-2 nodes: one holding an optimum keeps modified min <= opt;
        # count nodes without an optimum whose modified minimum exceeds opt (all do for f itself)
        for r in range(n):
            for a in range(n):
                inn = perms[:, r] == a
                has = (optima[:, r] == a).any()
                if has:
                    assert mod[inn].min() <= opt + 1e-9
                else:
                    total += 1
                    closed += mod[inn].min() > opt + 1e-9
        r, r2 = 0, 1
        for a in range(n):
            for b in range(n):
                if a == b:
                    continue
                inn = (perms[:, r] == a) & (perms[:, r2] == b)
                if ((optima[:, r] == a) & (optima[:, r2] == b)).any():
                    assert mod[inn].min() <= opt + 1e-9
    print(f"n={n}: {len(perms)} permutations, {len(optima)} optima, opt {opt:.0f}; "
          f"max f'(pi*)-f(pi*) = {worst:.3g}; identities and node checks passed; "
          f"random multipliers kept {closed}/{total} non-optimal depth-1 nodes above opt")
