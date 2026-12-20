"""Rank dichotomies at a root from pair_probe's dump and write requests.

  python3 -I score.py N DIR TOP STEPS LINE [CTOP] > requests

DIR holds dump.txt, clusters.txt, sets.txt. Pair score: flow(a,b) s(1-s), s the moment of
"a and b in the same part", for the clusters (partition -1) and for every set's
bipartition. Membership score: flowdegree(a) z(1-z), z the moment of "a in set S".
CTOP > 0: also the top CTOP at cluster level only (tags cP, cM; the others fP, fM).
LINE (e.g. r22) is the line the solver branched on, - for none."""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geom import read  # noqa: E402


def load(n, d):
    cl = np.array((d / 'clusters.txt').read_text().split(), int)
    sets = [list(map(int, s.split())) for s in (d / 'sets.txt').read_text().splitlines() if s.strip()]
    t = np.array((d / 'dump.txt').read_text().split(), float)
    x = t[:n * n].reshape(n, n)
    s = t[n * n:].reshape(len(sets) + 1, n, n)       # s[0]: clusters, s[1 + p]: set p
    return x, s, cl, sets


def candidates(n, d, coarse=False):
    x, s, cl, sets = load(n, d)
    _, b = read(n)
    f = b + b.T
    k = cl.max() + 1
    parts = range(-1, 0 if coarse else len(sets))
    pairs = sorted(((f[p, q] * s[1 + t, p, q] * (1 - s[1 + t, p, q]), p, q, t, s[1 + t, p, q], f[p, q])
                    for t in parts for p in range(n) for q in range(p + 1, n)), reverse=True)
    deg = f.sum(axis=1)
    bits = []
    for t in range(k if coarse else len(sets)):
        z = x[sets[t]].sum(axis=0)
        bits += [(deg[p] * z[p] * (1 - z[p]), p, t, z[p], deg[p]) for p in range(n)]
    bits.sort(reverse=True)
    return pairs, bits, sets


def requests(n, d, top, steps, coarse, tag):
    """The top candidates, one per pair of facilities and one per facility."""
    pairs, bits, sets = candidates(n, d, coarse)
    seen = set()
    for sc, p, q, t, s, w in pairs:
        if (p, q) in seen:
            continue
        seen.add((p, q))
        part = '' if t < 0 else f':{t}'
        print(f'# {tag}P {p} {q} part {t} size {0 if t < 0 else len(sets[t])} s {s:.4f} flow {w:.0f} score {sc:.4g}')
        print(f'node {tag}P:{p}:{q}:{t}:S {steps} S:{p}:{q}{part}')
        print(f'node {tag}P:{p}:{q}:{t}:D {steps} D:{p}:{q}{part}')
        if len(seen) == top:
            break
    seen = set()
    for sc, p, t, z, w in bits:
        if p in seen:
            continue
        seen.add(p)
        print(f'# {tag}M {p} set {t} size {len(sets[t])} z {z:.4f} degree {w:.0f} score {sc:.4g}')
        print(f'node {tag}M:{p}:{t}:I {steps} I:{p}:{t}')
        print(f'node {tag}M:{p}:{t}:O {steps} O:{p}:{t}')
        if len(seen) == top:
            break


def main():
    n, d, top, steps, line = int(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    ctop = int(sys.argv[6]) if len(sys.argv) > 6 else 0
    print(f'node root {steps}')
    if ctop:
        requests(n, d, ctop, steps, True, 'c')      # cluster level
    requests(n, d, top, steps, False, 'f')          # every set of the dendrogram
    if line != '-':
        print(f'line A {steps} {line[0]} {line[1:]}')


if __name__ == '__main__':
    main()
