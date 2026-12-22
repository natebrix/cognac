"""Combinatorial only: within-cluster exchanges at the best known permutation. How many cost
less than a given gap (percent of the best known value)? These are the permutations a tree
must still tell apart after every membership is decided, if its bound has that gap there.

  python3 within.py tai30b 0.025 0.05 0.1 ... [frac=0.1 via MEMBERSHIP_FRAC]"""
import os
import sys
import numpy as np
import mlib

name = sys.argv[1]
A, B = mlib.read_instance(name)
opt, p = mlib.read_solution(name)
n = len(A)
cl = mlib.clusters(A, float(os.environ.get("MEMBERSHIP_FRAC", "0.1")))
lab = np.empty(n, int)
for c, rows in enumerate(cl):
    lab[rows] = c
Bp = B[np.ix_(p, p)]
d_in, d_out = [], []
for i in range(n):
    for k in range(i + 1, n):
        q = np.arange(n)
        q[i], q[k] = k, i
        d = float((A * Bp[np.ix_(q, q)]).sum() - opt)
        (d_in if lab[i] == lab[k] else d_out).append(d)
d_in, d_out = np.array(d_in), np.array(d_out)
print(f"{name}: clusters {[len(c) for c in cl]}; {len(d_in)} within-cluster exchanges, {len(d_out)} across")
print(f"  cheapest within {100 * d_in.min() / opt:.4f}%  median within {100 * np.median(d_in) / opt:.3f}%   "
      f"cheapest across {100 * d_out.min() / opt:.4f}%  median across {100 * np.median(d_out) / opt:.3f}%")
for g in sys.argv[2:]:
    t = float(g) / 100 * opt
    print(f"  gap {g}%: within-cluster exchanges below it {(d_in < t).sum()}, across {(d_out < t).sum()}")
