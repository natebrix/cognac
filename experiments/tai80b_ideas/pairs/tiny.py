"""Check certified bounds of pair / membership dichotomy nodes against exact
constrained minima over all 8! permutations of a seeded clustered instance.

Run in a scratch directory that holds ../latest/bnbdrv, ../pair_probe and
../records/30.par (see README.md)."""
from itertools import permutations
import os
from pathlib import Path
import subprocess
import sys

import numpy as np

n = 8
cl = np.array([0, 0, 0, 1, 1, 1, 2, 2])
sets = [[0, 1, 2], [3, 4, 5], [6, 7], [0, 1, 2, 3], [2, 5, 6]]


def main():
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    rng = np.random.default_rng(seed)
    centre = np.array([[0, 0], [300, 40], [120, 280]])
    pts = centre[cl] + rng.integers(-25, 25, (n, 2))
    a = np.rint(np.sqrt(((pts[:, None] - pts[None]) ** 2).sum(-1))).astype(int)
    b = (rng.random((n, n)) < 0.5) * rng.integers(1, 100, (n, n)) ** 2
    np.fill_diagonal(b, 0)
    np.savetxt('tiny.dat', np.vstack((a, b)), fmt='%d', header='8', comments='')
    v = np.array(list(permutations(range(n))))          # v[p, i]: facility at location i
    val = (a * b[v[:, :, None], v[:, None, :]]).sum(axis=(1, 2))
    best = int(val.min())
    Path('8.txt').write_text('0 1 2\n3 4 5\n6 7\n0 1 2 3\n')
    par = Path('../records/30.par').read_text().replace('30.txt', '8.txt')
    Path('8.par').write_text(par.replace('cut.cp_iters = 250', 'cut.cp_iters = 60'))
    Path('warm').mkdir(exist_ok=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', QAP_DNN_WARM_DIR=str(Path('warm').absolute()))
    with open('log', 'w') as log:
        subprocess.run(['../latest/bnbdrv', '-p', '8.par', '-u', str(best + 1), '-d', '0',
                        '-o', 'root.state', 'tiny.dat'], env=env, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    Path('clusters.txt').write_text(' '.join(map(str, cl)) + '\n')
    Path('sets.txt').write_text('\n'.join(' '.join(map(str, s)) for s in sets) + '\n')
    pos = np.argsort(v, axis=1)                          # pos[p, a]: location of facility a
    clu = cl[pos]
    requests, feasible = [], []
    for t in range(400):
        k = int(rng.integers(1, 5))
        ok = np.ones(len(v), bool)
        tokens = []
        for _ in range(k):
            kind = 'SDIOF'[int(rng.integers(0, 5 if t % 4 == 0 else 4))]
            if kind in 'SD' and rng.random() < 0.5:     # relative to a set's bipartition
                x, y = rng.choice(n, 2, replace=False)
                p = int(rng.integers(len(sets)))
                side = np.isin(pos, sets[p])
                ok &= (side[:, x] == side[:, y]) == (kind == 'S')
                y = f'{y}:{p}'
            elif kind in 'SD':
                x, y = rng.choice(n, 2, replace=False)
                ok &= (clu[:, x] == clu[:, y]) == (kind == 'S')
            elif kind in 'IO':
                x, y = int(rng.integers(n)), int(rng.integers(len(sets)))
                ok &= np.isin(pos[:, x], sets[y]) == (kind == 'I')
            else:
                x, y = int(rng.integers(n)), int(rng.integers(n))   # location x gets facility y
                ok &= v[:, x] == y
            tokens.append(f'{kind}:{x}:{y}')
        requests.append(f'node t{t} 40 ' + ' '.join(tokens))
        feasible.append(ok)
    # cutoff far above so that no bound stops early
    out = subprocess.check_output(['../pair_probe', 'tiny.dat', 'root.state', str(10 * best),
                                   'clusters.txt', 'sets.txt'],
                                  input='node root 40\n' + '\n'.join(requests) + '\n', text=True, env=env)
    lines = [x.split() for x in out.splitlines() if x.startswith('node ')]
    root = float(lines[0][3])
    assert root <= best, (root, best)
    tight = moved = empty = 0
    worst = 0.0
    for line, ok, req in zip(lines[1:], feasible, requests):
        lb = float(line[3])
        if not ok.any():
            empty += 1          # any value is valid for an empty node
            continue
        exact = val[ok].min()
        assert lb <= exact + 1e-6, (req, lb, exact)
        moved += lb > root + 1e-6 * abs(root)
        if exact > best:
            worst = max(worst, (exact - lb) / (exact - root))
            tight += (exact - lb) <= 0.1 * (exact - root)
    print(f'PASS seed {seed}: optimum {best}, root bound {root:.1f}, {len(requests) - empty} nonempty nodes '
          f'valid ({empty} empty), {moved} above the root bound, {tight} within 10% of their exact '
          f'gain, worst shortfall {worst:.2f} of the exact gain')


if __name__ == '__main__':
    main()
