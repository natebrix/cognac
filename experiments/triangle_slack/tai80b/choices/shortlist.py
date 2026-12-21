"""Offline shortlist coverage, probe budgets and stopping on archived branches."""
from collections import Counter
from contextlib import redirect_stdout
import gzip
from io import StringIO
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import depth2
import rows
from sampled.qpb import EXP, studies

sys.path.insert(0, str(EXP / "line_signals"))
import signals
import warm

RUNS = rows.ROOT / 'infra/phase1/runs'


def coverage():
    """What is the most a perfect second stage could save within each shortlist?"""
    hits = Counter()
    picked = probes = 0.
    order = {(tag, line): keys for tag, line, _, *keys in map(str.split,
             (HERE / 'sampled/order.txt').read_text().splitlines())}
    cost = {'tho30': Counter(), 'tho40': Counter()}
    for tag, rec in studies():
        family = tag.split('_')[0]
        sig = signals.parse_dump(EXP / 'line_signals/dumps' / (tag + '.err'))
        la = signals.line_signals(sig)
        price = {k: sum(x['truth']['cpu'] for x in line['children'].values())
                 for k, line in rec['lines'].items()}
        rows.check(rec['complete'] and len(price) == 8, f'Incomplete alternatives at {tag}')
        stock = rec['rule9']
        qpb = sorted(price, key=lambda k: -la[k]['la'])
        rivals = [k for k in qpb if k != stock]
        sides = [[k for k, _ in rec['ranking'] if k.startswith(side)] for side in ('row', 'col')]
        panel = list(dict.fromkeys([s[0] for s in sides] + [k for k, _ in rec['ranking']]))[:8]
        rows.check(set(panel) == price.keys(), f'Marginal shortlist changed at {tag}')
        panels = {'stock': [stock], 'marginal 1+1': [s[0] for s in sides],
                  'marginal 2+2': sides[0][:2] + sides[1][:2], 'QPB winner': qpb[:1],
                  'stock + 1': [stock] + rivals[:1], 'stock + 2': [stock] + rivals[:2], 'all': qpb}
        rows.check(max(panels['marginal 1+1'], key=lambda k: la[k]['la']) == stock, tag)
        best = min(price, key=price.get)
        print(f'{tag}  stock {stock}, best {best}, QPB rank {qpb.index(best)+1}/8')
        if family == 'tho30':
            path = EXP / 'line_signals/dumps' / ('warm_' + tag + '.out')
            parent = next(x for x in path.read_text().splitlines() if x.startswith('RESULT node=0 '))
            bound = float(parent.split('lb=')[1].split()[0])
            cutoff = sig['inc'] - sig['delta']
            traced = {k: warm.at_cap(t, 30) for k, t in warm.parse(path).items()}
            u = {k: min(1., max(0., (cutoff-lb)/(cutoff-bound))) for k, (lb, _) in traced.items()}
            current, used = stock, set(order[tag, stock])
            for rival in rivals[:2]:
                baseline = score([u[k] for k in order[tag, current]])
                cells = order[tag, rival]
                used.update(prefix(cells, u, baseline))
                if score([u[k] for k in cells]) < baseline:
                    current = rival
            picked += price[current]
            probes += sum(traced[k][1] for k in sorted(used))
        for key, group in panels.items():
            hits[key] += best in group
            cost[family][key] += min(price[k] for k in group)
    print('shortlist         hits   tho30 s   tho40 s  (perfect choice, selection free)')
    for name in hits:
        print(f"{name:16} {hits[name]:4} {cost['tho30'][name]:9.1f} {cost['tho40'][name]:9.1f}")

    print(f'tho30 auto 30 steps, descendant plus probes {picked:.1f} + {probes:.1f} = {picked+probes:.1f} s')


def archive(study, name):
    folder = RUNS / study.RUN
    with redirect_stdout(StringIO()) as report:
        complete = study.report(folder)
    rows.check(complete and report.getvalue() == (folder / name).read_text(),
               f'Failed to reproduce {name}')
    return folder, json.loads((folder / 'sample.json').read_text())


