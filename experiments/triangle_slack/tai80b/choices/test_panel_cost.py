"""Offline checks of shortlist replay, shared paths, stopping and costs."""
from contextlib import redirect_stdout
from io import StringIO
import math
from pathlib import Path
from random import Random
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_cost import paired_se, report, select
import rows
import shortlist


def probe(u, hours=1.):
    return rows.CUTOFF - 100 * u, hours, 110


class TestPanelCost(unittest.TestCase):
    def test_rejection_ignores_unvisited_children(self):
        # The first challenger child alone loses against an entirely closed line.
        groups = {'r1': ['a', 'b'], 'r2': ['c', 'missing']}
        result = select(groups, 100., dict(a=probe(0), b=probe(0), c=probe(1)), 4.)
        self.assertEqual((result.line, result.hours), ('r1', 3.))
        self.assertEqual(result.steps[-1], ('r2', 1, 'rejected'))

    def test_budget_and_crossings(self):
        groups = {'r1': ['a', 'b'], 'c3': ['c', 'b'], 'r4': ['d', 'c']}
        first = dict(a=probe(1.), b=probe(.5), c=probe(0.), d=probe(0.))
        # The crossing b is paid once. A partial r4 cannot win, even with a very good start.
        result = select(groups, 100., first, 3.5)
        self.assertEqual((result.line, result.hours), ('c3', 3.5))
        self.assertEqual(result.steps[-1], ('r4', 0, 'budget'))
        self.assertEqual(select(groups, 100., first, 4.)[:2], ('r4', 4.))
        self.assertEqual(select(groups, 100., first, 1.5)[:2], ('r1', 1.5))

    def test_early_matches_full(self):
        rng = Random(20261221)
        groups = {'r1': ['a', 'b', 'c'], 'c2': ['d', 'b', 'e'], 'r3': ['d', 'f', 'g']}
        for _ in range(250):
            u = {k: rng.choice([0., 1., rng.random()]) for k in 'abcdefg'}
            scores = {line: shortlist.score([u[k] for k in keys]) for line, keys in groups.items()}
            pick = select(groups, 100., {k: probe(v) for k, v in u.items()}, math.inf)
            self.assertAlmostEqual(scores[pick.line], min(scores.values()))

    def test_paired_error(self):
        def node(hours):
            return rows.Node('B', 'r2', 4, hours)
        roots = {k: node(1) for k in 'abc'}
        draws = {'a': [node(1), node(3)], 'b': [node(1), node(101)], 'c': [node(2), node(6)]}
        self.assertAlmostEqual(paired_se('ab', 'bc', roots, draws), math.sqrt(8 + 32))
        self.assertEqual(paired_se('ab', 'ab', roots, draws), 0.)

    def test_report(self):
        cells = {f'{i}:{j}': {'qpb': i+j} for i in range(80) if i != 6
                 for j in range(1, 80) if i in (3, 5) or j == 4}
        plan = {'6:0': dict(lines=['r3', 'c4', 'r5'], wide='c4', bound=rows.CUTOFF-100,
                            extra=.25, cells=cells)}
        roots = {'6:0,' + k: rows.Node('D', '-', 0, 1.) for k in cells}
        first = {k: probe(0., .1) for k in roots}
        # 237 cells minus two shared intersections. All scores tie so stock stays.
        with redirect_stdout(StringIO()) as text:
            report(plan, roots, {}, first)
        lines = [' '.join(line.split()) for line in text.getvalue().splitlines()]
        self.assertIn('auto 0 79.00 23.75 102.75 +23.75 +30.06% 0.00', lines)
        self.assertIn('wide QPB 1 79.00 0.25 79.25 +0.25 +0.32% 0.00', lines)
        first.pop(next(iter(first)))
        with self.assertRaisesRegex(ValueError, 'first solve'):
            report(plan, roots, {}, first)


if __name__ == '__main__':
    unittest.main()
