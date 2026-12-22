"""Combinatorial only: how expensive is the side of a dichotomy that contradicts the best
known solution (BKS)? A witness (feasible permutation) for each flipped restriction, by
constrained 2-exchange descent from the BKS.

  python3 -I offside.py TOP [N ROOTBOUND] [--cells]     (default: tai80b at its 3,000-step root)

A witness's excess over the BKS is an upper bound on the constrained optimum's excess.
A side whose witness excess is below the root gap (16.4M) cannot be closed by any bound
that is no better than the root's; a larger excess proves nothing."""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geom import ROOT, components  # noqa: E402

CELLS = '--cells' in sys.argv
ARGS = [x for x in sys.argv[1:] if x != '--cells']
n = int(ARGS[1]) if len(ARGS) > 1 else 80
ROOTLB = float(ARGS[2]) if len(ARGS) > 2 else 801960000


def load():
    t = (ROOT / f'qaplib/tai{n}b.dat').read_text().split()
    v = np.array(t[1:1 + 2 * n * n], dtype=float)
    a, b = v[:n * n].reshape(n, n), v[n * n:].reshape(n, n)
    s = (ROOT / f'QAPSOLN/tai{n}b.sln').read_text().replace(',', ' ').split()
    best, p = int(s[1]), np.array(s[2:2 + n], int) - 1
    for q in (p, np.argsort(p)):
        if (a * b[np.ix_(q, q)]).sum() == best:
            return a, b, q, best
    raise SystemExit('BKS does not verify')


def descent(a, bs, p, allowed):
    """Best-improvement 2-exchange; allowed(p) -> n x n bool of exchanges of locations."""
    p = p.copy()
    while True:
        bp = bs[np.ix_(p, p)]
        m = a @ bp.T
        d = np.diag(m)
        delta = 2 * (m + m.T - d[:, None] - d[None, :] + 2 * a * bp)
        delta[~allowed(p)] = np.inf
        np.fill_diagonal(delta, np.inf)
        r, s = np.unravel_index(np.argmin(delta), delta.shape)
        if not delta[r, s] < -1e-6:
            return p
        p[[r, s]] = p[[s, r]]


