"""Offline checks for depth2.py. Run directly, without AWS or a solver."""
from contextlib import redirect_stdout
import gzip
from io import StringIO
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from depth2 import estimate, report


class Depth2Test(unittest.TestCase):
    def test_expansion(self):
        # Old census, two of four remaining, then a second parent surveyed in full.
        panel = [dict(left=4, known=[1], seen=[1, 0]), dict(left=1, known=[0], seen=[1]),
                 dict(left=0, known=[1], seen=[])]
        self.assertEqual(estimate(panel, int), (5., math.sqrt(2.)))

    def test_export(self):
        sample = dict(meta=dict(src='tai80b-frontier', level=2, per_parent=4, seed=20261220),
                      nodes=[], parents=[])
        for i in range(70):
            key = f'6:{i}'
            size = 78 - (i < 3)
            sample['parents'].append(dict(key=key, line='r9', gap=i*200000, generated=size, known=[]))
            for j in range(4):
                sample['nodes'].append(dict(key=f'{key},9:{(i+j+1)%80}', depth=2, pi=4/size, w=size/4))
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            for n in (279, 280):
                m = dict(run='tai80b-depth2', instance='tai80b.dat', trace=True, node_lines=n, generated_at='test',
                         dnn_nodes=n, dnn_lines=n, dnn_missing=0, units_without_nodes=0,
                         units_not_merged=280-n, status='running' if n < 280 else 'finished')
                (d/'manifest.json').write_text(json.dumps(m))
                (d/'sample.json').write_text(json.dumps(sample))
                with gzip.open(d/'nodes.txt.gz', 'wt') as nf, gzip.open(d/'dnn.txt.gz', 'wt') as df:
                    for x in sample['nodes'][:n]:
                        print('node 2', x['key'], '1 2 3 4 B 1 r11 7 10.0', file=nf)
                        fixes = x['key'].replace(',', ' ')
                        print('pid 5 depth 2 fixes', fixes, '| first warm 1 | geo cell removed 3 cpu 1 ids 4 5 6', file=df)
                with redirect_stdout(StringIO()) as out:
                    report(d)
                self.assertEqual('Depth 2 estimates' in out.getvalue(), n == 280)
                self.assertIn(f'cell hits {n}', out.getvalue())
            sample['nodes'][0]['w'] = 1.
            (d/'sample.json').write_text(json.dumps(sample))
            with self.assertRaisesRegex(ValueError, 'weight'):
                report(d)


if __name__ == '__main__':
    unittest.main()
