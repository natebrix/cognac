"""Compare both orders of two fixed rows, including all work beneath each split."""
import argparse
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
# Inject only into the temporary build. J3 must have no symmetry restrictions.
FORCE = """
  if (assign.nfix < 2) {
    int left, right;
    if (sscanf(getenv("ORDER_ROWS"), "%d,%d", &left, &right) != 2) exit(2);
    const int idx = assign.nfix ? right : left;
    if (idx < 0 || idx >= assign.n || assign.p[idx] > NONE || !can_branch_on_cols) exit(2);
    chose_row = true;
    row_in_assign = idx;
    row_in_U = 0;
    for (int i = 0; i < idx; i++) if (assign.p[i] <= NONE) row_in_U++;
    return;
  }
"""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def build(work, patch=None):
    for pattern in ('*.C', '*.c', '*.h', 'makefile'):
        for f in (ROOT / 'latest').glob(pattern):
            shutil.copy(f, work)
    path = work / 'branch.C'
    src = path.read_text()
    anchor = '  bool can_branch_on_cols = (J3_dim == J3_default_dim);'
    check(src.count(anchor) == 1, 'Review select() in branch.C')
    path.write_text(src.replace(anchor, anchor + FORCE))
    if patch:
        patch(work)
    cmd = ['make', '-s', '-j2', 'DNN=1']
    if os.getenv('OPENBLAS32_DIR'):
        cmd.append('OPENBLAS32_DIR=' + os.environ['OPENBLAS32_DIR'])
    subprocess.run(cmd, cwd=work, check=True)


def problem(case):
    n, *data = map(int, (ROOT / 'qaplib' / (case + '.dat')).read_text().split())
    m, ub, *perm = map(int, (ROOT / 'QAPSOLN' / (case + '.sln')).read_text().split())
    check(n == m and sorted(perm) == list(range(1, n+1)) and len(data) == 2*n*n, case)
    value = sum(data[n*i+j] * data[n*n + n*(a-1) + b-1]
                for i, a in enumerate(perm) for j, b in enumerate(perm))
    check(value == ub, f'Cannot verify {case} cutoff')
    return n, ub


def collect(work, cases, pair):
    build(work)
    env = {k: v for k, v in os.environ.items() if not k.startswith(('DNN_', 'QAP_'))}
    env.update(OPENBLAS_NUM_THREADS='1', VECLIB_MAXIMUM_THREADS='1', OMP_NUM_THREADS='1')
    for rep, rows in enumerate((pair, pair[::-1], pair[::-1], pair)):
        for case in cases:
            n, ub = problem(case)
            check(len(set(rows)) == 2 and min(rows) >= 0 and max(rows) < n, 'Check row indices')
            name = work / f'{case}-{rep}'
            nodes, dnn = name.with_suffix('.nodes'), name.with_suffix('.dnn')
            env.update(ORDER_ROWS=','.join(map(str, rows)), QAP_NODE_TRACE=str(nodes), QAP_DNN_TRACE=str(dnn))
            cmd = [work / 'bnbdrv', '-s', 'none.sym', '-u', str(ub), '-p', HERE / 'demo.par',
                   ROOT / 'qaplib' / (case + '.dat')]
            t, start = os.times(), time.monotonic()
            subprocess.run(cmd, env=env, cwd=work, stdout=subprocess.DEVNULL, check=True)
            u = os.times()
            cpu = u.children_user - t.children_user + u.children_system - t.children_system
            yield dict(case=case, rows=rows, cpu=cpu, wall=time.monotonic()-start,
                       nodes=nodes.read_text().splitlines(),
                       dnn=[s for s in dnn.read_text().splitlines() if s.split()[3] == '2'])


