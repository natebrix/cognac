"""Check the tai80b row comparison and report node CPU through depth three."""
import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import gzip
from hashlib import sha256
from io import StringIO
import json
import math
import os
from pathlib import Path
import re
import shutil
from statistics import variance
import subprocess
import sys
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[4]
RUN = 'tai80b-rows'
PARENTS = ('6:36', '6:20')
ROWS = (11, 75)
CUTOFF = 818415043.05
SEED = 20261220


def check(ok, why):
    if not ok:
        raise ValueError(why)


def design(sample):
    meta = sample['meta']
    check((meta['src'], meta['level'], meta['seed'], meta['follow']) ==
          ('tai80b-frontier', 2, SEED, 2) and sorted(meta['rows']) == list(ROWS) and
          sorted(meta['parents']) == sorted(PARENTS), 'Unexpected sampling plan')
    parents = sample['parents']
    check(sorted(p['key'] for p in parents) == sorted(PARENTS) and
          len({p['warm'] for p in parents}) == 2 and
          all(p['uid'] and p['line'] == 'r75' and re.fullmatch(r'[0-9a-f]{16}\.dnn', p['warm']) and
              re.fullmatch(r'[0-9a-f]{64}', p['state_sha256']) and
              math.isfinite(p['bound']) and p['bound'] < CUTOFF for p in parents),
          'Wrong parent records')
    frame = {f'{p},{i}:{j}' for p in PARENTS for i in ROWS for j in range(80) if p != f'6:{j}'}
    check(len(sample['nodes']) == len(frame) == meta.get('count', 316) and
          all(x['depth'] == 2 and x['pi'] == x['w'] == 1 for x in sample['nodes']) and
          {x['key'] for x in sample['nodes']} == frame, 'Expected all 316 distinct depth-2 assignments')
    return frame


class Node(NamedTuple):
    fate: str
    line: str
    kids: int
    hours: float


def check_dnn(record, f, counters):
    # export emits each unit's DNN records in node order. The two arms can
    # produce identical sorted fix sets at depth 3, with different histories.
    key = f[2]
    head, first, cut, cutoff, *_ = record.strip().split(' | ')
    h = head.split()
    check(h[0] == 'pid' and h[2:5] == ['depth', f[1], 'fixes'] and sorted(h[5:]) == sorted(key.split(',')) and
          first.startswith('first ') and cutoff.startswith('cutoff ') and
          float(cutoff.split()[1]) == CUTOFF, f'DNN trace mismatch at {key}')
    terms = first.split()[1:]
    stats = dict(zip(terms[::2], terms[1::2]))
    check(stats['lb'] == f[4] and stats['warm'] == '1', f'Wrong DNN bound or cold start at {key}')
    check((cut == 'cut 0' and f[5] == '-') or cut.split()[:4] == ['cut', '1', 'best', f[5]],
          f'Cut trace mismatch at {key}')
    retry = int(stats.get('retry', 0))
    check(0 <= retry <= 3, f'Invalid DNN retry at {key}')
    counters['warm'] += 1
    counters['without_pool'] += bool(retry & 1)
    counters['cold_retry'] += bool(retry & 2)


def seeded_draw(key, fixes, side, idx, kids, paths, seed=SEED):
    """Check the eligible assignments, then reproduce coord.row_sample.followups."""
    other = 1 if side == 'r' else 0
    free = set(range(80)) - {pair[other] for pair in fixes}
    possible = {f'{key},{idx}:{j}' if side == 'r' else f'{key},{j}:{idx}' for j in free}
    check(kids == len(paths) == len(set(paths)) and set(paths) <= possible, f'Invalid child frame at {key}')
    return sorted(paths, key=lambda k: sha256(f'{seed}:{k}'.encode()).digest())[:2]


