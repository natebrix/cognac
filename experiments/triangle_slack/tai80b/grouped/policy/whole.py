"""Match the three tai60b packet attempts to the fresh control, from the repo root."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from opportunities import instance, labels, read


def cpu(rows):
    return sum(float(x[-1]) for x in rows)


def audit():
    base, kids = read('tai60b-geo-base')
    on, kept = read('tai60b-geo-on')
    path = {frozenset(p): p for p in base}
    assert len(path) == len(base)
    runs = Path('infra/phase1/runs')
    records = [json.loads((runs / ('tai60b-geo-' + arm) / 'incumbent.json').read_text())
               for arm in ('base', 'on')]
    a, flow = instance('tai60b')  # symmetric A, flow[i][j] = B[i][j] + B[j][i]
    perm = records[0]['perm']
    assert sorted(perm) == list(range(len(a))) and perm == records[1]['perm']
    obj = sum(a[i][j] * flow[perm[i]][perm[j]] for i in range(len(a)) for j in range(i))
    assert obj == 608215054 and all(obj == r['obj'] for r in records)
    print('Both permutations agree, objective', obj)
    trace = runs / 'tai60b-geo-on/geo.txt'
    attempted, regions = set(), set()
    displaced = charge = 0.
    for rec in trace.read_text().splitlines()[1:]:
        key, packet = rec.split(' | ')
        p = path[frozenset(key.split()[3:])]
        assert p not in attempted and len(p) == int(key.split()[1])
        attempted.add(p)
        info, ids = packet.split(' ids ')
        kind, *fields = info.split()
        v = dict(zip(fields[::2], fields[1::2]))
        line = v['line']
        assert base[p][9] == on[p][9] == line
        fixed = line[1:]
        group = {f'{i}:{fixed}' if line[0] == 'c' else f'{fixed}:{i}' for i in ids.split()}
        assert len(group) == int(v['tested']) and group <= kids[p].keys()
        hit = int(v['removed']) > 0
        removed = group if hit else set()
        assert len(removed) == int(v['removed']) and kept[p].keys() == kids[p].keys() - removed
        assert hit == (float(v['lb']) > float(v['target']))
        assert all(kids[p][i][7] == 'D' for i in removed)
        if kind == 'region':
            regions.add(p)
        saved = cpu(kids[p][i] for i in removed)
        displaced += saved
        charge += float(v['cpu'])
        print(key, kind, line, len(removed), f'displaced {saved:.3f} s, proof {v["cpu"]} s')
    print(f'Matched net {displaced - charge:.3f} s')
    common = base.keys() & on.keys()
    assert all(base[p][9] == on[p][9] for p in common if base[p][7] == on[p][7] == 'B')
    same = [p for p in common - attempted if base[p][:-1] == on[p][:-1]]
    print(len(common), 'shared paths,', len(same), 'identical except CPU outside attempts')
    print('On minus base CPU on those paths', round(cpu(on[p] for p in same) - cpu(base[p] for p in same), 3))

    diameter = max(map(max, a))
    coarse, fine = labels(a, diameter // 10), labels(a, diameter // 20)
    cols = [p for p in base if base[p][9].startswith('c')]
    split = {p for p in cols if len({coarse[int(i.split(':')[0])] for i in kids[p]}) > 1}
    assert split == regions
    print(len(cols), 'columns,', len(split), 'spanning multiple 10% components')
    # Retrospective only. No Y diagonal or group bound is available here.
    assert [i for i, g in enumerate(fine) if g == fine[45]] == [45, 46, 47]
    for p in sorted(cols, key=len):
        if base[p][9] == 'c26' and len(kids[p]) >= 3:
            outside = [x for i, x in kids[p].items() if fine[int(i.split(':')[0])] != fine[45]]
            print('c26 depth', len(p), 'outside 45..47', Counter(x[7] for x in outside), round(cpu(outside), 3))


if __name__ == '__main__':
    audit()
