#!/usr/bin/env python3
"""What are the distant near-optimal memberships? For each ILS run's best permutation: the
table of facilities by (reference cluster, cluster in the run's permutation), and how many
pairs of facilities that share a cluster in the reference still share one.

  far.py NAME WORKDIR RUNSFILE
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import load, cost

name, W, runs = sys.argv[1:4]
n, A, B = load(name)
p = np.loadtxt(f"{W}/{name}.ref", dtype=int)
cl = np.loadtxt(f"{W}/{name}.cl", dtype=int)
K = cl.max() + 1
ref = cost(A, B, p)
fcl = cl[np.argsort(p)]
together = fcl[:, None] == fcl[None, :]
iu = np.triu_indices(n, 1)
print(f"{name}: cluster sizes {np.bincount(cl).tolist()}; pairs of facilities together in the reference: {int(together[iu].sum())} of {len(iu[0])}")
for l in open(runs):
    r = l.split()
    c, q = int(r[0]), np.array(r[2:], dtype=int)
    assert cost(A, B, q) == c
    qcl = cl[np.argsort(q)]
    ham = int((qcl != fcl).sum())
    tq = qcl[:, None] == qcl[None, :]
    kept = int((together & tq)[iu].sum())
    conf = np.zeros((K, K), dtype=int)
    for a in range(n):
        conf[fcl[a], qcl[a]] += 1
    print(f"\nexcess {c - ref:,} ({100 * (c - ref) / ref:.3f}%), Hamming {ham}; pairs still together {kept} of {int(together[iu].sum())}")
    print("  rows: reference cluster of the facility; columns: its cluster here")
    for k in range(K):
        print("   ", " ".join(f"{x:3d}" for x in conf[k]))