def traces(folder, manifest, frame, *, run=RUN, seed=SEED, first_solves=None):
    m = manifest
    check(m['run'] == run and m['instance'] == 'tai80b.dat' and m['trace'] and not m['flags'] and
          not m['units_without_nodes'] and not m['dnn_missing'] and not m['units_missing_nodes'],
          'Wrong run or incomplete export')
    roots, draws, seen, counters = {}, defaultdict(list), set(), Counter()
    eligible = set()
    frames = m['survey_frames'].copy()
    with gzip.open(folder/'nodes.txt.gz', 'rt') as nf, gzip.open(folder/'dnn.txt.gz', 'rt') as df:
        for record in nf:
            f = record.split()
            check(len(f) == 12 and f[0] == 'node' and f[1] in ('2', '3') and
                  float(f[6]) == CUTOFF and f[7] in ('Q', 'P', 'D', 'C', 'B'),
                  f'Unexpected node record {record.strip()}')
            depth, key = int(f[1]), f[2]
            fixes = [tuple(map(int, pair.split(':'))) for pair in key.split(',')]
            check(key not in seen and key == ','.join(f'{i}:{j}' for i, j in fixes) and len(fixes) == depth
                  and all(len(set(a)) == depth and 0 <= min(a) <= max(a) < 80 for a in zip(*fixes)),
                  f'Bad or duplicate path {key}')
            seen.add(key)
            kids = 0
            if f[7] == 'B':
                kids = int(f[10])
                side, idx = f[9][0], int(f[9][1:])
                check(0 <= kids <= 80-depth and side in ('r', 'c') and 0 <= idx < 80 and
                      all(pair['rc'.index(side)] != idx for pair in fixes), f'Invalid branch at {key}')
            else:
                check(f[8:11] == ['-', '-', '-'], f'Unexpected children at {key}')
            node = Node(f[7], f[9], kids, float(f[11])/3600)
            check(0 <= node.hours < math.inf, f'Invalid CPU at {key}')
            if depth == 2:
                check(key in frame, f'Off-plan root {key}')
                roots[key] = node
                if kids:
                    eligible.update(seeded_draw(key, fixes, side, idx, kids, frames.pop(key, []), seed))
            else:
                parent = key.rsplit(',', 1)[0]
                check(key in eligible, f'Missing parent, wrong line or impossible seeded draw at {key}')
                draws[parent].append(node)
                check(len(draws[parent]) <= min(2, roots[parent].kids), f'Excess draws at {parent}')
            if f[4] != '-':
                trace = next(df, '')
                check_dnn(trace, f, counters)
                if depth == 2 and first_solves is not None:
                    t = trace.split(' | ')[1].split()
                    first_solves[key] = (float(f[4]), float(t[t.index('cpu')+1])/3600, int(t[t.index('iters')+1]))
            else:
                check(f[7] in ('P', 'Q') and f[5] == '-', f'Missing DNN decision at {key}')
        check(not next(df, ''), 'Extra DNN trace records')
    check(len(seen) == m['node_lines'] == m['units_merged'] and
          counters['warm'] == m['dnn_nodes'] == m['dnn_lines'], 'Unit or trace count mismatch')
    check(not frames, 'Unexpected child frames')
    return roots, draws, counters


def repeats(roots):
    old = {}
    with gzip.open(ROOT/'infra/phase1/runs/tai80b-depth2/nodes.txt.gz', 'rt') as f:
        for record in f:
            fields = record.split()
            key = fields[2]
            if key.startswith(tuple(p + ',75:' for p in PARENTS)):
                old[key] = fields[7], fields[9], int(fields[10]) if fields[7] == 'B' else 0
    check(len(old) == 8, 'Expected eight archived r75 decisions')
    common = sorted(old.keys() & roots.keys())
    changed = [k for k in common if old[k] != roots[k][:3]]
    print(f'Prior r75 decisions repeated {len(common)}/8, matching outcome, line and children '
          f'{len(common) - len(changed)}/{len(common)}')
    for k in changed:
        print(f'  {k} earlier {old[k]} now {roots[k][:3]}')


def estimate(group, roots, draws, measure):
    """One independent uniform sample without replacement per depth-2 survivor."""
    total = var = 0.
    for key in group:
        size = roots[key].kids
        if size:
            values = [measure(x) for x in draws[key]]
            n = len(values)
            total += size * sum(values) / n
            if n < size:
                var += size * (size-n) * variance(values) / n
    return total, math.sqrt(var)


