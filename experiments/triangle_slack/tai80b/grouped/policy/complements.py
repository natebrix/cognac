"""Audit the tai35b replay. With --run FILE, regenerate from a fresh small-study build."""
from collections import defaultdict
import gzip
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from below import CUTOFF, State, solve
from design import clusters, diag

N = 35
data = list(map(int, (HERE.parents[4]/'qaplib/tai35b.dat').read_text().split()))
blocks = clusters([data[1+i*N:1+i*N+N] for i in range(N)])


def choose(line, y, ids):
    """One packet at most. Only the column domain indexes locations."""
    if len(ids) < 3:
        return {}
    goal = .90 * sum(y[i] for i in ids)
    if not goal:
        return {}
    peak = max(ids, key=y.get)
    if y[peak] >= goal:
        return {'cell': sorted(set(ids) - {peak})}
    if line.startswith('c'):
        def mass(block):
            return sum(y[i] for i in ids if i in block)
        home = max(blocks, key=mass)
        rest = sorted(set(ids) - set(home))
        if mass(home) >= goal and len(rest) >= 2:
            # 'matched' is a separate experiment, never a second attempt.
            order = sorted(ids, key=lambda i: (y[i], i))
            return {'region': rest, 'matched': sorted(order[:len(rest)])}
    return {}


def fix(line, i):
    return f'{line[1:]}:{i}' if line[0] == 'r' else f'{i}:{line[1:]}'


def join(path, line, i):
    return (path+',' if path != '-' else '') + fix(line, i)


def replay():
    records = {}
    work = Path('complements')
    work.mkdir()

    def visit(trace, checkpoint, state):
        x = trace.split()
        path, line = x[2], x[9]
        a = records[path] = {'node': trace.strip()}
        depth = int(x[1])
        if depth == 5 or x[7] != 'B' or x[10] == '0':
            return
        row, l = line[0] == 'r', int(line[1:])
        kids = {}
        for node, w in state.nodes:
            p = list(map(int, node.split()[5:5+N]))
            kids[p[l] if row else p.index(l)] = (node, w)
        a['ids'] = list(kids)
        tests = {}
        if len(kids) >= 3:
            free = range(N)
            w = state.nodes[0][1]
            p = list(map(int, w.text.split()[1:N+1]))
            rows = [i for i in free if p[i] == -1]
            cols = [j for j in free if j not in p]
            Y = diag(Path(w.ref).read_bytes(), N-depth)
            y = a['y'] = ({j: Y[rows.index(l), k] for k, j in enumerate(cols)} if row
                          else {i: Y[k, cols.index(l)] for k, i in enumerate(rows)})
            tests = choose(line, y, kids)
            for tag, ids in tests.items():
                req = ['row-'+tag if row else tag, l, 200, 0, *ids]
                out = subprocess.check_output(['./group_probe', 'qaplib/tai35b.dat', checkpoint,
                                               str(CUTOFF)], text=True, input=' '.join(map(str, req))+'\n')
                a[tag] = [s for s in out.splitlines() if s.startswith(('member ', 'group '))]
        visit_ids = kids if depth < 4 else set().union(*tests.values())
        for i in visit_ids:
            d = work / join(path, line, i)
            child = solve(d, 'screen.par', state, [kids[i]], depth+1, N)
            visit((d/'parent.node').read_text(), d/'parent.state', child)

    root = Path('n35/root.state')
    visit(Path('n35/trace').read_text(), root, State(root))
    return records


def audit(records):
    seen = {'-'}
    totals = defaultdict(lambda: [0, 0, 0, 0., 0.])
    print('fixes line group steps tested proved displaced CPU, proof CPU, net CPU (seconds)')
    for path, a in sorted(records.items()):
        x = a['node'].split()
        depth, line = int(x[1]), x[9]
        assert x[2] == path and float(x[6]) == CUTOFF
        assert depth == (0 if path == '-' else len(path.split(',')))
        if depth == 5 or x[7] != 'B':
            assert not (a.keys() & {'region', 'cell', 'matched'})
            continue
        ids = a.get('ids', [])
        assert len(ids) == len(set(ids)) == int(x[10])
        y = {int(i): v for i, v in a.get('y', {}).items()}
        if len(ids) >= 3:
            assert len(y) == N-depth and set(ids) <= y.keys() and min(y.values()) >= 0
        tests = choose(line, y, ids)
        assert tests.keys() == (a.keys() & {'cell','region','matched'})
        visit_ids = ids if depth < 4 else set().union(*tests.values())
        seen.update(join(path, line, i) for i in visit_ids)
        for tag, members in tests.items():
            *details, summary = a[tag]
            group, label, l, n, steps, lb, closed, cuts, cpu = summary.split()
            assert len(details) == len(members)
            for i, detail in zip(members, details):
                item, key, row, col, _ = detail.split()
                assert item == 'member' and key == label and f'{row}:{col}' == fix(line, i)
            assert group == 'group' and label == ('row-' if line[0] == 'r' else '') + tag
            assert l == line[1:] and int(n) == len(members) and 0 < int(steps) <= 200 and int(cuts)>0
            hit = float(lb) > CUTOFF
            assert not hit or int(closed) == len(members)
            covered = [records[join(path, line, i)]['node'].split() for i in members] if hit else []
            assert all(v[7] in ('D','C') for v in covered)
            gross = sum(float(v[-1]) for v in covered)
            print(path, line, tag, steps, n, len(covered), f'{gross:.3f} {float(cpu):.3f} {gross-float(cpu):+.3f}')
            t = totals[depth, tag]
            for j, v in enumerate([1, int(hit), len(covered), gross, float(cpu)]):
                t[j] += v
    assert seen == records.keys()
    top = sum(float(r['node'].split()[-1]) for r in records.values() if int(r['node'].split()[1]) <= 4)
    net = sum(g-c for (d, t), (_, _, _, g, c) in totals.items() if d < 4 and t != 'matched')
    print(f'Through depth 4: {top:.3f} CPU s, {net:.3f} saved ({100*net/top:.2f}%)')
    print('depth group attempts hits removed displaced proof net')
    for k, (n, h, m, g, c) in sorted(totals.items()):
        print(*k, n, h, m, f'{g:.3f} {c:.3f} {g-c:+.3f}')
    for d in range(6):
        costs = [float(v['node'].split()[-1]) for v in records.values() if int(v['node'].split()[1]) == d]
        print(f'depth {d}: {len(costs)} nodes, {sum(costs):.3f} CPU s', '(selected only)' if d==5 else '')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--run':
        result = replay()
        with gzip.open(sys.argv[2], 'wt') as f:
            json.dump(result, f)
    elif len(sys.argv) == 1:
        with gzip.open(HERE/'complements.json.gz', 'rt') as f:
            result = json.load(f)
    else:
        sys.exit(__doc__)
    audit(result)
