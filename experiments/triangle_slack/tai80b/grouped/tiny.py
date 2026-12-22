"""Exercise the native certificate against all 8! permutations in a scratch build."""
from itertools import permutations
import os
from pathlib import Path
import subprocess

import numpy as np


def main():
    d = Path('n8')
    (d / 'warm').mkdir(parents=True)
    rng = np.random.default_rng(2)
    n = 8
    a = rng.integers(1, 100, (n, n))
    a = a + a.T
    b = rng.integers(1, 500, (n, n))
    np.fill_diagonal(a, 0)
    np.fill_diagonal(b, 0)
    np.savetxt('tiny.dat', np.vstack((a, b)), fmt='%d', header='8', comments='')
    v = np.array(list(permutations(range(n))))
    val = (a * b[v[:, :, None], v[:, None, :]]).sum(axis=(1, 2))
    u = int(val.min()) + 1
    Path('8.txt').write_text('0 1 2\n4 5 6\n3 4 5\n0 1 2 3\n')
    par = Path('30.par').read_text().replace('30.txt', '8.txt')
    Path('8.par').write_text(par.replace('cut.cp_iters = 250', 'cut.cp_iters = 50'))
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', QAP_DNN_WARM_DIR=str((d/'warm').absolute()))
    with (d / 'log').open('w') as log:
        subprocess.run(['latest/bnbdrv', '-p', '8.par', '-u', str(u), '-d', '0',
                        '-o', 'n8/root.state', 'tiny.dat'], env=env, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    state = d / 'root.state'
    for depth in range(3):
        if depth:
            child = d / f'depth{depth}.state'
            with (d / 'log').open('a') as log:
                subprocess.run(['latest/bnbdrv', '-p', '8.par', '-d', str(depth),
                                '-r', state, '-o', child, 'tiny.dat'], env=env, stdout=log,
                               stderr=subprocess.STDOUT, check=True)
            state = child
        warm, = (x for x in state.read_text().splitlines() if x.startswith('warm '))
        fixed = list(map(int, warm.split()[2:n+2]))
        rows = [i for i, j in enumerate(fixed) if j < 0]
        cols = [j for j in range(n) if j not in fixed]
        assert len(rows) == len(cols) == n-depth
        feasible = np.all((np.array(fixed) == -1) | (v == fixed), axis=1)
        check(state, rows, cols, v[feasible], val[feasible], u-.95, rng, env)


def check(state, rows, cols, v, val, cutoff, rng, env):
    cells = set()
    requests = []
    for row, lines, members in [(False, cols, rows), (True, rows, cols)]:
        for j in lines:
            for k in range(1, len(members)+1):
                ids = sorted(rng.choice(members, k, replace=False))
                tag = ('row-' if row else 'col-') + f'{j}-{k}'
                cells.update((tag, j, i) if row else (tag, i, j) for i in ids)
                requests.append(' '.join(map(str, [tag, j, 10, 0, *ids])))
    res = subprocess.check_output(['./group_probe', 'tiny.dat', state, str(cutoff)],
                                  input='\n'.join(requests)+'\n', text=True, env=env)
    total = len(cells)
    closed = 0
    for line in res.splitlines():
        if line.startswith('member '):
            _, tag, i, j, lb = line.split()
            cells.remove((tag, int(i), int(j)))
            exact = val[v[:, int(i)] == int(j)].min()
            assert float(lb) <= exact, (i, j, lb, exact)
            closed += float(lb) > cutoff
    assert not cells
    print('PASS', state, len(requests), 'groups', total, 'bounds tested', closed, 'above cutoff')


if __name__ == '__main__':
    main()