def predictions(nodes, groups, roots):
    if not all(x.get('mass') is not None and x.get('xbar') is not None for x in nodes):
        return
    with gzip.open(Path(__file__).with_name('scores.gz'), 'rt') as f:
        qpb = {f'6:{v[1]},{v[2]}:{v[3]}': float(v[5]) for v in map(str.split, f) if v[0] == 'cell'}
    scores = {x['key']: (x['mass'], x['xbar'], -qpb[x['key']]) for x in nodes}
    check(all(math.isfinite(v) for row in scores.values() for v in row), 'Invalid prediction score')
    print('Within each line, correct branching vs closed pairs (kids > 0 vs 0). Ties count half.')
    print('parent line   higher mass   higher xbar   lower child QPB')
    for (p, i), keys in groups.items():
        opened = [scores[k] for k in keys if roots[k].kids > 0]
        closed = [scores[k] for k in keys if roots[k].kids == 0]
        n = len(opened) * len(closed)
        correct = [sum((a[j] > b[j]) + 0.5 * (a[j] == b[j]) for a in opened for b in closed)
                   for j in range(3)]
        print(f'{p}    r{i}', *(f'{v:g}/{n}'.rjust(13) if n else '          n/a' for v in correct))


def report(folder, draw=None):
    m = json.loads((folder/'manifest.json').read_text())
    sample = json.loads((draw or folder/'sample.json').read_text())
    frame = design(sample)
    roots, draws, counts = traces(folder, m, frame)
    print(f"{RUN}  {m['generated_at']}  ledger {m['status']}  {len(roots)}/316 depth-2 nodes")
    print(f"Warm DNN starts {counts['warm']}, retries without pool {counts['without_pool']}, "
          f"cold retries {counts['cold_retry']}. Retry CPU included.")
    repeats(roots)
    groups = {(p, i): sorted(k for k in roots if k.startswith(f'{p},{i}:')) for p in PARENTS for i in ROWS}
    print('Measured node CPU hours. Draw counts use merged depth-2 decisions only.')
    print('parent line   d2  d2 h   branching   d3 made   d3 draws    d3 h')
    actual = {}
    for (p, i), keys in groups.items():
        actual[p, i] = sum(roots[k].hours for k in keys)
        kids = [roots[k].kids for k in keys]
        rows = [x for k in keys for x in draws[k]]
        needed = sum(min(2, n) for n in kids)
        print(f'{p}    r{i}  {len(keys):3} {actual[p,i]:6.2f} {sum(n>0 for n in kids):8} {sum(kids):10} '
              f'{len(rows):6}/{needed:<3} {sum(x.hours for x in rows):8.2f}')
    if (m['status'] != 'finished' or m['units_not_merged'] or roots.keys() != frame or
            any(len(draws[k]) != min(2, node.kids) for k, node in roots.items())):
        print('Incomplete sample. Estimates withheld until all draws merge.')
        return False
    print('Estimated CPU hours and depth-4 counts, sampling SE in parentheses.')
    print('parent line     d3 h (SE)       d2 + d3 h        d4 made (SE)')
    for p in PARENTS:
        totals = {}
        for i in ROWS:
            group = groups[p, i]
            h, se = estimate(group, roots, draws, lambda x: x.hours)
            k, sk = estimate(group, roots, draws, lambda x: x.kids)
            totals[i] = actual[p, i] + h, se
            print(f'{p}    r{i} {h:9.2f} ({se:7.2f}) {totals[i][0]:11.2f} {k:12.1f} ({sk:9.1f})')
        diff = totals[11][0] - totals[75][0]
        scale = totals[75][0]
        pct = f' ({100*diff/scale:+.1f}%)' if scale else ''
        print(f'  r11 minus r75 through depth 3 {diff:+.2f} CPU h{pct}, '
              f'SE {math.hypot(totals[11][1],totals[75][1]):.2f} h')
    print('Sampling SE assumes independent sibling draws. Two draws can miss rare costly children.')
    print('These totals exclude selection and screening at depth 1 and all work below depth 3.')
    predictions(sample['nodes'], groups, roots)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--collect', action='store_true', help='fetch the AWS traces before reporting')
    group.add_argument('--collected', action='store_true', help='use the existing local collect')
    parser.add_argument('--push', action='store_true', help='publish only a complete, checked sample')
    parser.add_argument('folder', nargs='?', type=Path, help='offline copy containing all four input files')
    args = parser.parse_args()
    if args.folder:
        if args.collect or args.collected or args.push:
            parser.error('An explicit folder is for offline reporting only')
        report(args.folder)
        return
    sys.path.insert(0, str(ROOT / 'infra/phase1'))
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
        finish.publish(run, {run/'rows.txt': text.getvalue()}, sample_files=('sample.json', *files))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, KeyError, IndexError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f'Cannot report {RUN} ({error})')