def main():
    top = int(ARGS[0]) if ARGS else 20
    a, b, p, best = load()
    bs = (b + b.T) / 2
    cost = lambda q: (a * bs[np.ix_(q, q)]).sum()
    assert abs(cost(p) - best) < 0.5
    GAP = best - ROOTLB
    cl = components(a, 139 if n == 80 else a.max() / 10)
    k = cl.max() + 1
    print(f'tai{n}b: {k} clusters, sizes {np.bincount(cl).tolist()}; BKS {best}; root gap {GAP}')
    loc = np.argsort(p)                      # location of each facility
    f = b + b.T
    deg = f.sum(axis=1)

    def bit(fa):
        """Facility fa outside its BKS cluster."""
        home = cl[loc[fa]]
        res = np.inf
        for s in np.nonzero(cl != home)[0]:
            q = p.copy()
            r = loc[fa]
            q[[r, s]] = q[[s, r]]

            def allowed(q, fa=fa, home=home):
                ok = np.ones((n, n), bool)
                r = int(np.nonzero(q == fa)[0][0])
                ok[r, cl == home] = False       # fa may not return
                ok[cl == home, r] = False
                return ok
            res = min(res, cost(descent(a, bs, q, allowed)))
        return res - best

    def pair(fa, fb):
        """Facilities fa, fb in the relation opposite to the BKS's."""
        same = cl[loc[fa]] == cl[loc[fb]]
        res = np.inf
        for x, y in ((fa, fb), (fb, fa)):       # move x: away from y's cluster, or into it
            targets = np.nonzero((cl != cl[loc[y]]) if same else (cl == cl[loc[y]]))[0]
            for s in targets:
                if p[s] == y:
                    continue
                q = p.copy()
                r = loc[x]
                q[[r, s]] = q[[s, r]]

                def allowed(q, x=x, y=y, same=same):
                    ok = np.ones((n, n), bool)
                    rx, ry = int(np.nonzero(q == x)[0][0]), int(np.nonzero(q == y)[0][0])
                    # keep the flipped relation: x and y stay apart (if they were together) or together
                    for u, w in ((rx, ry), (ry, rx)):
                        bad = (cl == cl[w]) if same else (cl != cl[w])
                        ok[u, bad] = False
                        ok[bad, u] = False
                    ok[rx, ry] = ok[ry, rx] = True
                    return ok
                res = min(res, cost(descent(a, bs, q, allowed)))
        return res - best, same

    # how the BKS treats the heavy pairs
    iu = np.triu_indices(n, 1)
    order = np.argsort(-f[iu])
    heavy = [(iu[0][t], iu[1][t]) for t in order[:min(300, len(order) // 4)]]
    together = sum(cl[loc[x]] == cl[loc[y]] for x, y in heavy)
    w = sum(f[x, y] for x, y in heavy if cl[loc[x]] == cl[loc[y]]) / sum(f[x, y] for x, y in heavy)
    print(f'top {len(heavy)} flow pairs: {together} in one cluster in the BKS, carrying {w:.0%} of their flow')
    print(f'\nmembership bits, top {top} facilities by flow degree: witness excess of "outside its BKS cluster"')
    ex = []
    for fa in np.argsort(-deg)[:top]:
        e = bit(fa)
        ex.append(e)
        print(f'  facility {fa:2d} degree {deg[fa]:9.0f} cluster {cl[loc[fa]]} excess {e:12.0f} = {e / GAP:5.2f} gaps')
    ex = np.array(ex)
    print(f'  below one root gap: {(ex < GAP).sum()} of {len(ex)}; median {np.median(ex) / GAP:.2f} gaps')
    print(f'\npairs, top {top} by flow: witness excess of the relation opposite to the BKS')
    ex = []
    for x, y in heavy[:top]:
        e, same = pair(x, y)
        ex.append(e)
        print(f'  pair {x:2d},{y:2d} flow {f[x, y]:8.0f} BKS {"same" if same else "apart"} excess {e:12.0f} = {e / GAP:5.2f} gaps')
    ex = np.array(ex)
    print(f'  below one root gap: {(ex < GAP).sum()} of {len(ex)}; median {np.median(ex) / GAP:.2f} gaps')

    # every (facility, other cluster): the facility held in that cluster
    def held(q, moves):
        ok = np.ones((n, n), bool)
        for fa, c in moves:
            r = int(np.nonzero(q == fa)[0][0])
            ok[r, cl != c] = False
            ok[cl != c, r] = False
        return ok

    def flip(moves):
        """Witness excess with each (facility, cluster) of moves enforced, from the BKS."""
        starts = [p.copy()]
        for fa, c in moves:
            nxt = []
            for q in starts:
                r = int(np.nonzero(q == fa)[0][0])
                cand = [s for s in np.nonzero(cl == c)[0] if all(q[s] != g for g, _ in moves)]
                # the three cheapest entries by the exchange's own cost
                trial = []
                for s in cand:
                    t = q.copy()
                    t[[r, s]] = t[[s, r]]
                    trial.append((cost(t), t))
                trial.sort(key=lambda u: u[0])
                nxt += [t for _, t in trial[:3]]
            starts = nxt
        return min(cost(descent(a, bs, q, lambda q: held(q, moves))) for q in starts) - best

    flips = []
    for fa in range(n):
        for c in range(k):
            if c != cl[loc[fa]]:
                flips.append((flip([(fa, c)]), fa, c))
    flips.sort()
    ex = np.array([e for e, _, _ in flips])
    print(f'\nall {len(flips)} moves of one facility to another cluster: {(ex < GAP).sum()} have a witness within '
          f'one root gap, {(ex < GAP / 2).sum()} within half; cheapest {ex[0] / GAP:.3f} gaps, median {np.median(ex) / GAP:.2f}')
    cheap = [(e, fa, c) for e, fa, c in flips if e < GAP]
    rng = np.random.default_rng(1)
    if len(cheap) >= 2:
        within = tried = 0
        ratio = []
        for _ in range(60):
            i, j = rng.choice(len(cheap), 2, replace=False)
            if cheap[i][1] == cheap[j][1]:
                continue
            e = flip([cheap[i][1:], cheap[j][1:]])
            tried += 1
            within += e < GAP
            ratio.append(e / (cheap[i][0] + cheap[j][0]))
        print(f'{tried} random pairs of those moves, both enforced: {within} have a witness within one root gap; '
              f'joint excess / sum of the two: median {np.median(ratio):.2f}')

    # single assignments, for scale: facility fa held at location i
    if CELLS:
        ex = np.zeros((n, n))
        for i in range(n):
            for fa in range(n):
                q = p.copy()
                r = loc[fa]
                q[[r, i]] = q[[i, r]]

                def allowed(q, i=i):
                    ok = np.ones((n, n), bool)
                    ok[i, :] = False
                    ok[:, i] = False
                    return ok
                ex[i, fa] = cost(descent(a, bs, q, allowed)) - best
        within = ex < GAP
        rows, cols = within.sum(axis=1), within.sum(axis=0)
        print(f'\nsingle assignments: {within.sum()} of {n * n} have a witness within one root gap; per location '
              f'min {rows.min()} median {int(np.median(rows))} max {rows.max()}; per facility min {cols.min()} '
              f'median {int(np.median(cols))} max {cols.max()}')
        print(f'fewest: location {rows.argmin()} ({rows.min()}), facility {cols.argmin()} ({cols.min()}); next facilities '
              + ' '.join(f'{c}:{cols[c]}' for c in np.argsort(cols)[1:6]))
        if n == 80:
            print(f'location 6 (the row branched at the root): {rows[6]} of 80 children with a witness within the gap')
        print('if the root gap were this fraction of today\'s: children within it on the best location, on the best '
              'facility, and cluster moves within it')
        moves = np.array([e for e, _, _ in flips])
        for frac in (1, 0.75, 0.5, 0.35, 0.25, 0.15, 0.1, 0.05):
            w = ex < frac * GAP
            print(f'  {frac:4.2f} (gap {100 * frac * GAP / best:.2f}%): {w.sum(axis=1).min():2d} {w.sum(axis=0).min():2d} '
                  f'{(moves < frac * GAP).sum():3d} of {len(moves)}')


if __name__ == '__main__':
    main()
