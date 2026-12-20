"""Location clusters and a binary dendrogram for a tai*b instance.

  python3 -I geom.py N OUTDIR

Clusters: components of the graph joining locations at distance <= one tenth of the
largest distance (the rule of grouped/design.py). Writes clusters.txt (cluster id per
location) and sets.txt: first the clusters, then every other node of a single-linkage
dendrogram refined below the clusters (sets.txt line k = set k of pair_probe)."""
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]


def read(n):
    t = (ROOT / f'qaplib/tai{n}b.dat').read_text().split()
    v = np.array(t[1:1 + 2 * n * n], dtype=float)
    return v[:n * n].reshape(n, n), v[n * n:].reshape(n, n)


def components(d, thr):
    n = len(d)
    cl = -np.ones(n, int)
    k = 0
    for s in range(n):
        if cl[s] >= 0:
            continue
        stack = [s]
        cl[s] = k
        while stack:
            i = stack.pop()
            for j in np.nonzero((d[i] <= thr) & (cl < 0))[0]:
                cl[j] = k
                stack.append(j)
        k += 1
    return cl


def dendrogram(d):
    """Single linkage; returns the merged sets in merge order (sizes 2..n)."""
    n = len(d)
    sets = [[i] for i in range(n)]
    out = []
    while len(sets) > 1:
        best = None
        for x in range(len(sets)):
            for y in range(x + 1, len(sets)):
                h = d[np.ix_(sets[x], sets[y])].min()
                if best is None or h < best[0]:
                    best = (h, x, y)
        h, x, y = best
        merged = sorted(sets[x] + sets[y])
        sets = [s for k, s in enumerate(sets) if k not in (x, y)] + [merged]
        out.append((h, merged))
    return out


def main():
    n = int(sys.argv[1])
    out = Path(sys.argv[2])
    a, b = read(n)
    d = (a + a.T) / 2
    cl = components(d, d.max() / 10)
    k = cl.max() + 1
    groups = [list(np.nonzero(cl == c)[0]) for c in range(k)]
    inter = min(d[np.ix_(groups[x], groups[y])].min() for x in range(k) for y in range(x + 1, k)) if k > 1 else 0
    diam = max(d[np.ix_(g, g)].max() for g in groups)
    print(f'tai{n}b: {k} clusters, sizes {[len(g) for g in groups]}, largest diameter {diam:.0f}, '
          f'smallest gap {inter:.0f}, largest distance {d.max():.0f}')
    for g in groups:
        print('  ', ' '.join(map(str, g)))
    out.mkdir(parents=True, exist_ok=True)
    (out / 'clusters.txt').write_text(' '.join(map(str, cl)) + '\n')
    sets = [g for g in groups]
    for h, s in dendrogram(d):
        if len(s) < n and s not in sets:
            sets.append(s)
    (out / 'sets.txt').write_text('\n'.join(' '.join(map(str, s)) for s in sets) + '\n')
    f = b + b.T
    nz = np.sort(f[np.triu_indices(n, 1)])[::-1]
    print(f'  flow pairs: {int((nz > 0).sum())} of {len(nz)} nonzero, top 10% carry {nz[:len(nz) // 10].sum() / nz.sum():.0%}')


if __name__ == '__main__':
    main()
