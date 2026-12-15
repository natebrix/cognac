"""Geometry and fixed-cardinality cut tests, all zero-based, Python 3.10+.

The flow cut is an auxiliary problem. All ranks are ranks by crossing flow,
with the published QAP permutation used to identify a comparison set.
"""
from itertools import combinations
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def load(n):
    size, *data = map(int, (ROOT / f"qaplib/tai{n}b.dat").read_text().split())
    m, value, *perm = map(int, (ROOT / f"QAPSOLN/tai{n}b.sln").read_text().split())
    assert size == m == n and len(data) == 2*n*n and min(data) >= 0
    assert sorted(perm) == list(range(1, n+1))
    p = [j-1 for j in perm]
    a = [data[i:i+n] for i in range(0, n*n, n)]
    b = [data[i:i+n] for i in range(n*n, 2*n*n, n)]
    assert all(a[i][i] == b[i][i] == 0 for i in range(n))
    assert all(a[i][j] == a[j][i] for i, j in combinations(range(n), 2))
    f = [[x+y for x, y in zip(row, col)] for row, col in zip(b, zip(*b))]
    assert sum(a[i][j]*f[p[i]][p[j]] for i, j in combinations(range(n), 2)) == value
    return a, f, p, value


def linkage(a, vertices):
    """Kruskal forest. Each snapshot follows all links at a given distance."""
    groups = {i: frozenset([i]) for i in vertices}
    history = {}
    for d, i, j in sorted((a[i][j], i, j) for i, j in combinations(vertices, 2)):
        if groups[i] != groups[j]:
            merged = groups[i] | groups[j]
            for u in merged:
                groups[u] = merged
            history[d] = sorted(set(groups.values()), key=lambda s: (len(s), min(s)))
    return history


def crossing(f, chosen):
    return sum(f[i][j] for i in chosen for j in range(len(f)) if j not in chosen)


def below(f, k, cap):
    """Return every k-set of crossing flow <= cap, with exact integer pruning."""
    def visit(cost, chosen, options):
        # cost is the cut of the partial set. d_i is its change on adding i,
        # namely degree(i) minus twice i's flow to the partial set.
        r = k - len(chosen)
        if r == 0:
            if cost <= cap:
                yield cost, tuple(sorted(chosen))
            return
        # When r vertices join, each new internal edge contributes -2*f_ij.
        # Give each endpoint the r-1 largest available discounts independently.
        # This underestimates the change for every particular completion.
        prices = []
        for i, d in options:
            links = sorted((f[i][j] for j, _ in options if j != i), reverse=True)
            prices.append((d - sum(links[:r-1]), i, d))
        prices.sort()
        # A candidate must fit even alongside the cheapest r-1 prices,
        # allowing its own price to be counted twice in this relaxation.
        base = cost + sum(price for price, _, _ in prices[:r-1])
        alive = [(i, d) for price, i, d in prices if base + price <= cap]
        for t in range(len(alive) - r + 1):
            i, d = alive[t]
            rest = [(j, x - 2*f[i][j]) for j, x in alive[t+1:]]
            yield from visit(cost+d, chosen+[i], rest)

    return sorted(visit(0, [], [(i, sum(row)) for i, row in enumerate(f)]))


def describe_cut(f, p, group):
    n, k = len(f), len(group)
    s = {p[i] for i in group}
    reference = crossing(f, s)
    # One swap supplies a feasible alternative for each excluded member.
    # Retaining all sets through the worst of these feasible cuts guarantees
    # all exclusion minima. Include the reference too to establish its rank.
    swaps = [min(crossing(f, s - {i} | {j}) for j in range(n) if j not in s) for i in s]
    cap = max(reference, max(swaps))
    candidates = below(f, k, cap)
    assert (reference, tuple(sorted(s))) in candidates and len(candidates) >= 2
    assert all(value == crossing(f, set(t)) for value, t in candidates)
    rank = 1 + sum(value < reference for value, _ in candidates)
    print(f"  rows {sorted(group)}  facilities {sorted(s)}")
    print(f"  crossing {reference:,}  rank {rank} of {comb(n,k):,}  "
          f"minimum {candidates[0][0]:,} {list(candidates[0][1])}  second {candidates[1][0]:,}")
    for i in sorted(s):
        v, t = next(pair for pair in candidates if i not in pair[1])
        print(f"  min without {i:2}  {v:,}  excess {v-candidates[0][0]:,}  {list(t)}")


def describe(n):
    a, f, p, value = load(n)
    history = linkage(a, range(n))
    steps = list(history)
    lo, hi = max(zip(steps, steps[1:]), key=lambda z: z[1]-z[0])
    groups = history[lo]
    print(f"tai{n}b  reference {value:,}  distinct sorted rows "
          f"A {len(set(tuple(sorted(row)) for row in a))}  "
          f"B+B^T {len(set(tuple(sorted(row)) for row in f))}")
    print(f"  positive flow pairs {sum(x > 0 for row in f for x in row)/(n*(n-1)):.2%}  "
          f"two-way degree range {min(map(sum,f)):,} to {max(map(sum,f)):,}")
    print(f"  largest MST step {lo} to {hi}  sizes {[len(g) for g in groups]}")
    for group in groups:
        diam = max(a[i][j] for i in group for j in group)
        nearest = min(a[i][j] for i in group for j in range(n) if j not in group)
        sums = [sum(a[i]) for i in group]
        print(f"  size {len(group):2}  diameter {diam:3}  closest outside {nearest:3}  "
              f"row sums {min(sums):,} to {max(sums):,}")
    describe_cut(f, p, groups[0])
    if n == 100:
        # Exploratory refinement of the smallest group, splitting at its last link.
        inside = linkage(a, groups[0])
        core = list(inside.values())[-2][-1]
        print(f"  split at {max(inside)}  larger component")
        describe_cut(f, p, core)


if __name__ == "__main__":
    for size in (60, 80, 100):
        describe(size)
