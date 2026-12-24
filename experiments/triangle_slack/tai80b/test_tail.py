"""Offline checks of the multistage CPU forecast. No AWS access."""
from contextlib import redirect_stdout
from io import StringIO
from itertools import combinations, product
import json
from pathlib import Path
from statistics import mean, pvariance
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tail import RUN, estimate, expand, nodes, report


class TailTest(unittest.TestCase):
    def test_variance(self):
        # Exhaust all possible outcomes of a two-stage sample. The second
        # stage has a different variance for each first-stage choice.
        groups = [(1, 2, 7), (3, 7, 11), (0, 0, 0), (0, 1, 20)]
        def draws(group):
            return [expand(3, [(x, 0) for x in pair]) for pair in combinations(group, 2)]
        estimates = [expand(4, pairs) for a, b in combinations(groups, 2)
                     for pairs in product(draws(a), draws(b))]
        totals, variances = zip(*estimates)
        self.assertAlmostEqual(mean(totals), sum(map(sum, groups)))
        self.assertAlmostEqual(mean(variances), pvariance(totals))
        self.assertEqual(expand(1, [(2, 3)]), (2, 3))
        with self.assertRaises(ValueError):
            expand(2, [(2, 3)])

    def setUp(self):
        # One known depth-two decision, two more drawn from four. One
        # replay costs 100 hours. Its original measurement cost one hour.
        self.a, self.b, self.c = a, b, c = ['0:0,1:' + j for j in '123']
        def branch(d, path, line, k, h=1):
            return f'node {d} {path} - - - 12 B 0 {line} {k} {3600*h}'
        def leaf(d, path):
            return f'node {d} {path} - - - 12 E - - - 3600'
        def item(k, w):
            return dict(key=k, depth=k.count(',')+1, w=w, pi=1/w)
        self.sample = dict(
            meta=dict(seed=7, tail=[2, 2, 2]),
            previous=dict(meta=dict(per_parent=2), nodes=[item(b, 2), item(c, 2)]),
            prefix=[branch(0, '-', 'r0', 1), branch(1, '0:0', 'r1', 5), branch(2, a, 'r2', 1)],
            draw_traces=[branch(2, b, 'c4', 3), leaf(2, c)],
            direct_frames={a: [a+',2:3']}, nodes=[item(a+',2:3', 1), item(b, 2)])
        self.frames = {b: [b+f',{i}:4' for i in (2, 3, 4)]}
        from hashlib import sha256
        draw = sorted(self.frames[b], key=lambda path: sha256(f'7:{path}'.encode()).digest())[:2]
        self.fresh = nodes([branch(2, b, 'c4', 3, 100), leaf(3, a+',2:3'),
                            *[leaf(3, k) for k in draw]], 7, 12)

    def forecast(self):
        return estimate(self.sample, self.frames, self.fresh, 7, 12)

    def test_accounting(self):
        r = self.forecast()
        self.assertEqual(r.count, {0: 1, 1: 1, 2: 5, 3: 7})
        self.assertEqual((r.total, r.done, r.survey, r.replay), (14, 3, 103, 100))
        self.assertAlmostEqual(r.se**2, 18)
        self.assertEqual(sum(r.contributions.values()), 7)

    def test_missing_child(self):
        self.fresh.pop(self.a+',2:3')
        with self.assertRaisesRegex(ValueError, 'Missing or repeated'):
            self.forecast()

    def test_replay_changed(self):
        self.sample['draw_traces'][0] = self.sample['draw_traces'][0].replace('c4', 'c5')
        with self.assertRaisesRegex(ValueError, 'Replay changed'):
            self.forecast()

    def test_weight_changed(self):
        self.sample['nodes'][1]['w'] = 1
        with self.assertRaisesRegex(ValueError, 'weight'):
            self.forecast()

    def test_incomplete(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as text:
            folder = Path(tmp)
            (folder/'manifest.json').write_text(json.dumps(dict(run=RUN, instance='tai80b.dat',
                flags=[], generated_at='today', status='running', units_merged=4)))
            self.assertFalse(report(folder))
            self.assertIn('No forecast', text.getvalue())


if __name__ == '__main__':
    unittest.main()
