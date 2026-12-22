import sys, numpy as np
def read(path):
    t = open(path).read().split(); n = int(t[0]); v = np.array(t[1:1+2*n*n], dtype=np.int64)
    return n, v[:n*n].reshape(n,n), v[n*n:].reshape(n,n)
n, A, B = read('/home/user/cognac/qaplib/tai80b.dat')
t = open('/home/user/cognac/QAPSOLN/tai80b.sln').read().split(); ref = int(t[1]); best = np.array(t[2:2+n], dtype=int)-1
cost = lambda p: int((A * B[np.ix_(p,p)]).sum())
assert cost(best) == ref
def deltas(p):
    f = cost(p); D = np.zeros((n,n), dtype=np.int64)
    for r in range(n):
        for s in range(r+1,n):
            q = p.copy(); q[r], q[s] = q[s], q[r]
            D[r,s] = D[s,r] = cost(q) - f
    return D
def descend(p):
    p = p.copy()
    while True:
        D = deltas(p); r, s = np.unravel_index(D.argmin(), D.shape)
        if D[r,s] >= 0: return p
        p[r], p[s] = p[s], p[r]
cl = [range(0,3), range(3,13), range(13,33), range(33,43), list(range(43,61))+[71,72,73], range(61,71), range(74,80)]
cof = np.zeros(n, dtype=int)
for k, c in enumerate(cl):
    for i in c: cof[i] = k
inv = lambda p: np.argsort(p)      # location of each facility
for line in open(sys.argv[1]):
    w = line.split()
    if w[0] != 'PERM': continue
    a, mode, f = int(w[1]), int(w[2]), int(w[3]); p = np.array(w[4:], dtype=int)
    assert cost(p) == f
    D = deltas(p); imp = D[np.triu_indices(n,1)]
    q = descend(p)
    moved = (cof[inv(p)] != cof[inv(best)]).sum()
    print(f"a={a} mode={mode} excess {100*(f-ref)/ref:.4f}% hamming {(p!=best).sum()} facilities in another cluster {moved}; "
          f"improving exchanges {(imp<0).sum()} (best {100*imp.min()/ref:.4f}%, with location 6: {(D[6]<0).sum()}); "
          f"2-opt descent ends at excess {100*(cost(q)-ref)/ref:.4f}% hamming {(q!=best).sum()} facility at 6: {q[6]}")
