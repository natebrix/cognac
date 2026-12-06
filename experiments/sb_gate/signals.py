"""Node by node, how well does a cheap signal known when a node branches predict the work under it? On closed
trees, where that work is exact (the *_law.tsv files sko49_law.py writes for closed runs): least squares of
ln(work under the node) on the relative gap, then on the gap with each other signal added (the node's own CPU,
which is long when its first solve gave up and its cut phase ran long; what the cut phase gained over the
first solve; the children it creates).

  python3 -I experiments/sb_gate/sko49_law.py infra/phase1/runs/sko42-261202-base   # writes sko42-261202-base_law.tsv
  python3 -I experiments/sb_gate/signals.py experiments/sb_gate/sko42-261202-base_law.tsv
"""
import math
import sys


def ols(X, y):
    """least squares with an intercept: coefficients, R2, rms residual"""
    k = len(X[0]) + 1
    A = [[1.0] + list(x) for x in X]
    AtA = [[sum(a[i] * a[j] for a in A) for j in range(k)] for i in range(k)]
    Aty = [sum(a[i] * yy for a, yy in zip(A, y)) for i in range(k)]
    # Gauss-Jordan
    M = [row[:] + [b] for row, b in zip(AtA, Aty)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]
        if abs(M[c][c]) < 1e-12:
            return None, float("nan"), float("nan")
        for r in range(k):
            if r != c:
                f = M[r][c] / M[c][c]
                M[r] = [a - f * b for a, b in zip(M[r], M[c])]
    beta = [M[i][k] / M[i][i] for i in range(k)]
    pred = [sum(b * a for b, a in zip(beta, row)) for row in A]
    my = sum(y) / len(y)
    ss = sum((a - b) ** 2 for a, b in zip(y, pred))
    st = sum((a - my) ** 2 for a in y)
    return beta, 1 - ss / st, math.sqrt(ss / len(y))


def main():
    rows = []
    with open(sys.argv[1]) as f:
        head = f.readline().split()
        for ln in f:
            r = dict(zip(head, ln.rstrip("\n").split("\t")))
            rows.append(r)
    fl = lambda v: None if v in ("None", "-", "") else float(v)
    for d in sorted({int(r["depth"]) for r in rows}):
        h = [r for r in rows if int(r["depth"]) == d and float(r["W_cpu"]) > 0]
        if len(h) < 20:
            continue
        y = [math.log(float(r["W_cpu"])) for r in h]
        gap = [float(r["relgap"]) for r in h]
        own = [math.log(max(float(r["own_cpu"]), 1e-3)) for r in h]
        gain = [(fl(r["cut"]) - fl(r["dnn"])) if fl(r["cut"]) is not None and fl(r["dnn"]) is not None else 0.0
                for r in h]
        kids = [float(r["kids"]) if r["kids"] not in ("None", "-") else 0.0 for r in h]
        out = []
        for name, X in (("gap", [(g,) for g in gap]),
                        ("gap + ln own CPU", list(zip(gap, own))),
                        ("gap + cut gain", list(zip(gap, gain))),
                        ("gap + children", list(zip(gap, kids))),
                        ("ln own CPU alone", [(o,) for o in own])):
            b, r2, rms = ols(X, y)
            out.append(f"{name} R2 {r2:.2f} (x{math.exp(rms):.1f})")
        print(f"depth {d} ({len(h)} nodes): " + "; ".join(out))


if __name__ == "__main__":
    main()