def parse(run):
    n, ub = problem(run['case'])
    seen, children, stage, cost, reached = {}, Counter(), Counter(), Counter(), {}
    cutoff0 = run['nodes'][0].split()[6]
    for s in run['nodes']:
        tag, d, fixes, q, y, cp, cutoff, fate, rule, line, count, cpu = s.split()
        path = tuple(tuple(map(int, p.split(':'))) for p in fixes.split(',')) if fixes != '-' else ()
        depth = int(d)
        check(tag == 'node' and depth == len(path) and path not in seen, s)
        check(fate in ('B','C','D','E','P','Q') and cutoff == cutoff0 and 0 < ub - float(cutoff) < 2, s)
        if path:
            parent = path[:-1]
            i, j = path[-1]
            check(parent in seen and seen[parent][0] in (f'r{i}', f'c{j}'), s)
            check(0 <= i < n and 0 <= j < n and all(i != a and j != b for a,b in parent), s)
            children[parent] += 1
        if depth < 2 and fate == 'B':
            check(line == 'r' + str(run['rows'][depth]), s)
        seen[path] = (line, int(count) if fate == 'B' else 0)
        stage[min(depth,3)] += float(cpu)
        if depth >= 2:
            key = tuple(sorted(path[:2]))
            cost[key] += float(cpu)
            if depth == 2:
                check(key not in reached, s)
                reached[key] = (fate, float(y) if y != '-' else None, cp)
    check(() in seen and all(children[k] == v[1] for k,v in seen.items()), 'Incomplete tree')
    warm = set()
    for s in run['dnn']:
        head, first = s.split(' | ')[:2]
        key = tuple(sorted(tuple(map(int, p.split(':'))) for p in head.split()[5:]))
        check(' warm 1 ' in first and key not in warm and key in reached, s)
        check(float(first.split()[2]) == reached[key][1], s)
        warm.add(key)
    check(warm == {k for k,v in reached.items() if v[1] is not None}, 'Missing depth-two warm starts')
    return seen, stage, cost, reached


def report(records):
    for case in dict.fromkeys(x['case'] for x in records):
        runs = [x for x in records if x['case'] == case]
        a = runs[0]['rows']
        check([x['rows'] for x in runs] == [a,a[::-1],a[::-1],a], 'Expected ABBA order')
        parsed = list(map(parse, runs))
        n, ub = problem(case)
        f, g = (set(x[3]) for x in parsed[:2])
        common = f & g
        print(f'{case}, UB {ub}, depth-2 assignments {n*(n-1)}, both {len(common)}, '
              f'A only {len(f-g)}, B only {len(g-f)}, neither {n*(n-1)-len(f|g)}')
        print('rows   nodes   d1   d2    CPU d0     d1     d2     3+   common2+   unique2+  process CPU')
        for j in range(2):
            x, y = parsed[j], parsed[3-j]
            check(x[0] == y[0] and x[3] == y[3], 'Replicate decisions or bounds changed')
            times = [statistics.mean([x[1][i],y[1][i]]) for i in range(4)]
            split = [sum((x[2][k]+y[2][k])/2 for k in keys) for keys in (common, set(x[3])-common)]
            rows = ','.join(map(str,runs[j]['rows']))
            print(f'{rows:6} {len(x[0]):5} {x[0][()][1]:4} {len(x[3]):4}    ' +
                  ' '.join(f'{t:6.3f}' for t in times) + ''.join(f'{t:11.3f}' for t in split) +
                  ''.join(f'{runs[k]["cpu"]:8.2f}' for k in (j,3-j)))
        for k in sorted(common):
            u, v = (x[3][k] for x in parsed[:2])
            if (u[0] == 'B') != (v[0] == 'B'):
                print('  Different branching outcomes', k, u, v)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, help='Build in a temporary directory and save fresh .json.gz records')
    p.add_argument('--cases', nargs='+', default=['tai20b','tai15a','tai12b'])
    p.add_argument('--rows', nargs=2, type=int, default=[6,9])
    p.add_argument('--records', type=Path, default=HERE/'records.json.gz')
    args = p.parse_args()
    if args.run:
        with tempfile.TemporaryDirectory() as tmp:
            records = list(collect(Path(tmp), args.cases, args.rows))
        report(records)
        with gzip.open(args.run,'xt') as f:
            json.dump(records, f)
    else:
        with gzip.open(args.records,'rt') as f:
            report(json.load(f))
