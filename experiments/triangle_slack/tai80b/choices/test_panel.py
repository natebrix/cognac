"""Offline test of the laptop draw, launch arguments and publication checks."""
from base64 import b64encode
from contextlib import redirect_stdout
import gzip
from io import StringIO
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel
from panel import panel_warm as warm, rows
from coord.row_sample import design as decode


def source(tmp):
    """Three pending units. Sparse files hold only the warm slices read in preflight."""
    backend = warm.LocalBackend(str(tmp/'ledger'))
    src = warm.SOURCE
    backend.put_run(src, dict(status='running', config=dict(trace=True), solver=dict(ub=warm.UB),
                              incumbent=dict(obj=warm.UB)))
    for name, path in [('params.par', warm.PHASE/'recipes/tai80b_frontier.par'),
                       ('instance.dat', warm.ROOT/'qaplib/tai80b.dat')]:
        backend.put_bytes(warm.run_key(src, name), path.read_bytes())
    old = json.loads((warm.PHASE/'runs/tai80b-depth2/sample.json').read_text())
    for p in panel.parents():
        col = int(p['key'][2:])
        ref = next(x for x in old['nodes'] if x['key'].split(',')[0] == p['key'])
        uid, name = ref['uid'], f'{col:016x}.dnn'
        key = warm.unit_key(src, uid, 'in.state')
        backend.put_unit(src, dict(uid=uid, status='queued', warm=[name], in_key=key))
        perm = ['-1'] * 80
        perm[6] = str(col)
        start = f"79 {' '.join(perm)} 0 - @warm/{name}"
        i, j = ref['key'].split(',')[1].split(':')
        perm[int(i)] = j
        node = ' '.join(['node', '2', str(rows.CUTOFF-p['gap']), '1', '2', *perm, '6', i, *(['-1']*78), '0'])
        state = ['QAP 10', 'n 80 levels 81 strategies 5', f'inc {warm.UB} 0', 'root 0',
                 'totals 0 0 0 0', 'time 0 0', 'warm_starts 1', 'warm '+start, 'nodes 1', node, 'end', '']
        backend.put_bytes(key, '\n'.join(state).encode())
        dest = Path(backend._path(warm.warm_key(src, name)))
        dest.parent.mkdir(exist_ok=True)
        n = 79**2 + 1
        size = 2*n*(n+1)
        header = b'dnn32:79:1.5:1:'
        with dest.open('wb') as f:
            f.write(header)
            f.seek(len(header)+4*(size//3))
            f.write(b64encode(bytes(size%3+4) + struct.pack('<f', .125) * (n-1)))
            f.seek(len(header)+4*((2*size+2)//3))
            f.write(b'\n')
    return backend


class TestPanel(unittest.TestCase):
    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)/panel.RUN
            backend = source(Path(tmp))
            with (patch.object(panel, 'FOLDER', run), patch.object(warm, 'open_backend', return_value=backend),
                  patch.object(panel.subprocess, 'check_output', return_value='123456789012'),
                  patch.object(panel.subprocess, 'run') as call, redirect_stdout(StringIO())):
                panel.launch(True)
                self.assertFalse(run.exists())
                panel.launch(False)
            arg = call.call_args.kwargs['env']['QAP_NBEST_SAMPLE']
            meta = decode(arg, warm.SOURCE, panel.SEED)
            saved = json.loads((run/'panel.json').read_text())
            self.assertEqual(saved['sample'], arg)
            self.assertNotIn('123456789012', (run/'panel.json').read_text())
            plan = panel.design(saved['records'])
            frame = sorted(panel.frame_for(plan))
            sample = dict(meta=dict(meta, count=len(frame), by='rows'),
                          parents=list(saved['records'].values()),
                          nodes=[dict(key=k, depth=2, w=1, pi=1, xbar=.125) for k in frame])
            (run/'sample.json').write_text(json.dumps(sample))
            manifest = dict(run=panel.RUN, instance='tai80b.dat', trace=True, flags=[], status='finished',
                            units_without_nodes=0, dnn_missing=0, units_missing_nodes=0, units_not_merged=0,
                            survey_frames={}, node_lines=len(frame), units_merged=len(frame),
                            dnn_nodes=len(frame), dnn_lines=len(frame))
            (run/'manifest.json').write_text(json.dumps(manifest))
            with gzip.open(run/'nodes.txt.gz','wt') as nf, gzip.open(run/'dnn.txt.gz','wt') as df:
                for k in frame:
                    print('node 2', k, '1 818415050 -', rows.CUTOFF, 'D - - - 120', file=nf)
                    print('pid 1 depth 2 fixes', k.replace(',', ' '),
                          '| first lb 818415050 iters 20 cpu 110 warm 1 | cut 0 | cutoff', rows.CUTOFF, file=df)
            with redirect_stdout(StringIO()) as output:
                self.assertTrue(panel.report(run, run))
            self.assertIn('Sum over 3 parents', output.getvalue())
            manifest.update(status='running')
            (run/'manifest.json').write_text(json.dumps(manifest))
            with redirect_stdout(StringIO()):
                self.assertFalse(panel.report(run, run))
            sample['nodes'][0]['xbar'] = .2
            with self.assertRaisesRegex(ValueError, 'marginals disagree'):
                panel.verify(saved, sample)
            sample['nodes'].pop()
            with self.assertRaisesRegex(ValueError, 'depth-two assignments'):
                panel.verify(saved, sample)
            saved['sample'] = 'rows:6:20:11,75:2'
            with self.assertRaisesRegex(ValueError, 'preflight decision'):
                panel.verify(saved, sample)


if __name__ == '__main__':
    unittest.main()
