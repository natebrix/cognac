"""Follow a mixed sample of warm starts to enumeration using the local backend."""
from collections import Counter
import gzip
from hashlib import sha256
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
from coord.common import unit_key
from coord.coordinator import Coordinator
from coord.worker import Worker


def children(row):
    """Enumerate free locations or facilities independently of the solver's stack order."""
    key, line = row[2], row[9]
    fixed = [pair.split(':') for pair in key.split(',')]
    paths = []
    for j in map(str, range(7)):
        r, c = (line[1:], j) if line[0] == 'r' else (j, line[1:])
        if all(r != x and c != y for x, y in fixed):
            paths.append(f'{key},{r}:{c}')
    assert len(paths) == int(row[10])
    return sorted(paths)


def chosen(frames, cap):
    def rank(path):
        return sha256(f'1234:{path}'.encode()).digest()
    return {key for paths in frames.values() for key in sorted(paths, key=rank)[:cap]}


def exercise(tmp):
    store = 'local:' + str(tmp / 'db')
    b = open_backend(store)
    a, flow, _ = make_instance('asymB', 7, random.Random(26))
    write_dat(tmp / 'x.dat', a, flow, None)
    (tmp / 'x.par').write_text(PARAMS.format(side=0, parent=0, child=0))

    def ctl(*args, reject=False):
        p = subprocess.run([sys.executable, '-B', '-m', 'coord.qapctl', *args, '--backend', store],
                           cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           env=dict(os.environ, TMPDIR=str(tmp)), timeout=30)
        assert (p.returncode != 0) == reject and 'Traceback' not in p.stdout, p.stdout
        return p.stdout

    def export(run):
        path = tmp / run / 'export'
        ctl('export', run, '--out', path)
        with gzip.open(path / 'nodes.txt.gz', 'rt') as f:
            rows = [line.split() for line in f]
        manifest = json.loads((path / 'manifest.json').read_text())
        assert manifest['node_lines'] == len(rows) == len({row[2] for row in rows})
        assert not manifest['units_without_nodes'] and not manifest['dnn_missing']
        return {row[2]: row for row in rows}, manifest

    def process(worker, n):
        depths = Counter()
        for _ in range(n):
            msg = b.receive(worker.run_id, ['large', 'small'], 600)
            assert msg, (worker.run_id, depths)
            u = worker._lease(msg)
            depth = u['depth_min']
            assert u['by_depth'] == {str(depth): 1} and (depth == 1 or u['warm']), u
            result = worker._run_unit(0, msg, u)
            assert result == ('returned' if worker.run_id == 'src' else 'done'), (u, result)
            depths[depth] += 1
        return depths

    def snapshot(run):
        return (b.get_run(run), b.all_units(run),
                {k: b.get_bytes(k) for k in b.list(f'runs/{run}/')})

    opts = ['--instance', tmp / 'x.dat', '--params', tmp / 'x.par', '--ub', '100000',
            '--extra=-s none.sym', '--visibility', 'private', '--trace', '--slots', '2',
            '--large-depth', '2']
    sample = [*opts, '--sample-from', 'src', '--sample-seed', '1234', '--sample']
    # Force one pop per source return. The loose cutoff keeps every child
    # until the three remaining facilities are enumerated at depth four.
    ctl('init', 'src', *opts, '--budget', '0.000001', '--reserve', '6')
    source = Coordinator(b, 'src')
    worker = Worker(b, 'src', 1, workdir=str(tmp / 'worker'))
    for depth, count in ((1, 7), (2, 8)):
        assert process(worker, count) == {depth: count}
        assert source.merge_ready() == count
    prefix, _ = export('src')
    known = {k for k, r in prefix.items() if r[1] == '2'}
    assert len(known) == 8 and all(prefix[k][10] == '5' for k in known)
    before = snapshot('src')

    ctl('init', 'draw', *sample, 'level:2:4')
    draw = json.loads(b.get_bytes('runs/draw/sample.json'))
    assert len(draw['nodes']) == 24
    c = Coordinator(b, 'draw', log=lambda s: None)
    w = Worker(b, 'draw', 1, workdir=str(tmp / 'draw'))
    assert process(w, 24) == {2: 24}
    assert c.merge_ready() == 24 and c.loop(max_wall=2, poll=.01)
    prior, _ = export('draw')
    assert set(prior) == {x['key'] for x in draw['nodes']}
    assert all(r[7] == 'B' and r[10] == '5' for r in prior.values())
    previous = snapshot('draw')

    spec = [*sample, 'tail:draw:2:3:2']
    ctl('init', 'tail', *spec)
    tail = json.loads(b.get_bytes('runs/tail/sample.json'))
    assert tail['previous'] == draw
    assert {line.split()[2]: line.split() for line in tail['prefix']} == prefix
    assert {line.split()[2]: line.split() for line in tail['draw_traces']} == prior
    assert tail['direct_frames'] == {k: children(prefix[k]) for k in known}
    assert [x for x in tail['nodes'] if x['depth'] == 2] == draw['nodes']
    direct = [x for x in tail['nodes'] if x['depth'] == 3]
    assert len(direct) == 16 and {x['key'] for x in direct} == chosen(tail['direct_frames'], 2)
    assert all(x['pi'] == 2/5 and x['w'] == 5/2 for x in direct)
    assert b.count_by_status('tail') == {'queued': 40}

    # Direct children reach enumeration one merge earlier than the replays.
    # Restart between waves to check the dynamic counts and child splits.
    w = Worker(b, 'tail', 1, workdir=str(tmp / 'tail'))
    c = Coordinator(b, 'tail', log=lambda s: None)
    total = 0
    for wave in ({2: 24, 3: 16}, {3: 72, 4: 32}, {4: 144}):
        n = sum(wave.values())
        assert process(w, n) == wave
        assert c.merge_ready() == n
        total += n
        c = Coordinator(b, 'tail', log=lambda s: None)
        assert c.units_merged == total
        assert c.units_expected == total + 3 * wave.get(2, 0) + 2 * wave.get(3, 0)
    assert b.count_by_status('tail') == {'merged': 288}
    assert c.loop(max_wall=2, poll=.01)
    assert ctl('readout', 'tail').splitlines()[2] == '**COMPLETE**'
    assert b.get_run('tail')['incumbent']['obj'] == 100000
    rows, manifest = export('tail')
    assert len(rows) == manifest['units_merged'] == 288
    assert all(rows[key][:11] == row[:11] for key, row in prior.items())
    assert all(r[7] == ('E' if r[1] == '4' else 'B') for r in rows.values())
    frames = manifest['survey_frames']
    assert set(frames) == {k for k, r in rows.items() if r[7] == 'B'}
    assert all(sorted(paths) == children(rows[k]) for k, paths in frames.items())
    expected = {x['key'] for x in tail['nodes']}
    for depth, cap in [('2', 3), ('3', 2)]:
        expected |= chosen({k: v for k, v in frames.items() if rows[k][1] == depth}, cap)
    assert set(rows) == expected
    with gzip.open(tmp / 'tail/export/dnn.txt.gz', 'rt') as f:
        traces = f.readlines()
    assert len(traces) == 112 and all(' warm 1 ' in line for line in traces)
    assert snapshot('src') == before and snapshot('draw') == previous

    # Losing a recorded decision must not turn a replay into a zero-child leaf.
    unit = b.all_units('draw')[0]
    trace = unit_key('draw', unit['uid'], f"a{unit['attempt']}", 'nodes.txt')
    b.delete(trace)
    assert 'missing source trace' in ctl('init', 'lost', *spec, reject=True)
    assert b.get_run('lost') is None
    b.put_bytes(trace, previous[2][trace])

    # The original depth-two sample is no longer valid after another merge.
    assert process(worker, 1) == {2: 1}
    assert source.merge_ready() == 1
    moved = snapshot('src')
    assert 'source or previous draw changed' in ctl('init', 'moved', *spec, reject=True)
    assert b.get_run('moved') is None
    assert snapshot('src') == moved and snapshot('draw') == previous


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as d:
        tempfile.tempdir = d
        exercise(Path(d))
    print('PASS tail sample: mixed warm starts, reproducible draws to enumeration, unchanged source')
