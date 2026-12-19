"""Audit labels, checkpoint fingerprints and common-time accounting in records.json.gz."""
import gzip
import json
from pathlib import Path
import sys


def fields(s):
    tokens = s.split()
    return dict(zip(tokens[::2], tokens[1::2]))


def check_pair(a, b):
    x, y = a['node'].split(), b['node'].split()
    assert x[:9] == y[:9] and x[7] == 'B' and a['warm'] == b['warm']
    assert len(a['kept']) == int(x[10]) and len(b['kept']) == int(y[10])
    rc = fields(b['rc'])
    g, rows = b['geo'].split(' rows')
    q = fields(g[4:])
    assert y[9] == 'c'+q['col'] and q['depth'] == y[1]
    assert int(q['kids']) == int(rc['children']) - int(rc['excluded'])
    assert float(q['cutoff']) == float(y[6])
    outside = set(rows.split())
    assert len(outside) == int(q['outside'])
    k = int(q['kids'])
    eligible = float(q['share']) >= .9 and 4 <= len(outside) < k
    assert int(q['attempted']) == eligible
    assert int(q['hit']) == (eligible and float(q['lb']) > float(q['cutoff']))
    assert int(q['steps']) <= 200
    removed = outside if q['hit'] == '1' else set()
    assert k - len(removed) == len(b['kept']) and removed.isdisjoint(b['kept'])
    return q, removed


def cost(a):
    return float(a['node'].split()[-1])


def compare(i, a):
    b = a['alternative']
    q, removed = check_pair(a, b)
    _, row, rs, col, cs = b['contest'].split()
    assert row == a['node'].split()[9] == 'r18' and float(rs) >= float(cs)
    assert col == b['node'].split()[9] and set(a['kept']) == set(a['children'])
    print(f'19:{i:2}  {row} {len(a["kept"]):2}   {col} {int(q["kids"]):2} -> {len(b["kept"]):2}', end='')
    if i == '26':
        assert not removed and col == 'c12'
        print('   ineligible')
        return
    assert col == 'c26' and len(removed) > 0 and b['kept'] == {'18': a['kept']['26']}
    extra = {j: v for j, v in a['children'].items() if j != '26'}
    assert all(v['node'].split()[7] in ('D', 'C') for v in extra.values())
    gross = sum(map(cost, extra.values()))
    delta = float(fields(b['rc'])['cpu']) - float(fields(a['rc'])['cpu'])
    print(f'   siblings {gross:.3f}  group {float(q["cpu"]):.3f}  RC change {delta:+.3f}')
    if not extra:
        return
    assert a['row']['26'] / sum(a['row'].values()) > .9
    for req, rec in zip(a['test'].splitlines(), [l for l in a['result'].splitlines()
                                                if l.startswith('group ')], strict=True):
        tag, line, cap, _, *ids = req.split()
        _, t, axis, n, it, lb, closed, _, cpu = rec.split()
        assert (t, axis) == (tag, line) and int(it) <= int(cap)
        assert int(n) == int(closed) == len(ids) and float(lb) > float(q['cutoff'])
        if tag == 'row-other':
            assert line == '18' and set(ids) == set(extra)
        else:
            assert line == '26' and set(map(int, ids)) == set(range(35)) - {18, 19}
        print(f'  {tag:9} group {float(cpu):.3f}  net {gross-float(cpu):+.3f}')


def audit(panel):
    assert set(map(int, panel)) == set(range(35))
    assert {i for i, a in panel.items() if a['node'].split()[7] == 'B'} == {'8','12','26','33'}
    lines = []
    for i in ('8','12','26','33'):
        a = panel[i]
        assert a['node'].split()[2] == '19:'+i
        compare(i, a)
        for j, v in a['children'].items():
            assert v['node'].split()[2] == f'19:{i},18:{j}'
            if v['node'].split()[7] == 'B':
                lines.append((i, j, v))
    assert len(lines) == 6
    print('c5  fixes             kept  removed  all CPU   displaced   group   net')
    total = gross = probes = count = pruned = grandchildren = 0
    for i, j, a in lines:
        b = a['screen']
        q, removed = check_pair(a, b)
        assert a['node'].split()[9] == 'c5' and q['col'] == '5'
        assert b['kept'] == {r: h for r, h in a['kept'].items() if r not in removed}
        assert removed == {r for r in a['kept'] if int(r) < 18}
        if i == '26':
            assert len(removed) == 18
            continue
        kids = a['children']
        assert j == '26' and set(kids) == set(a['kept'])
        for r, v in kids.items():
            x = v['node'].split()
            assert x[2] == f'19:{i},18:{j},{r}:5'
            if r in removed:
                assert x[7] == 'D'
            if x[7] == 'B':
                grandchildren += int(x[10])
        all_s = sum(map(cost, kids.values()))
        saved = sum(cost(kids[r]) for r in removed)
        t = float(q['cpu'])
        print(f'    19:{i:2},18:{j}       {len(kids)}     {len(removed)}    {all_s:7.3f}    {saved:7.3f}    {t:.3f}  {saved-t:.3f}')
        total += all_s
        gross += saved
        probes += t
        count += len(kids)
        pruned += len(removed)
    print(f'{pruned}/{count} avoided, {grandchildren} grandchildren retained, {total:.3f} CPU s, '
          f'{gross:.3f} displaced, {probes:.3f} spent, {gross-probes:.3f} net ({100*(gross-probes)/total:.2f}%)')


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name('records.json.gz')
    with gzip.open(path, 'rt') as f:
        audit(json.load(f))
