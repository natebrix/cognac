"""Audit the two non-root replays. Optional --replay uses the small-study scratch build."""
import argparse
import json
from itertools import product
from collections import Counter
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[3] / 'bench')]
from design import clusters, diag
from parallel import State

CUTOFF = 283315445.05
BRANCHES = (8, 12, 33)


def read(z, name):
    return [x.split() for x in z.read(name).decode().splitlines() if x.strip()]


def verify_masks(z, parents, active):
    """Reconstruct the requests from the archived nonnegative Y diagonals."""
    def marginal(path, fixed):
        data = json.loads(z.read('n35/' + path + '.json'))
        rows = [i for i in range(35) if i not in fixed]
        cols = [j for j in range(35) if j not in fixed.values()]
        assert len(rows) == len(cols) == data['size'] and len(data['diag']) == len(rows)**2
        return {(i, j): v for (i, j), v in zip(product(rows, cols), data['diag'])}

    def masks(name):
        return {x[0]: list(map(int, x[4:])) for x in read(z, f'n35/{name}/arms.txt')}

    x = list(map(int, (HERE.parents[3] / 'qaplib/tai35b.dat').read_text().split()))
    blocks = clusters([x[1+35*i:36+35*i] for i in range(35)])
    root = marginal('root', {})
    order = sorted(range(35), key=lambda j: (-root[19,j], j))
    assert [x[2] for x in parents] == [f'19:{order[k-1]}' for k in (1, 6, 11, 16, 21, 26, 31, 35)]
    y = marginal('row/y', {19: 26})
    free = [[i for i in block if i != 19] for block in blocks]
    home = {j: max(range(len(free)), key=lambda k: sum(y[i,j] for i in free[k])) for j in active}
    order = sorted(active, key=lambda j: (y[18,j], j))
    assert masks('row') == {'row-geo': sorted(j for j in active if 18 not in free[home[j]]),
                            'row-part0': sorted(j for j in active if home[j] == 0),
                            'row-part2': sorted(j for j in active if home[j] == 2),
                            'row-mass': sorted(order[:len(order)//2])}
    for j in BRANCHES:
        y = marginal(f'j{j}/y', {19: 26, 18: j})
        free = [[i for i in block if (i, 5) in y] for block in blocks]
        mass = [sum(y[i,5] for i in b) for b in free]
        mode = free[mass.index(max(mass))]
        order = sorted(sum(free, []), key=lambda i: (y[i,5], i))
        geo = sorted(set(order)-set(mode))
        assert masks(f'j{j}') == {'geo': geo, 'mass': sorted(order[:len(geo)])}
        print('c5', j, 'component masses', [round(v, 4) for v in mass])


def audit(z):
    """Charge every attempted group, also when no member was proved."""
    with ZipFile(HERE / 'small.zip') as roots:
        for axis in ('r22', 'c19', 'c12'):
            before = {x[2]: x for x in read(roots, f'n30/{axis}.node') if x[7] == 'B'}
            after = read(z, f'n30/{axis}.node')
            assert len(before) == len(after) and {x[2] for x in after} == set(before)
            assert all(x[:-2] == before[x[2]][:-2] for x in after)
            print('tai30b', axis, 'survivors', [int(x[10]) for x in after])
    parents = read(z, 'n35/d1.node')
    assert len(parents) == 8 and [x[2] for x in parents if x[7]=='B'] == ['19:26']
    first = read(z, 'n35/d2.node')
    assert len(first) == 14 and len({x[2] for x in first}) == 14
    branches = {int(x[2].split(':')[-1]): x for x in first if x[7]=='B'}
    assert set(branches) == set(BRANCHES)
    for j, x in branches.items():
        assert x[2] == f'19:26,18:{j}' and x[9:11] == ['c5', '33']
    tables = {'row': {int(x[2].split(':')[-1]): x for x in first}}
    verify_masks(z, parents, tables['row'])
    for j in BRANCHES:
        kids = read(z, f'n35/j{j}/d3.node')
        assert len(kids) == 33 and {x[2] for x in kids} == {f'19:26,18:{j},{i}:5'
                                                        for i in range(35) if i not in (18,19)}
        tables[f'j{j}'] = {int(x[2].split(',')[-1].split(':')[0]): x for x in kids}
    charges = Counter()
    descendants = 0
    for name, table in tables.items():
        assert all(float(x[6]) == CUTOFF for x in table.values())
        cpu = sum(float(x[-1]) for x in table.values())
        print(name, 'ordinary children', Counter(x[7] for x in table.values()), 'CPU', round(cpu, 4))
        recs = read(z, f'n35/{name}/probes.txt')
        row = name == 'row'
        if not row:
            charges['all'] += cpu
            descendants += sum(int(x[10]) for x in table.values() if x[7] == 'B')
        for tag, line, cap, _, *ids in read(z, f'n35/{name}/arms.txt'):
            assert (line, cap) == ('18' if row else '5', '200')
            members = [x for x in recs if x[:2] == ['member', tag]]
            g, = (x for x in recs if x[:2] == ['group', tag])
            assert g[2:4] == [line, str(len(ids))] and 0 < int(g[4]) <= int(cap)
            assert len(members) == len(ids) and all(x[2 if row else 3] == line for x in members)
            assert sorted(x[3 if row else 2] for x in members) == sorted(ids)
            assert all(float(x[4]) >= float(g[5]) for x in members)
            proved = [int(x[3 if row else 2]) for x in members if float(x[4]) > CUTOFF]
            assert len(proved) == int(g[6]) and all(table[i][7] in ('D', 'C') for i in proved)
            gross = sum(float(table[i][-1]) for i in proved)
            print(' ', tag, 'proved', len(proved), 'steps', g[4],
                  'cost', round(float(g[8]), 4), 'displaced', round(gross, 4))
            charges[tag+'-cost'] += float(g[8])
            charges[tag+'-gross'] += gross
    print('c5 ordinary CPU', charges['all'], 'descendants', descendants)
    for tag in ('geo','mass'):
        net = charges[tag+'-gross'] - charges[tag+'-cost']
        print(tag, 'three c5 lines, net', round(net, 4), 'share %.2f%%' % (100*net/charges['all']))

    total = charges['all'] + sum(float(x[-1]) for x in first)
    net = sum(charges[t+'-gross'] - charges[t+'-cost'] for t in ('geo','row-geo'))
    print('four lines, geographic net', round(net, 4), 'share %.2f%%' % (100*net/total))


def child(s, row, label):
    one, = ((x, w) for x, w in s.nodes if int(x.split()[5+row]) == label)
    return one


def solve(folder, policy, state, nodes, depth, n):
    folder.mkdir(parents=True)
    state.zero_stats()
    state.write(str(folder/'in.state'), nodes=nodes)
    warm = folder/'warm'
    warm.mkdir()
    env = dict(os.environ, QAP_DNN_WARM_DIR=str(warm.absolute()),
               QAP_NODE_TRACE=str((folder/'parent.node').absolute()))
    with (folder/'solver.log').open('w') as log:
        subprocess.run(['latest/bnbdrv', '-p', policy, '--allow-settings-change', '-d', str(depth),
                        '-r', folder/'in.state', '-o', folder/'parent.state', f'qaplib/tai{n}b.dat'],
                       stdout=log, stderr=subprocess.STDOUT, env=env, check=True)
    return State(folder/'parent.state')


def replay(z):
    """Recreate the nodes serially from the three small study root files."""
    lab = Path('below')
    lab.mkdir()
    for n in (30, 35):
        par = lab / f'{n}.par'
        par.write_bytes(z.read(f'n{n}/screen.par'))
        if n == 30:
            for axis in ('r22','c19','c12'):
                state = State(f'n30/{axis}.state')
                for x in read(z, f'n30/{axis}.node'):
                    r, c = map(int, x[2].split(':'))
                    solve(lab/axis/str(c if axis=='r22' else r), par, state,
                          [child(state, r, c)], 1, 30)
    state = State('n35/root.state')
    y = diag(Path(state.nodes[0][1].ref).read_bytes(), 35)
    order = sorted(range(35), key=lambda j: (-y[19, j], j))
    for k in (1, 6, 11, 16, 21, 26, 31, 35):
        j = order[k-1]
        st = solve(lab/f'd1-{j}', par, state, [child(state, 19, j)], 1, 35)
        if j == 26:
            chosen = st
    assert order[0] == 26 and len(chosen.nodes) == 14
    x = list(map(int, Path('qaplib/tai35b.dat').read_text().split()))
    blocks = clusters([x[1+35*i:36+35*i] for i in range(35)])
    assert blocks == [list(range(18)), [18,19], list(range(20,35))]

    def probe(name, folder):
        out = subprocess.check_output(['./group_probe', 'qaplib/tai35b.dat', folder/'parent.state',
                                       str(CUTOFF)], input=z.read(f'n35/{name}/arms.txt'))
        (folder/'probes.txt').write_bytes(out)
        print(name, *(x for x in out.decode().splitlines() if x.startswith('group ')), sep='\n')

    probe('row', lab/'d1-26')
    for node in chosen.nodes:
        j = int(node[0].split()[5+18])
        d = lab/f'd2-{j}'
        st = solve(d, par, chosen, [node], 2, 35)
        if j in BRANCHES:
            assert len(st.nodes) == 33
            probe(f'j{j}', d)
            solve(lab/f'd3-{j}', par, st, st.nodes, 3, 35)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay', action='store_true')
    with ZipFile(HERE / 'below.zip') as archive:
        (replay if parser.parse_args().replay else audit)(archive)
