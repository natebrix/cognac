"""Summarize an exported tai80b frontier run offline, including partial exports."""
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import sys

RUN = 'tai80b-frontier'
RUNS = (RUN, 'tai80b-hyper-frontier')


def kids(row):
    return int(row[10]) if row[7] == 'B' else 0


def gap(row):
    bounds = [float(x) for x in row[3:6] if x != '-']
    if not bounds or row[6] == '-':
        return '-'
    return f'{max(0., float(row[6]) - max(bounds)):,.0f}'


def report(folder):
    m = json.loads((folder / 'manifest.json').read_text())
    if m['run'] not in RUNS or m['instance'] != 'tai80b.dat' or not m['trace']:
        sys.exit(f"Expected a traced export of {' or '.join(RUNS)}.")
    if m['units_without_nodes'] or m['dnn_missing']:
        sys.exit('Missing traces in merged units. Check manifest.json and collect again.')

    nodes, counts, packets = {}, Counter(), Counter()
    seen = set()
    with gzip.open(folder / 'nodes.txt.gz', 'rt') as f:
        for line in f:
            row = line.split()
            if len(row) != 12 or row[0] != 'node' or row[7] not in {'B','C','D','E','P','Q'}:
                sys.exit(f'Invalid node record {line.strip()}')
            path = tuple(row[2].split(',')) if row[2] != '-' else ()
            key = frozenset(path)
            if len(key) != len(path) or len(path) != int(row[1]) or key in seen:
                sys.exit(f'Duplicate or invalid path {path}')
            seen.add(key)
            nodes[path] = row
            if path:
                counts[path[:-1]] += 1
    if () not in nodes or len(nodes) != m['node_lines']:
        sys.exit('Missing root or node count mismatch.')
    for path, count in counts.items():
        if path not in nodes or count > kids(nodes[path]):
            sys.exit(f'Missing parent or extra children at {path}')

    expected = {frozenset(p) for p, row in nodes.items() if row[4] != '-'}
    if len(expected) != m['dnn_nodes'] or len(expected) != m['dnn_lines']:
        sys.exit('DNN manifest counts disagree with nodes.')
    with gzip.open(folder / 'dnn.txt.gz', 'rt') as f:
        for line in f:
            head, *sections = line.strip().split(' | ')
            key = frozenset(head.split()[5:])
            if key not in expected:
                sys.exit(f'Unexpected or duplicate DNN trace {head}')
            expected.remove(key)
            for section in sections:
                if section.startswith('geo '):
                    _, kind, *fields = section.split(' ids ')[0].split()
                    v = dict(zip(fields[::2], fields[1::2]))
                    removed = int(v['removed'])
                    packets[kind, 'hits' if removed else 'misses'] += 1
                    packets[kind, 'children'] += removed
                    packets[kind, 'cpu'] += float(v['cpu'])
    if expected:
        sys.exit('Incomplete DNN trace.')

    print(f"{m['run']}   {m['generated_at']}   ledger {m['status']}")
    print(f"Frontier and {m['units_merged']} merged units only, {m['units_not_merged']} units unmerged.")
    print('A partial tree favors jobs that finish early. No extrapolation to the whole solve.')
    print(f'{len(nodes)} records, {sum(float(r[11]) for r in nodes.values())/3600:.3f} node CPU h including packets.')
    root = nodes[()]
    print(f'Root line {root[9]}, children {kids(root)}, gap {gap(root)}')
    generated = kids(root)
    for depth in (1, 2):
        rows = [r for p, r in nodes.items() if len(p) == depth]
        outcomes = Counter(r[7] for r in rows)
        print(f'Depth {depth} observed {len(rows)}/{generated} generated, {generated-len(rows)} outstanding, '
              f'{sum(kids(r) == 0 for r in rows)} closed, outcomes {dict(sorted(outcomes.items()))}')
        generated = sum(map(kids, rows))
    for kind in ('region', 'cell'):
        print(f"{kind} hits {packets[kind,'hits']}, misses {packets[kind,'misses']}, "
              f"removed {packets[kind,'children']}, CPU s {packets[kind,'cpu']:.3f}")
    print('Depth 1 gap is the positive shortfall to the node cutoff in objective units.')
    print('  fix fate line          gap     CPU s   depth 2 seen/generated')
    for p, row in sorted(nodes.items()):
        if len(p) == 1:
            print(f'{p[0]:>5} {row[7]:>4} {row[9]:>4} {gap(row):>12} {float(row[11]):9.1f}   {counts[p]}/{kids(row)}')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        sys.exit('Usage: frontier.py [exportdir]')
    default = Path(os.getenv('QAP_EXPORT_DIR') or 'infra/phase1/exports') / RUN
    report(Path(sys.argv[1]) if len(sys.argv) == 2 else default)
