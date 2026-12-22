"""Check and report the tai80b depth-2 sample. Estimate only the second level."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
import gzip
from io import StringIO
import json
import math
import os
from pathlib import Path
import shutil
from statistics import variance
import subprocess
import sys

RUN = 'tai80b-depth2'
# A run's source, and its frame where one is on record: branching root children and their children.
FRAMES = {'tai80b-depth2': ('tai80b-frontier', 70, 5457),
          'tai80b-hyper-depth2': ('tai80b-hyper-frontier', None, None)}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def design(sample):
    meta = sample['meta']
    src, count, generated = FRAMES[RUN]
    check((meta['src'], meta['level'], meta['per_parent'], meta['seed']) ==
          (src, 2, 4, 20261220), 'Unexpected sampling design')
    parents = {p['key']: p for p in sample['parents']}
    check(len(parents) == len(sample['parents']) and count in (None, len(parents)) and
          generated in (None, sum(p['generated'] for p in parents.values())), 'Wrong parent frame')
    pending = {}
    for key, p in parents.items():
        check(0 <= p['gap'] < math.inf and 0 < p['generated'] <= 79, f'Invalid parent {key}')
        p['seen'] = []
        p['left'] = p['generated'] - len(p['known'])
        p['draw'] = min(4, p['left'])
        check(p['draw'] >= 0, f'Excess known nodes at {key}')
    for x in sample['nodes']:
        key = x['key']
        p = parents[key.split(',')[0]]
        check(x['depth'] == 2 and key not in pending and p['draw'] > 0 and
              math.isclose(x['pi'], p['draw']/p['left']) and math.isclose(x['w'], 1/x['pi']),
              f'Invalid draw or weight at {key}')
        pending[key] = p
    counts = Counter(k.split(',')[0] for k in pending)
    for key, p in parents.items():
        check(counts[key] == p['draw'], f'Wrong sample size at {key}')
        known = {x['key'] for x in p['known']}
        check(len(known) == len(p['known']) and known.isdisjoint(pending), f'Duplicate known nodes at {key}')
        for k in known | {k for k in pending if k.startswith(key + ',')}:
            parent, _, fix = k.rpartition(',')
            i, j = fix.split(':')
            check(parent == key and p['line'] in ('r' + i, 'c' + j), f'Inconsistent parent line at {k}')
    return sorted(parents.values(), key=lambda p: -p['gap']), pending


def traces(folder, m, pending):
    check(m['run'] == RUN and m['instance'] == 'tai80b.dat' and m['trace']
          and not m['units_without_nodes'] and not m['dnn_missing'], 'Wrong run or missing traces')
    expected = {}
    with gzip.open(folder / 'nodes.txt.gz', 'rt') as stream:
        for line in stream:
            x = line.split()
            check(len(x) == 12 and x[:2] == ['node', '2'] and x[2] in pending,
                  f'Unexpected or duplicate sample trace {line.strip()}')
            p = pending.pop(x[2])
            p['seen'].append(dict(key=x[2], outcome=x[7], kids=int(x[10]) if x[7] == 'B' else 0,
                                  cpu=float(x[11])))
            if x[4] != '-':
                expected[frozenset(x[2].split(','))] = p
    check(len(expected) == m['dnn_nodes'] == m['dnn_lines'], 'DNN counts disagree')
    packets = Counter()
    with gzip.open(folder / 'dnn.txt.gz', 'rt') as stream:
        for line in stream:
            head, first, *rest = line.strip().split(' | ')
            path = frozenset(head.split()[5:])
            check(path in expected, f'Unexpected or duplicate DNN trace {head}')
            p = expected.pop(path)
            fields = first.split()
            warm = int(fields[fields.index('warm') + 1])
            check(warm in (0, 1), 'Invalid warm flag')
            packets['warm' if warm else 'cold'] += 1
            for section in rest:
                if section.startswith('geo '):
                    _, kind, *parts = section.split(' ids ')[0].split()
                    stats = dict(zip(parts[::2], parts[1::2]))
                    removed = int(stats['removed'])
                    check(kind in ('cell', 'region') and 0 <= removed <= 78 and 0 <= float(stats['cpu']) < math.inf,
                          f'Invalid packet in {head}')
                    packets[kind, 'hit' if removed else 'miss'] += 1
                    packets[kind, 'removed'] += removed
                    packets[kind, 'cpu'] += float(stats['cpu'])
                    p[kind] = p.get(kind, 0) + 1
    check(not expected, 'Incomplete DNN records')
    return packets


def estimate(parents, measure):
    """Known work plus a stratified expansion of the remaining siblings, without replacement."""
    total = var = 0.
    for p in parents:
        total += sum(map(measure, p['known']))
        values = list(map(measure, p['seen']))
        n, size = len(values), p['left']
        if size:
            total += size * sum(values) / n
            if n < size:
                var += size * (size - n) * variance(values) / n
    return total, math.sqrt(var)


def report(folder, draw=None):
    m = json.loads((folder/'manifest.json').read_text())
    parents, pending = design(json.loads((draw or folder/'sample.json').read_text()))
    n = len(pending)
    pk = traces(folder, m, pending)
    check(n - len(pending) == m['node_lines'], 'Sample trace count mismatch')
    for p in parents:
        for x in p['known'] + p['seen']:
            check(x['outcome'] in ('Q', 'P', 'D', 'C', 'B', 'E') and 0 <= x['cpu'] < math.inf and
                  0 <= x['kids'] <= 78 and (not x['kids'] or x['outcome'] == 'B'), f"Bad outcome at {x['key']}")
    print(f"{RUN}   {m['generated_at']}   ledger {m['status']}   {n-len(pending)}/{n} draws merged")
    for field, label in [('known', 'Source'), ('seen', 'Sample')]:
        rows = [x for p in parents for x in p[field]]
        print(f"{label:5} {len(rows)} nodes, {sum(x['cpu'] for x in rows)/3600:.3f} node CPU h, "
              f"{sum(x['kids'] > 0 for x in rows)} branched, {sum(x['kids'] for x in rows)} children, "
              f"{dict(sorted(Counter(x['outcome'] for x in rows).items()))}")
    print(f"Draw only, {pk['warm']} warm and {pk['cold']} cold DNN starts. Packet CPU included above.")
    for kind in ('region', 'cell'):
        print(f"{kind} hits {pk[kind,'hit']}, misses {pk[kind,'miss']}, removed {pk[kind,'removed']}, "
              f"CPU s {pk[kind,'cpu']:.3f}")

    complete = not pending and not m['units_not_merged'] and m['status'] == 'finished'
    if not complete:
        print('Incomplete sample. No estimates until all draws merge.')
    else:
        print('Depth 2 estimates by parent gap, with sampling SE in parentheses. Branch = at least one child.')
        print('gap         N       branches          rate %      depth 3 generated        CPU h')
        for label, lo, hi in [('<5M', 0, 5e6), ('5M–<10M', 5e6, 1e7), ('>=10M', 1e7, math.inf), ('all', 0, math.inf)]:
            group = [p for p in parents if lo <= p['gap'] < hi]
            size = sum(p['generated'] for p in group)
            if size:
                b, sb = estimate(group, lambda x: int(x['kids'] > 0))
                k, sk = estimate(group, lambda x: x['kids'])
                h, sh = estimate(group, lambda x: x['cpu']/3600)
                print(f'{label:8} {size:4} {b:7.1f} ({sb:5.1f}) {100*b/size:6.2f} ({100*sb/size:5.2f}) '
                      f'{k:9.1f} ({sk:7.1f}) {h:7.1f} ({sh:6.1f})')
        print('Rare branches can go unseen even with a zero estimated SE. No whole-tree forecast.')
    print('Per parent, known/N counts source results. Columns to the right cover the fresh draw only.')
    print('fix     line         gap    known/N   seen/draw  branched  kids  CPU s  region cell')
    for p in parents:
        xs = p['seen']
        print(f"{p['key']:6} {p['line']:4} {p['gap']:11,.0f} {len(p['known']):6}/{p['generated']:<3} "
              f"{len(xs):5}/{p['draw']} {sum(x['kids'] > 0 for x in xs):9} {sum(x['kids'] for x in xs):5} "
              f"{sum(x['cpu'] for x in xs):7.1f} {p.get('region',0):6} {p.get('cell',0):4}")
    return complete


def main():
    global RUN
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--collect', action='store_true', help='fetch the AWS traces before reporting')
    group.add_argument('--collected', action='store_true', help='use the existing local collect')
    parser.add_argument('--push', action='store_true', help='publish only a complete, checked sample')
    parser.add_argument('--run', choices=sorted(FRAMES), default=RUN, help='the sample to report (default: %(default)s)')
    parser.add_argument('folder', nargs='?', type=Path, help='offline copy containing all four input files')
    args = parser.parse_args()
    RUN = args.run
    if args.folder:
        if args.collect or args.collected or args.push:
            parser.error('An explicit folder is for offline reporting only')
        report(args.folder)
        return
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'infra/phase1'))
    import finish
    run = finish.RUNS / RUN
    export = finish.EXPORTS / RUN
    if run.is_symlink():
        sys.exit('Expected a local run directory')
    if args.collect:
        subprocess.run([finish.HERE / 'collect.sh', RUN], cwd=finish.ROOT, check=True,
                       env=dict(os.environ, QAP_EXPORT_DIR=str(finish.EXPORTS)))
    with redirect_stdout(StringIO()) as text:
        complete = report(export, run/'sample.json')
    print(text.getvalue(), end='', flush=True)
    if args.push:
        if not complete:
            sys.exit('Partial results only. Nothing pushed.')
        files = ('manifest.json', 'nodes.txt.gz', 'dnn.txt.gz')
        for name in files:
            if (run/name).is_symlink():
                sys.exit(f'Unexpected symlink at {run/name}')
            shutil.copyfile(export/name, run/name)
        finish.publish(run, {run/'depth2.txt': text.getvalue()}, sample_files=('sample.json', *files))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f'Cannot report {RUN} ({error})')
