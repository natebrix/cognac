"""Exercise overlapping row and column partitions and a sampled next level on a local ledger."""
from base64 import b64decode
from collections import Counter
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import struct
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
    a, flow, _ = make_instance('asymB', 7, random.Random(9))
    write_dat(tmp / 'x.dat', a, flow, None)
    (tmp / 'x.par').write_text(PARAMS.format(side=0, parent=0, child=0))

    def ctl(*args, reject=False):
        p = subprocess.run([sys.executable, '-B', '-m', 'coord.qapctl', *args, '--backend', store],
                           cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=dict(os.environ, TMPDIR=str(tmp)), timeout=30)
        assert (p.returncode != 0) == reject and 'Traceback' not in p.stdout, p.stdout
        return p.stdout

    def process(worker, depth, count):
        for _ in range(count):
            msg = b.receive(worker.run_id, ['large', 'small'], 600)
            assert msg, (worker.run_id, depth)
            u = worker._lease(msg)
            assert u['by_depth'] == {str(depth): 1} and (depth == 1 or u['warm']), u
            assert worker._run_unit(0, msg, u) in ('returned', 'done')

    # The loose cutoff leaves all children open. The root takes r5,
    # then r0. Keep one parent's children in singletons and another's grouped.
    opts = ['--instance', tmp / 'x.dat', '--params', tmp / 'x.par', '--ub', '100000',
            '--visibility', 'private', '--trace', '--slots', '2', '--large-depth', '2']
    ctl('init', 'src', *opts, '--budget', '0.000001', '--reserve', '9')
    source = Coordinator(b, 'src')
    worker = Worker(b, 'src', 1, workdir=str(tmp / 'worker'))
    process(worker, 1, 7)
    assert source.merge_ready() == 7
    assert Counter(u['nodes'] for u in b.units_by_status('src', 'queued')) == {1: 18, 6: 4}

    def snapshot():
        return (b.get_run('src'), b.all_units('src'),
                {k: b.get_bytes(k) for k in b.list('runs/src/')})

    before = snapshot()
    spec = 'rows:5:0,5:1,0:2'
    sample = [*opts, '--sample-from', 'src', '--sample-seed', '20261220', '--sample']
    # Duplicate or fixed lines, absent parents, and misidentified stock rows are invalid.
    for i, rivals in enumerate(('0,0', '1,3', 'r0.c2', 'r0.c2,r0.r1,r0.r1', 'r0.c0,r0.r1',
                               'r0.r5,r0.r1', 'r0.c2.c2,r0.r1', 'r1.r0,r0.r1', 'r0.c2,r0.c7',
                               'r0.c2,r0', 'r0.c2,r0.z3', 'r0.c02,r0.c1')):
        ctl('init', f'bad{i}', *sample, f'rows:5:0,5:{rivals}:2', reject=True)
        assert b.get_run(f'bad{i}') is None

    expected = {f'5:{col},{row}:{j}' for col in (0, 5) for row in (1, 0)
                for j in range(7) if j != col}
    for run in ('draw', 'repeat'):
        ctl('init', run, *sample, spec)
        assert b.count_by_status(run) == {'queued': len(expected)}
    draw = json.loads(b.get_bytes('runs/draw/sample.json'))
    assert draw['meta']['rows'] == [1, 0] and 'lines' not in draw['meta']
    assert draw == json.loads(b.get_bytes('runs/repeat/sample.json'))
    assert {x['key'] for x in draw['nodes']} == expected
    assert {p['key']: p['line'] for p in draw['parents']} == {'5:0': 'r0', '5:5': 'r0'}
    assert any(p['max_prediction'] > p['bound'] for p in draw['parents'])
    # Independently unpack the parent's upper triangle by enumerating cells.
    for p in draw['parents']:
        token = before[2]['runs/src/warm/' + p['warm']]
        header, dim, _, has_y, raw = token.split(b':', 4)
        assert (header, dim, has_y) == (b'dnn32', b'6', b'1')
        tri = [(i, j) for i in range(37) for j in range(i, 37)]
        vals = [v for v, in struct.iter_unpack('=f', b64decode(raw))]
        y = dict(zip(tri, vals[len(tri):]))
        for x in draw['nodes']:
            parent, fix = x['key'].split(',')
            if parent == p['key']:
                i, j = map(int, fix.split(':'))
                locs = [a for a in range(7) if a != int(parent.split(':')[1])]
                r = 1 + 6*i + locs.index(j)
                assert x['mass'] == y[r,r] and x['xbar'] == y[0,r]
    for u in b.all_units('draw'):
        lines = b.get_bytes(u['in_key']).decode().splitlines()
        node, = [l.split() for l in lines if l.startswith('node ')]
        assert node[2] == node[3]  # no prediction carried over from a different fix
        assignment = node[5:12]
        p = next(p for p in draw['parents'] if p['key'] == '5:' + assignment[5])
        assert float(node[2]) == p['bound'] and u['warm'] == [p['warm']]
        assert b.get_bytes('runs/draw/warm/' + p['warm']) == before[2]['runs/src/warm/' + p['warm']]
    assert snapshot() == before

    def run_panel(run, expected):
        c = Coordinator(b, run, log=lambda s: None)
        w = Worker(b, run, 1, workdir=str(tmp / run))
        for depth, n in ((2, len(expected)), (3, 2 * len(expected))):
            process(w, depth, n)
            assert c.merge_ready() == n
            if depth == 2:
                c = Coordinator(b, run, log=lambda s: None)
                assert c.units_expected == 3 * len(expected)
                assert c.units_merged == len(expected)
        assert b.count_by_status(run) == {'merged': 3 * len(expected)}
        assert c.loop(max_wall=2, poll=.01)
        # collect.sh reads the third line as a machine-readable verdict.
        assert ctl('readout', run).splitlines()[2] == '**COMPLETE**'
        ctl('export', run, '--out', tmp / run / 'export')
        with gzip.open(tmp / run / 'export/nodes.txt.gz', 'rt') as f:
            rows = [line.split() for line in f]
        with gzip.open(tmp / run / 'export/dnn.txt.gz', 'rt') as f:
            traces = f.readlines()
        assert len(rows) == len(traces) == 3 * len(expected)
        assert all(' warm 1 ' in line for line in traces)
        assert {r[2] for r in rows if r[1] == '2'} == expected
        assert all(r[7] == 'B' and int(r[10]) == 7 - int(r[1]) for r in rows)
        children = {r[2] for r in rows if r[1] == '3'}
        # Reconstruct all five candidates per parent from its recorded line,
        # including column branches. Check the draw independently of stack order.
        frames = json.loads((tmp / run / 'export/manifest.json').read_text())['survey_frames']
        assert set(frames) == expected
        wanted = set()
        for r in rows:
            if r[1] != '2':
                continue
            parent, line = r[2], r[9]
            fixed = [pair.split(':') for pair in parent.split(',')]
            choices = []
            for j in map(str, range(7)):
                i, k = (line[1:], j) if line[0] == 'r' else (j, line[1:])
                if all(i != x and k != y for x, y in fixed):
                    choices.append(f'{parent},{i}:{k}')
            assert len(choices) == 5 and sorted(choices) == sorted(frames[parent])
            choices.sort(key=lambda path: sha256(f'20261220:{path}'.encode()).digest())
            wanted.update(choices[:2])
        assert children == wanted
        return children

    first = run_panel('draw', expected)
    assert first == run_panel('repeat', expected)

    # An intersection is the same ordered assignment with the same state and
    # sample seed. Expect exactly one solve and one shared pair of follow-ups.
    ctl('init', 'mixed', *sample, 'rows:5:0,5:r0.r1.c2,r0.c1:2')
    mixed = json.loads(b.get_bytes('runs/mixed/sample.json'))
    assert mixed['meta']['lines'] == {'5:0': ['r0', 'r1', 'c2'], '5:5': ['r0', 'c1']}
    assert 'rows' not in mixed['meta'] and mixed['parents'] == draw['parents']
    cells = ({f'5:0,{i}:{j}' for i in range(7) if i != 5 for j in range(1, 7) if i in (0, 1) or j == 2}
             | {f'5:5,{i}:{j}' for i in range(7) for j in range(7) if i != 5 and j != 5 and (i == 0 or j == 1)})
    assert len(mixed['nodes']) == len(cells) == 27
    assert {x['key'] for x in mixed['nodes']} == cells
    assert b.count_by_status('mixed') == {'queued': len(cells)}
    second = run_panel('mixed', cells)
    assert second & first == {k for k in first if k.rsplit(',', 1)[0] in cells}
    assert snapshot() == before

    # Concurrent sends can put a different parent's child first. Take one
    # singleton and check that exact parent on either side of the merge.
    held = []
    while True:
        msg = b.receive('src', ['large', 'small'], 600)
        assert msg, 'no singleton in the source queue'
        unit = b.get_unit('src', msg.body['uid'])
        if unit['nodes'] == 1:
            break
        held.append(msg)
    for other in held:
        b.release(other)
    lines = b.get_bytes(unit['in_key']).decode().splitlines()
    node, = [line.split() for line in lines if line.startswith('node ')]
    assignment = node[5:12]
    col = int(assignment[5])
    assert 0 <= col < 7
    # Include every free row so the recorded line is always among the rivals.
    selected = f'rows:5:{col}:0,1,2,3,4,6:2'
    ctl('init', 'whole', *sample, selected)
    assert b.count_by_status('whole') == {'queued': 36}
    assert worker._run_unit(0, msg, worker._lease(msg)) in ('returned', 'done')
    assert source.merge_ready() == 1
    assert f'siblings pending at 5:{col}' in ctl('init', 'partial', *sample, selected, reject=True)
    assert b.get_run('partial') is None


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        tempfile.tempdir = d
        exercise(Path(d))
    print('PASS row sample: unchanged source, legacy and mixed lines, shared intersections and reproducible follow-ups')
