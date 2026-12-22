#!/usr/bin/env python3
"""poolscale.py DATA STATE: max |L| of the lifted objective without and with a state's pooled rows priced in
(dnn_pool_bound's L_add at the root's dimension), i.e. the ADMM scale of a plain solve and of a frozen-pool solve."""
import sys, numpy as np
dat = open(sys.argv[1]).read().split()
n = int(dat[0]); v = np.array(dat[1:1 + 2 * n * n], float)
A, B = v[:n * n].reshape(n, n), v[n * n:].reshape(n, n)
t = open(sys.argv[2]).read()
i = t.find("P1/"); pool = t[i:].split()[0]
f = pool.split("/")
side, nr, nc = int(f[1]), int(f[2]), int(f[4])
regs = [[int(x) for x in r.split(",")] for r in f[3].split(";")[:nr]]
cuts = f[5].split(";")[:nc]
SG = [(1, -1, -1), (1, -1, 1), (1, 1, -1), (1, 1, 1)]; KK = [-1, 0, 0, 1]
M = np.zeros((nr, n, n)); D = np.zeros((nr, n)); h = 0.0; summu = 0.0; sizes = {}
for c in cuts:
    p = c.split(","); typ, reg, b, mu = int(p[0]), int(p[1]), int(p[2]), float(p[3]); mem = [int(x) for x in p[4:]]
    if 0 <= typ <= 3 and len(mem) == 3: sgn, k = SG[typ], KK[typ]
    else: sgn = [(-1 if x < 0 else 1) for x in mem]; mem = [(-x - 1 if x < 0 else x) for x in mem]; k = b
    sizes[len(mem)] = sizes.get(len(mem), 0) + 1; summu += mu; h += mu * (k * (k + 1) // 2)
    for x in range(len(mem)):
        D[reg, mem[x]] += mu * (k if sgn[x] > 0 else -(k + 1))
        for y in range(x + 1, len(mem)):
            w = (-mu if sgn[x] * sgn[y] > 0 else mu) / 2
            M[reg, mem[x], mem[y]] += w; M[reg, mem[y], mem[x]] += w
inreg = np.zeros((nr, n), bool)
for s, r in enumerate(regs): inreg[s, r] = True
X, Y = (A, B) if side == 0 else (B, A)      # X: the region side's matrix
plain = add = both = 0.0
for a in range(n):
    for b in range(n):
        if a == b: continue
        P = 0.5 * (X[a, b] * Y + X[b, a] * Y.T)
        T = M[inreg[:, a] & inreg[:, b]].sum(0)
        plain = max(plain, np.abs(P).max()); add = max(add, np.abs(T).max()); both = max(both, np.abs(P + T).max())
dg = np.array([D[inreg[:, a]].sum(0) for a in range(n)])
Pd = np.outer(np.diag(X), np.diag(Y))
plain = max(plain, np.abs(Pd).max())
print(f"n {n} side {side} regions {nr} rows {nc} members {sorted(sizes.items())} sum mu {summu:.6g} hsum {h:.6g}")
print(f"max|L| plain {plain:.6g}  max|L_add| off-diagonal {add:.6g} diagonal {np.abs(dg).max():.6g}")
print(f"max|L + L_add| {max(both, np.abs(Pd + dg).max()):.6g}  ratio to plain {max(both, np.abs(Pd + dg).max()) / plain:.3f}")
