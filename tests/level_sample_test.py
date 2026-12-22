"""Exercise a stopped fleet's mixed ledger with real warm DNN nodes, entirely locally."""
from collections import Counter
import gzip
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brute_force import make_instance, write_dat
from rcbound_integration import PARAMS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from coord.backend import open_backend
from coord.coordinator import Coordinator
from coord.worker import Worker


def exercise(tmp):
    store = 'local:' + str(tmp / 'db')
    b = open_backend(store)
    a, flow, _ = make_instance('asymB', 7, random.Random(26))
    write_dat(tmp / 'x.dat', a, flow, None)
    (tmp / 'x.par').write_text(PARAMS.format(side=0, parent=0, child=0))

    def ctl(*args, expect_failure=False):
        p = subprocess.run([sys.executable, '-B', '-m', 'coord.qapctl', *args, '--backend', store],
                           cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=dict(os.environ, TMPDIR=str(tmp)), timeout=30)
        assert (p.returncode != 0) == expect_failure and 'Traceback' not in p.stdout, p.stdout
        return p.stdout

    opts = ['--instance', tmp / 'x.dat', '--params', tmp / 'x.par', '--ub', '100000',
            '--extra=-s none.sym', '--visibility', 'private', '--trace', '--slots', '2',
            '--large-depth', '2']
    sample = [*opts, '--sample-from', 'src', '--sample', 'level:2:4', '--sample-seed', '20261220']
    # A loose cutoff ensures every node at the two levels branches. Return
    # after one node to exercise the same saved parent references as on Spot.
    ctl('init', 'src', *opts, '--budget', '0.000001', '--reserve', '6')
    ctl('init', 'too-early', *sample, expect_failure=True)
    assert b.get_run('too-early') is None
    c = Coordinator(b, 'src')
    w = Worker(b, 'src', 1, workdir=str(tmp / 'worker'))

    def take(worker, depth, lease_only=False):
        msg = b.receive(worker.run_id, ['large', 'small'], 600)
        unit = worker._lease(msg)
        assert unit['by_depth'] == {str(depth): 1}, unit
        if not lease_only:
            assert worker._run_unit(0, msg, unit) in ('returned', 'done')
        return unit

    for _ in range(7):
        take(w, 1)
    assert c.merge_ready() == 7
    # The first 12 children fill the reserve singly. Other siblings
    # share units. Fully observe one parent and two children of another.
    queued = b.units_by_status('src', 'queued')
    assert Counter(u['nodes'] for u in queued) == {1: 12, 6: 5}
    for _ in range(8):
        take(w, 2)
    assert c.merge_ready() == 8
    # Simulate a worker cut off by the deadline, and a return awaiting merge.
    leased = take(w, 2, lease_only=True)
    awaiting = take(w, 2)
    assert b.get_unit('src', awaiting['uid'])['status'] == 'returned'
    assert leased['warm'] and leased['parent'] == awaiting['parent']

    def source_snapshot():
        return (b.get_run('src'), b.all_units('src'),
                {k: b.get_bytes(k) for k in b.list('runs/src/')})

    before = source_snapshot()
    for run in ('draw', 'repeat'):
        ctl('init', run, *sample)
    assert source_snapshot() == before
    draw = json.loads(b.get_bytes('runs/draw/sample.json'))
    assert draw == json.loads(b.get_bytes('runs/repeat/sample.json'))
    assert len(draw['parents']) == 7
    known = {x['key'] for p in draw['parents'] for x in p['known']}
    assert len(known) == 8 and sorted(len(p['known']) for p in draw['parents']) == [0] * 5 + [2, 6]
    chosen = draw['nodes']
    keys = {x['key'] for x in chosen}
    assert len(keys) == len(chosen) == 24 and keys.isdisjoint(known)
    assert set(Counter(k.split(',')[0] for k in keys).values()) == {4}
    assert {leased['uid'], awaiting['uid']} <= {x['uid'] for x in chosen}
    for x in chosen:
        p = next(p for p in draw['parents'] if p['key'] == x['key'].split(',')[0])
        assert p['generated'] == 6 and x['pi'] == 4 / (6 - len(p['known']))
        assert x['w'] == 1 / x['pi']
    assert b.count_by_status('draw') == {'queued': len(chosen)}

    # Every input contributing to the survey must belong to this problem. An
    # explicit legacy migration can bind an old input, never override a mismatch.
    key = leased['in_key']
    magic, header, payload = before[2][key].split(b'\n', 2)
    assert magic == b'QAP-STATE 11'
    fields, problem = header.split(b' problem ')
    wrong = b'1' if problem[:1] != b'1' else b'0'
    b.put_bytes(key, b'\n'.join([magic, fields + b' problem ' + wrong + problem[1:], payload]))
    assert 'different problem' in ctl('init', 'wrong', *sample, '--allow-legacy-state', expect_failure=True)
    b.put_bytes(key, b'\n'.join([b'QAP-STATE 10', fields, payload]))
    assert 'no problem identity' in ctl('init', 'unbound', *sample, expect_failure=True)
    ctl('init', 'legacy', *sample, '--allow-legacy-state')
    assert b.get_bytes('runs/legacy/totals.state').splitlines()[1] == header
    b.put_bytes(key, before[2][key])

    # The sampled run owns its own warm states. A fresh initialization
    # must refuse missing input or missing warm data instead of going cold.
    for i, k in enumerate([leased['in_key'], 'runs/src/warm/' + leased['warm'][0]]):
        b.delete(k)
        ctl('init', f'bad{i}', *sample, expect_failure=True)
        assert b.get_run(f'bad{i}') is None
        b.put_bytes(k, before[2][k])

    c = Coordinator(b, 'draw', log=lambda s: None)
    w = Worker(b, 'draw', 1, workdir=str(tmp / 'draw'))
    for _ in chosen:
        take(w, 2)
    assert c.merge_ready() == len(chosen)
    assert b.count_by_status('draw') == {'merged': len(chosen)}
    assert c.loop(max_wall=2, poll=.01)
    assert 'measured 24 nodes at depth 2' in ctl('readout', 'draw')
    ctl('export', 'draw', '--out', tmp / 'export')
    with gzip.open(tmp / 'export/nodes.txt.gz', 'rt') as f:
        rows = [line.split() for line in f]
    assert len(rows) == len(keys) and {x[2] for x in rows} == keys
    assert all(x[1] == '2' and x[7] == 'B' and x[10] == '5' for x in rows)
    with gzip.open(tmp / 'export/dnn.txt.gz', 'rt') as f:
        traces = f.readlines()
    assert len(traces) == len(keys) and all(' warm 1 ' in line for line in traces)
    assert source_snapshot() == before


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        tempfile.tempdir = d
        exercise(Path(d))
    print('PASS level sample: mixed source ledger unchanged, one warm decision per selected node')
