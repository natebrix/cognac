"""Offline packet opportunities and a same-parent line comparison. Run from Cognac root."""
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, 'experiments/triangle_slack/tai80b/grouped')
sys.path.insert(0, 'experiments/tai60b_lines')
from group_history import instance, read
from score import read_arm


def labels(a, limit):
    """Single linkage on the whole original distance matrix, including fixed rows."""
    ids = list(range(len(a)))
    for i, row in enumerate(a):
        for j in range(i):
            if row[j] <= limit and ids[i] != ids[j]:
                src, dst = ids[i], ids[j]
                ids = [dst if k == src else k for k in ids]
    return ids


def opportunity(records, ids):
    # Any represented component may be protected. This treats every proper
    # complement of size >=4 as a candidate, including size exactly four.
    blocks = Counter(ids[i] for i in records)
    assert sum(blocks.values()) == len(records)
    candidates = []
    for b in blocks:
        outside = [x for i, x in records.items() if ids[i] != b]
        if len(outside) >= 4:
            candidates.append(outside)
    # Optimistic retrospective comparisons, one packet at most per line.
    # A candidate qualifies when all its children closed individually.
    def best(outcomes):
        return max((sum(float(x[-1]) for x in group) for group in candidates
                    if all(x[7] in outcomes for x in group)), default=0.)
    return sorted(blocks.values()), len(candidates), best('D'), best('DC')


def columns():
    name = 'tai60b-next-base'
    nodes, children = read(name)
    a, _ = instance('tai60b')
    diameter = max(map(max, a))
    lines = []
    for path, x in nodes.items():
        if x[7] != 'B' or x[9][0] != 'c':
            continue
        records = {}
        for fix, child in children[path].items():
            i, j = map(int, fix.split(':'))
            assert j == int(x[9][1:]) and i not in records
            records[i] = child
        assert len(records) == int(x[10])
        lines.append((path, x[9], records))
    total = sum(float(x[-1]) for x in nodes.values())
    widths = Counter(len(r) for _, _, r in lines)
    print(f'{name}, {total/3600:.3f} node CPU h, diameter {diameter}')
    print(f'All {len(lines)} column decisions. Survivor count x frequency:',
          ' '.join(f'{k}x{widths[k]}' for k in sorted(widths)))
    print('Proper complements of at least 4 survivors. D and DC are separate hindsight maxima.')
    print('D = all children closed in first DNN. DC also allows cut-phase closures.')
    print('No packet solve or marginal ranking. No credit for partial hits. No costs subtracted.')
    for pct in (10, 7, 5, None):
        limit = diameter * (pct or 10) // 100
        base = labels(a, limit)
        print('\n' + (f'{pct}%: limit {limit}' if pct else '10%, refining only unsplit lines'))
        print('depth line  n limit   block sizes         candidates  D sec   DC sec  path')
        tried = split = count = hits = 0
        dsum = dcsum = 0.
        for path, line, records in sorted(lines, key=lambda p: (len(p[0]), p[0])):
            cut, ids = limit, base
            if pct is None and len(records) >= 4:
                # Largest threshold <= limit which separates any two survivors.
                while cut and len({ids[i] for i in records}) == 1:
                    cut -= 1
                    ids = labels(a, cut)
            sizes, candidates, d, dc = opportunity(records, ids)
            if len(records) < 4:
                assert not candidates
                continue
            split += len(sizes) > 1
            tried += candidates > 0
            count += candidates
            hits += dc > 0
            dsum += d
            dcsum += dc
            print(f'{len(path):5} {line:4} {len(records):2} {cut:5}   '
                  f'{"+".join(map(str,sizes)):18} {candidates:10} {d:7.1f} {dc:8.1f}  {",".join(path)}')
        print(f'{split} split lines, {count} candidates across {tried} lines, {hits} with DC credit')
        print(f'D {dsum/3600:.3f} h ({100*dsum/total:.2f}%), DC {dcsum/3600:.3f} h ({100*dcsum/total:.2f}%)')


def same_parent():
    print('\ntai60b_lines, older pre-RC study, deduplicated by the last trace per child')
    print('line  children  branching  child CPU s  D+C CPU s  B CPU s')
    for line in ('r1', 'c26'):
        p, kids = read_arm(Path('experiments/tai60b_lines/runs') / line / 'nodes.txt')
        assert p['line'] == line and p['fixes'] == '44:45,43:58' and len(kids) == 58
        assert p['lb'] == 606452857.5333 and p['cutoff'] == 608215054.05
        assert all(k['out'] in ('D', 'C', 'B') for k in kids)
        br = [k for k in kids if k['out'] == 'B']
        total = sum(k['cpu'] for k in kids)
        hard = sum(k['cpu'] for k in br)
        print(f'{line:4} {len(kids):9} {len(br):10} {total:12.2f} {total-hard:10.2f} {hard:8.2f}')


if __name__ == '__main__':
    columns()
    same_parent()
