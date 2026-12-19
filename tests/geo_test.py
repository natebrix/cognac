"""Compare each production packet certificate with every compatible permutation."""
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile

from brute_force import DEFAULT_SOLVER, make_instance, write_dat
from rcbound_integration import PARAMS, check_tree, enumerate_all, pairs


def check(tmp, side):
    # At a diameter of 20, locations 0 and 2 are connected through location 1.
    coords = (0, 2, 4, 11, 14, 17, 20)
    a = [[abs(i-j) for j in coords] for i in coords]
    _, b, _ = make_instance('asymB', 7, random.Random(26))
    costs = enumerate_all(a, b, None)
    write_dat(tmp/'x.dat', a, b, None)
    params = PARAMS.format(side=side, parent=0, child=0)
    (tmp/'x.par').write_text(params.replace('[settings]', '[settings]\ndnn.beta = 0.21\ndnn.packet_geo = 1'))
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1',
               QAP_NODE_TRACE=str(tmp/'nodes'), QAP_DNN_TRACE=str(tmp/'dnn'))
    output = subprocess.check_output([DEFAULT_SOLVER, '-p', 'x.par', '-u', '10000', '-s', 'none.sym',
                                      'x.dat'], cwd=tmp, env=env, text=True)
    found = re.findall(r'New objective value:\s*([-0-9.eE+]+)', output)
    assert '---- RESULTS ----' in output and float(found[-1]) == min(costs.values())
    nodes = check_tree((tmp/'nodes').read_text(), costs)
    by_fixes = {frozenset(pairs(k)): v for k, v in nodes.items()}
    seen = set()
    kinds = set()
    for line in (tmp/'dnn').read_text().splitlines():
        fixed = frozenset(tuple(map(int, f.split(':'))) for f in line.split(' | ')[0].split()[5:])
        assert fixed not in seen and fixed in by_fixes
        seen.add(fixed)
        if ' | geo ' not in line:
            continue
        _, group = line.split(' | geo ')
        info, ids = group.split(' ids ')
        kind, *fields = info.split()
        values = dict(zip(fields[::2], fields[1::2]))
        assert values['line'] == by_fixes[fixed][9]
        axis, index = values['line'][0], int(values['line'][1:])
        members = set(map(int, ids.split()))
        assert len(members) == int(values['tested']) >= 2
        assert 0 < int(values['iters']) <= 200
        bound = float(values['lb'])
        exact = min(cost for p, cost in costs.items() if all(p[i] == j for i, j in fixed)
                    and (p[index] if axis == 'r' else p.index(index)) in members)
        assert bound <= exact, (line, exact)
        hit = bound > float(values['target'])
        assert int(values['removed']) == (len(members) if hit else 0)
        for i in members:
            cell = (index, i) if axis == 'r' else (i, index)
            assert ((fixed | {cell}) in by_fixes) != hit
        kinds.add((kind, axis, hit))
    assert len(seen) == sum(v[4] != '-' for v in nodes.values())
    return kinds


if __name__ == '__main__':
    coverage = set()
    for side in (0, 1):
        with tempfile.TemporaryDirectory() as d:
            coverage.update(check(Path(d), side))
    assert {'region', 'cell'} == {k for k, _, _ in coverage}
    assert {'r', 'c'} == {a for _, a, _ in coverage}
    assert {True, False} == {hit for _, _, hit in coverage}
    print('PASS geographic packets against all 7! permutations, both cut orientations', sorted(coverage))
