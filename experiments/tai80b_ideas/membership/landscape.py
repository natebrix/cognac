"""Combinatorial only (no bound): how sharply does the cost separate cluster memberships?
At the best known permutation, for every pair of facilities in different clusters, the cost
change of exchanging them (their memberships swap; no re-optimisation, so an upper bound on
the cheapest way to make that membership change), and per facility the cheapest exchange that
moves it to another cluster. Compared with a gap G given in percent of the best known value.

  python3 landscape.py tai80b 2.0 [0.09]    (G: the root gap; the cluster threshold as a fraction)"""
import sys
import numpy as np
import mlib

name, G = sys.argv[1], float(sys.argv[2])
A, B = mlib.read_instance(name)
opt, p = mlib.read_solution(name)
n = len(A)
cl = mlib.clusters(A, float(sys.argv[3]) if len(sys.argv) > 3 else 0.1)
lab = np.empty(n, int)
for c, rows in enumerate(cl):
    lab[rows] = c
D = A
Bp = B[np.ix_(p, p)]            # flows between locations at the best known
assert abs((D * Bp).sum() - opt) < 1e-6


def delta(i, k):                # exchange the facilities at locations i and k
    q = np.arange(n)
    q[i], q[k] = k, i
    return float((D * Bp[np.ix_(q, q)]).sum() - opt)


F = Bp.sum(0) + Bp.sum(1)       # facility flow, by location
pairs = sorted((delta(i, k), i, k) for i in range(n) for k in range(i + 1, n) if lab[i] != lab[k])
d = np.array([x[0] for x in pairs])
gap = G / 100 * opt
print(f"{name}: clusters {[len(c) for c in cl]}, {len(pairs)} cross-cluster exchanges, gap G = {G}% = {gap:.0f}")
for f in (0.05, 0.1, 0.25, 0.5, 1.0):
    print(f"  exchanges costing < {f:4.2f} G: {(d < f * gap).sum():5d}   (< 0: {(d < 0).sum()})")
cheapest = np.full(n, np.inf)
for x, i, k in pairs:
    cheapest[i] = min(cheapest[i], x)
    cheapest[k] = min(cheapest[k], x)
order = np.argsort(-F)
soft = cheapest < gap
print(f"  facilities whose membership can change for < G: {soft.sum()} of {n}; for < G/10: {(cheapest < gap / 10).sum()}")
print(f"  flow share of the facilities that cannot (membership worth > G each): {F[~soft].sum() / F.sum():.3f}")
print("  facility flow rank -> cheapest membership change / G:",
      " ".join(f"{cheapest[i] / gap:.2f}" for i in order))
# a greedy set of disjoint cheap exchanges: with t of them below G in total, the classes within
# G of the best known number at least the subsets whose costs add up below G (additivity assumed)
used, picks = set(), []
for x, i, k in pairs:
    if i not in used and k not in used and x < gap:
        used |= {i, k}
        picks.append(x)
picks = np.array(sorted(picks))
cnt = {0.0: 1}
for x in picks:                 # subset-sum count on a grid of G/200
    step = gap / 200
    new = dict(cnt)
    for s, c in cnt.items():
        t = s + max(x, 0.0)
        if t < gap:
            key = round(t / step) * step
            new[key] = new.get(key, 0) + c
    cnt = new
print(f"  disjoint exchanges each < G: {len(picks)}; subsets with total < G (if additive): {sum(cnt.values()):.3g}")
