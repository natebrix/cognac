"""Explain the depth-three CPU estimates from the published tai80b row survey."""
from collections import defaultdict
from contextlib import redirect_stdout
import gzip
from hashlib import sha256
from io import StringIO
from itertools import product
import json
from math import hypot, prod
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rows


def probe_replay(keys, first_gap, qpb):
    """Replay the six matched ranks of study B using observed first DNN bounds."""
    a, b = (sorted(group, key=qpb.get) for group in keys)
    diff = [first_gap[i] - first_gap[j] for i, j in zip(a, b)]
    cuts = [2 + i * (len(diff) - 2) // 4 for i in range(5)]
    bins = [[x * (hi-lo) for x in diff[lo:hi]] for lo, hi in zip(cuts, cuts[1:])]
    fixed = sum(diff[:2])
    wins = sum(fixed + sum(draw) > 0 for draw in product(*bins))
    count = prod(map(len, bins))
    print(f'  First DNN gap sums (M) {sum(first_gap[k] for k in a):.2f} vs '
          f'{sum(first_gap[k] for k in b):.2f}. Six probes favor r75 in '
          f'{wins}/{count} ({wins/count:.1%}) matched draws.')


def main():
    folder = rows.ROOT / 'infra/phase1/runs' / rows.RUN
    with redirect_stdout(StringIO()) as output:
        complete = rows.report(folder)
    rows.check(complete and output.getvalue() == (folder/'rows.txt').read_text(),
               'The published report did not reproduce')
    sample = json.loads((folder/'sample.json').read_text())
    inherited = {p['key']: p['bound'] for p in sample['parents']}
    with gzip.open(Path(__file__).with_name('scores.gz'), 'rt') as f:
        qpb = {f'6:{v[1]},{v[2]}:{v[3]}': float(v[5]) for v in map(str.split, f) if v[0] == 'cell'}

    roots, draws, first_gap, gap = {}, defaultdict(list), {}, {}
    hours, first_hours, cut_hours, iterations, closed = {}, {}, {}, {}, {}
    with gzip.open(folder/'nodes.txt.gz', 'rt') as nf, gzip.open(folder/'dnn.txt.gz', 'rt') as df:
        for record, trace in zip(nf, df, strict=True):
            _, depth, key, q, dnn, cp, goal, fate, _, line, kids, cpu = record.split()
            parent = key.rsplit(',', 1)[0]
            node = rows.Node(fate, line, int(kids) if fate == 'B' else 0, float(cpu)/3600)
            if depth == '2':
                roots[key] = node
                first_gap[key] = max(0, float(goal) - float(dnn)) / 1e6
                best = max([inherited[parent]] + [float(x) for x in (q, dnn, cp) if x != '-'])
                gap[key] = (float(goal) - best) / 1e6
            else:
                draws[parent].append(key)
                _, first, cut, *_ = trace.split(' | ')
                f, c = first.split(), cut.split()
                first_hours[key] = float(f[f.index('cpu')+1])/3600
                cut_hours[key] = float(c[c.index('cpu')+1])/3600 if cut != 'cut 0' else 0
                iterations[key] = int(c[c.index('iters')+1]) if cut != 'cut 0' else 0
                hours[key] = node.hours
                closed[key] = int(fate == 'D')

    for paths in draws.values():
        paths.sort(key=lambda k: sha256(f'{rows.SEED}:{k}'.encode()).digest())
    for parent in (*rows.PARENTS, 'both'):
        groups, totals, errors, halves, fixes = [], [], [], [], []
        print(parent, '    d2 h  d3 made  >=4M (kids)  d3 min/node   DNN h     CP h   CP iters   d2+d3 h  DNN closed  CP s/it')
        for row in rows.ROWS:
            keys = sorted(k for k in roots if (parent == 'both' or k.split(',')[0] == parent)
                          and k.split(',')[1].startswith(f'{row}:'))
            groups.append(keys)
            d2 = sum(roots[k].hours for k in keys)
            count = sum(roots[k].kids for k in keys)
            hard = [k for k in keys if roots[k].kids and gap[k] >= 4]
            hard_kids = sum(roots[k].kids for k in hard)
            d3, error = rows.estimate(keys, roots, draws, hours.get)
            totals.append(d2 + d3)
            errors.append(error)
            first, cut, it, done = (rows.estimate(keys, roots, draws, x.get)[0]
                              for x in (first_hours, cut_hours, iterations, closed))
            halves.append([d2 + sum(roots[k].kids * hours[draws[k][rank]]
                                     for k in keys if roots[k].kids) for rank in (0, -1)])
            fixes.append({frozenset(x.split(',')) for k in keys for x in draws[k]})
            print(f'  r{row}  {d2:7.2f} {count:7}   {len(hard):3} ({hard_kids:4}) '
                  f'{60*d3/count:10.2f} {first:9.2f} {cut:8.2f} {it:10.0f} {d2+d3:9.2f} '
                  f'{done/count:10.2%} {cut*3600/it:8.2f}')
        print(f'  Difference {totals[0]-totals[1]:+.2f} h, sampling SE {hypot(*errors):.2f} h. '
              f'First/last draw alone {halves[0][0]-halves[1][0]:+.1f}/{halves[0][1]-halves[1][1]:+.1f} h. '
              f'Common sampled fix sets {len(fixes[0] & fixes[1])}.')
        if parent != 'both':
            probe_replay(groups, first_gap, qpb)


if __name__ == '__main__':
    main()