def first_solves(folder):
    # Both archived surveys have a DNN record for every node, in trace order.
    with gzip.open(folder/'nodes.txt.gz', 'rt') as nf, gzip.open(folder/'dnn.txt.gz', 'rt') as df:
        for node, trace in zip(nf, df, strict=True):
            f = node.split()
            head, first, *_ = trace.split(' | ')
            t = first.split()
            rows.check(sorted(head.split()[5:]) == sorted(f[2].split(',')) and t[2] == f[4],
                       f'Unmatched solve {f[2]}')
            if f[1] == '2':
                yield f[2], float(f[6])-float(f[4]), float(t[t.index('cpu')+1])/3600, int(t[t.index('iters')+1])


def budget():
    folder, sample = archive(depth2, 'depth2.txt')
    parents, pending = depth2.design(sample)
    depth2.traces(folder, json.loads((folder/'manifest.json').read_text()), pending)
    # Exclude both row study parents from the model, including time calibration.
    others = [p for p in parents if p['key'] not in rows.PARENTS]
    times = [(h, it) for k, _, h, it in first_solves(folder) if k.split(',')[0] not in rows.PARENTS]
    hours = sum(h for h, _ in times)
    price = 2 * 79 * 110 * hours / sum(it for _, it in times)
    unit = hours / len(times)
    print(f'{len(times)} first solves, mean {unit:.4f} h. Two full 79 x 110 lines at observed rate {price:.2f} h.')
    print('gap (M)   parents    mean d2 h   mean d3 count    work proxy h    probe/work')
    for label, lo, hi in [('<5', 0, 5), ('5-10', 5, 10), ('>=10', 10, math.inf)]:
        group = [p for p in others if lo <= p['gap']/1e6 < hi]
        n = len(group)
        d2 = depth2.estimate(group, lambda x: x['cpu']/3600)[0] / n
        count = depth2.estimate(group, lambda x: x['kids'])[0] / n
        work = d2 + count * unit
        print(f'{label:7} {n:9} {d2:12.2f} {count:15.1f} {work:15.1f} {price/work:13.2%}')


def term(x, u):
    # sb.exp = auto, default epsilon 0.10. Closed children contribute zero.
    return math.exp(-x * (1.1-u)) if u > 0 else 0.


def score(values):
    lo, hi = 0., 10 * math.log(len(values)+1)
    for _ in range(60):
        mid = (lo + hi) / 2
        if math.exp(-mid) + sum(term(mid, u) for u in values) > 1:
            lo = mid
        else:
            hi = mid
    return hi


def prefix(keys, u, baseline):
    partial = math.exp(-baseline)
    for n, k in enumerate(keys, 1):
        partial += term(baseline, u[k])
        if partial > 1 + 1e-12:
            rows.check(score([u[i] for i in keys]) > baseline, 'Early and full decisions disagree')
            return keys[:n]
    return keys


def compare():
    folder, sample = archive(rows, 'rows.txt')
    with gzip.open(HERE/'scores.gz', 'rt') as f:
        qpb = {f'6:{v[1]},{v[2]}:{v[3]}': float(v[5]) for v in map(str.split, f) if v[0] == 'cell'}
    marginal = {x['key']: -x['xbar'] for x in sample['nodes']}
    solves = {k: (gap, h) for k, gap, h, _ in first_solves(folder)}
    for record in sample['parents']:
        p = record['key']
        rows.check(record['line'] == 'r75', 'Expected the original choice r75')
        gap = rows.CUTOFF - record['bound']
        stock, other = ([k for k in solves if k.startswith(f'{p},{r}:')] for r in (75, 11))
        rows.check(len(stock) == len(other) == 79, 'Incomplete comparison')
        u = {k: min(1., max(0., solves[k][0]/gap)) for k in stock + other}
        a, b = (score([u[k] for k in line]) for line in (stock, other))
        base = sum(solves[k][1] for k in stock)
        print(f'{p}  r75 vs r11, linear {sum(u[k] for k in stock):.2f} vs {sum(u[k] for k in other):.2f}, '
              f'auto {a:.3f} vs {b:.3f}, full price {sum(solves[k][1] for k in stock+other):.2f} h')
        for label, ordering in [('QPB', qpb), ('final xbar', marginal)]:
            examined = prefix(sorted(other, key=ordering.__getitem__), u, a)
            n = len(examined)
            cost = sum(solves[k][1] for k in examined)
            print(f'  {label:10} r11 examined {n}/79, CPU {base:.2f} + {cost:.2f} = {base+cost:.2f} h')


if __name__ == '__main__':
    coverage()
    budget()
    compare()
