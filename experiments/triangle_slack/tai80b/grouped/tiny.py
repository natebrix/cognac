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
    cells = set()
    requests = []
    for j in range(n):
        for k in range(1, n+1):
            ids = sorted(rng.choice(n, k, replace=False))
            tag = f'{j}-{k}'
            cells.update((tag, i, j) for i in ids)
            requests.append(' '.join(map(str, [tag, j, 10, 0, *ids])))
    res = subprocess.check_output(['./group_probe', 'tiny.dat', 'n8/root.state', str(u-.95)],
                                  input='\n'.join(requests)+'\n', text=True, env=env)
    total = len(cells)
    closed = 0
    for line in res.splitlines():
        if line.startswith('member '):
            _, tag, i, j, lb = line.split()
            cells.remove((tag, int(i), int(j)))
            exact = val[v[:, int(i)] == int(j)].min()
            assert float(lb) <= exact, (i, j, lb, exact)
            closed += float(lb) > u-.95
    assert not cells
    print('PASS', len(requests), 'groups', total, 'bounds tested', closed, 'above cutoff')


if __name__ == '__main__':
    main()
