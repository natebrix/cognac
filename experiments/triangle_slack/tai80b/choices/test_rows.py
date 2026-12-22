"""Offline coverage, accounting and corruption checks for rows.py."""
from contextlib import redirect_stdout
import gzip
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rows


class TestRows(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        meta = dict(src='tai80b-frontier', level=2, follow=2, seed=20261220,
                    parents=['6:20', '6:36'], rows=[11, 75], count=316)
        parents = [dict(key=k, warm=f'{i:016x}.dnn', uid=f'u{i}', line='r75',
                        state_sha256=f'{i:064x}', bound=800000000) for i, k in enumerate(meta['parents'])]
        nodes = [dict(key=f'{p},{i}:{j}', depth=2, pi=1, w=1)
                 for p in meta['parents'] for i in meta['rows'] for j in range(80) if f'6:{j}' != p]
        self.sample = dict(meta=meta, parents=parents, nodes=nodes)
        self.nodes, self.dnn = [], []
        branches = {'6:36,11:0': 'B 3 r75 4', '6:36,75:1': 'B 3 r11 1', '6:20,11:1': 'B 3 c0 0'}
        for x in nodes:
            self.add(x['key'], branches.get(x['key'], 'D - - -'))
        # The first and last of these have identical sorted fixes, in different arms.
        self.add('6:36,11:0,75:1', 'D - - -', 1)
        self.add('6:36,11:0,75:2', 'B 4 c3 77', 3)
        self.add('6:36,75:1,11:0', 'D - - -', 2)
        self.meta = dict(run=rows.RUN, generated_at='fixture', instance='tai80b.dat', trace=True,
                         units_without_nodes=0, units_missing_nodes=[], dnn_missing=0, flags=[],
                         status='finished', units_not_merged=0, survey_frames={
                             '6:36,11:0': [f'6:36,11:0,75:{j}' for j in (1, 2, 8, 24)],
                             '6:36,75:1': ['6:36,75:1,11:0']})

    def add(self, key, decision, hours=1):
        d, lb = key.count(',') + 1, len(self.nodes) + 1
        self.nodes.append(f'node {d} {key} 1 {lb} - {rows.CUTOFF} {decision} {3600*hours}\n')
        fixes = ' '.join(sorted(key.split(','), key=lambda k: int(k.split(':')[0])))
        self.dnn.append(f'pid 1 depth {d} fixes {fixes} | first lb {lb} warm 1 | cut 0 | cutoff {rows.CUTOFF}\n')

    def report(self):
        meta = dict(self.meta, node_lines=len(self.nodes), units_merged=len(self.nodes),
                    dnn_nodes=len(self.dnn), dnn_lines=len(self.dnn))
        (self.folder/'manifest.json').write_text(json.dumps(meta))
        (self.folder/'sample.json').write_text(json.dumps(self.sample))
        for name, data in [('nodes', self.nodes), ('dnn', self.dnn)]:
            with gzip.open(self.folder/(name+'.txt.gz'), 'wt') as stream:
                stream.writelines(data)
        with redirect_stdout(StringIO()) as result:
            complete = rows.report(self.folder)
        return complete, result.getvalue()

    def test_coverage_and_variance(self):
        self.dnn[0] = self.dnn[0].replace('warm 1', 'warm 1 retry 3 rlb -inf')
        ok, text = self.report()
        self.assertTrue(ok)
        self.assertIn('cold retries 1', text)
        self.assertIn('through depth 3 +6.00 CPU h (+7.4%), SE 2.83 h', text)
        self.assertIn('repeated 8/8', text)

    def test_predictions(self):
        for node in self.sample['nodes']:
            node.update(mass=float(node['key'] == '6:36,11:0'), xbar=0.5)
        ok, text = self.report()
        self.assertTrue(ok)
        self.assertIn('6:36 r11 78/78 39/78 68/78', ' '.join(text.split()))
        self.assertIn('6:20 r11 n/a n/a n/a', ' '.join(text.split()))
        self.sample['nodes'][0].pop('mass')
        self.assertNotIn('higher mass', self.report()[1])

    def test_incomplete(self):
        self.nodes.pop()
        self.dnn.pop()
        ok, text = self.report()
        self.assertFalse(ok)
        self.assertIn('Estimates withheld', text)
        self.assertNotIn('minus r75', text)

    def test_corrupt(self):
        for data, before, after in [(self.nodes, '11:0,75:2', '11:0,75:1'),
                                    (self.nodes, '11:0,75:2', '11:0,76:2'),
                                    (self.nodes, 'node 3', 'node 4'),
                                    (self.dnn, 'warm 1', 'warm 0'),
                                    (self.nodes, str(rows.CUTOFF), '1')]:
            old = data[-2]
            data[-2] = old.replace(before, after)
            with self.assertRaises(ValueError):
                self.report()
            data[-2] = old
        self.add('6:36,11:0,75:3', 'D - - -')
        with self.assertRaisesRegex(ValueError, 'impossible seeded draw'):
            self.report()

    def test_follow_frame(self):
        self.meta['survey_frames']['6:36,11:0'][3] = '6:36,11:0,75:10'
        with self.assertRaisesRegex(ValueError, 'impossible seeded draw'):
            self.report()

    def test_full_partition(self):
        self.sample['nodes'][0] = self.sample['nodes'][1]
        with self.assertRaisesRegex(ValueError, '316 distinct'):
            self.report()

    def test_seeded_followups(self):
        key = '6:20,11:1'
        index = next(i for i, node in enumerate(self.nodes) if key in node and ' c0 ' in node)
        self.nodes[index] = self.nodes[index].replace(' c0 0 ', ' c0 78 ')
        self.meta['survey_frames'][key] = [f'{key},{j}:0' for j in range(80) if j not in (6, 11)]
        self.add(key + ',41:0', 'D - - -')
        self.add(key + ',30:0', 'D - - -')
        self.assertTrue(self.report()[0])
        self.nodes[-1] = self.nodes[-1].replace('30:0', '53:0')
        self.dnn[-1] = self.dnn[-1].replace('30:0', '53:0')
        with self.assertRaisesRegex(ValueError, 'impossible seeded draw'):
            self.report()


if __name__ == '__main__':
    unittest.main()
