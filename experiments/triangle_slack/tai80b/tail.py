"""Estimate tai80b solver CPU to the leaves from the two linked surveys."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import variance
import subprocess
import sys

RUN = 'tai80b-hyper-tail'


def check(ok, why):
    if not ok:
        raise ValueError(why)


def expand(size, pairs):
    """Estimate a sibling total and its sampling variance (SRS without replacement).

    Each sampled child supplies its entire estimated subtree CPU and its
    own variance. The between-child variance already includes subsampling
    noise, so the second term gets N/n, not (N/n)^2.
    """
    n = len(pairs)
    check(0 < n <= size and (n >= 2 or n == size), 'Missing draw or no sibling variance estimate')
    y, v = zip(*pairs)
    between = size * (size - n) * variance(y) / n if n < size else 0.
    return size / n * sum(y), between + size / n * sum(v)


@dataclass(frozen=True)
class Node:
    depth: int
    cpu: float
    outcome: str
    line: str
    kids: int
    dnn: bool


def nodes(lines, order, cutoff, *, attained=None):
    data = {}
    for line in lines:
        f = line.split()
        check(len(f) == 12 and f[0] == 'node', 'Malformed node trace')
        depth, path, cpu = int(f[1]), f[2] if f[2] != '-' else '', float(f[11])
        fixes = [tuple(map(int, ij.split(':'))) for ij in path.split(',')] if path else []
        kids = int(f[10]) if f[7] == 'B' else 0
        check(path not in data and depth == len(fixes) and
              all(len(pair) == 2 and all(0 <= x < order for x in pair) for pair in fixes) and
              all(len(set(indices)) == depth for indices in zip(*fixes)) and
              f[7] in ('Q', 'P', 'D', 'C', 'B', 'E') and 0 <= kids <= order-depth and
              0 <= cpu < math.inf and 0 <= depth <= order and
              float(f[6]) in (cutoff, attained), f'Bad or duplicate node at {path}')
        data[path] = Node(depth, cpu/3600, f[7], f[9], kids, f[4] != '-')
    return data


def check_children(parent, row, paths):
    for path in paths:
        key, _, fix = path.rpartition(',')
        i, j = fix.split(':')
        check(key == parent and row.line in ('r'+i, 'c'+j), f'Wrong branch at {path}')


def load_export(folder, m, order, cutoff, *, attained=None):
    # The trace records the cutoff on exit. A measured node may itself
    # attain the published incumbent. It does not update other units.
    with gzip.open(folder/'nodes.txt.gz', 'rt') as stream:
        fresh = nodes(stream, order, cutoff, attained=attained)
    check(m['trace'] and len(fresh) == m['node_lines'] == m['units_merged'] and
          not m['units_without_nodes'] and not m['dnn_missing'], 'Incomplete trace export')
    expected = Counter(frozenset(k.split(',')) for k, r in fresh.items() if r.dnn)
    check(sum(expected.values()) == m['dnn_nodes'] == m['dnn_lines'], 'DNN record counts disagree')
    cold = 0
    with gzip.open(folder/'dnn.txt.gz', 'rt') as stream:
        for line in stream:
            head, first, *_ = line.split(' | ')
            key = frozenset(head.split()[5:])
            fields = first.split()
            warm = int(fields[fields.index('warm') + 1])
            check(expected[key] > 0 and warm in (0, 1), f'Unexpected DNN record at {head}')
            expected[key] -= 1
            cold += 1 - warm
    check(not any(expected.values()), 'DNN records missing')
    print(f"{m['dnn_lines']} DNN records, {cold} cold starts.")
    return fresh


def weights(items, expected):
    check(len(items) == len(expected) and {x['key'] for x in items} == expected.keys(),
          'Initial draw and observed keys disagree')
    for x in items:
        k = x['key']
        check(x['depth'] == len(k.split(',')) and math.isclose(x['w'], expected[k]) and
              math.isclose(x['pi'], 1/expected[k]), f'Wrong weight at {k}')


class Estimate:
    def __init__(self):
        self.hours, self.count, self.generated = Counter(), Counter(), Counter()
        self.seen, self.branched = Counter(), Counter()
        self.contributions = {}

    def record(self, row, weight):
        d = row.depth
        self.seen[d] += 1
        self.branched[d] += int(row.kids > 0)
        self.hours[d] += weight * row.cpu
        self.count[d] += weight
        self.generated[d] += weight * row.kids


def estimate(sample, frames, fresh, order, cutoff):
    """Known prefix plus a separate draw of the unfinished children of each depth-one node."""
    meta, previous = sample['meta'], sample['previous']
    caps = meta['tail']
    prefix = nodes(sample['prefix'], order, cutoff)
    prior = nodes(sample['draw_traces'], order, cutoff)
    check(all(r.depth <= 2 for r in prefix.values()) and all(r.depth == 2 for r in prior.values())
          and prefix.keys().isdisjoint(prior), 'Overlapping or invalid prefix')
    known, drawn = defaultdict(list), defaultdict(list)
    first = {k for k, r in prefix.items() if r.depth == 1}
    check(len(first) == prefix[''].kids, 'Depth-one frame incomplete')
    check_children('', prefix[''], first)
    for group, rows in [(known, prefix), (drawn, prior)]:
        for key, row in rows.items():
            if row.depth == 2:
                group[key.rpartition(',')[0]].append(key)
    check((known.keys() | drawn.keys()) <= first, 'Missing depth-one ancestor')
    direct = sample['direct_frames']
    replays = {k for k, r in prior.items() if r.kids}
    check(direct.keys() == {k for k, r in prefix.items() if r.depth == 2 and r.kids} and
          replays == {k for k, r in fresh.items() if r.depth == 2} and
          frames.keys() == {k for k, r in fresh.items() if r.kids}, 'Incomplete or extra sampling frames')
    for k in replays:
        check((prior[k].line, prior[k].kids) == (fresh[k].line, fresh[k].kids),
              f'Replay changed the branch at {k}')
    initial, old_weights, visited = {}, {}, set()
    result = Estimate()

    def rank(path):
        return sha256(f"{meta['seed']}:{path}".encode()).digest()

    def subtree(key, row, weight):
        result.record(row, weight)
        total, var = row.cpu, 0.
        if row.kids:
            depth = row.depth
            paths = direct[key] if key in direct else frames[key]
            check(row.kids == len(set(paths)) == len(paths), f'Incomplete child frame at {key}')
            check_children(key, row, paths)
            cap = caps[0] if key in direct else caps[min(depth-1, len(caps)-1)]
            draw = sorted(paths, key=rank)[:cap]
            factor = row.kids / len(draw)
            pairs = []
            for child in draw:
                check(child in fresh and child not in visited, f'Missing or repeated child {child}')
                visited.add(child)
                if key in direct:
                    initial[child] = factor
                pairs.append(subtree(child, fresh[child], weight * factor))
            below, var = expand(row.kids, pairs)
            total += below
        if row.depth == 3:
            result.contributions[key] = weight * total
        return total, var

    # Prefix CPU at depths 0-1 is known. At depth 2 a replay contributes
    # its original time once. Only its children come from the second survey.
    for k in [''] + sorted(first):
        result.record(prefix[k], 1.)
    total = result.hours[0] + result.hours[1]
    var = 0.
    for p in sorted(first):
        check_children(p, prefix[p], known[p] + drawn[p])
        size = prefix[p].kids - len(known[p])
        n = len(drawn[p])
        check(n == min(size, previous['meta']['per_parent']), f'Wrong prior sample size at {p}')
        for k in known[p]:
            y, v = subtree(k, prefix[k], 1.)
            total += y
            var += v
        if size:
            for k in drawn[p]:
                old_weights[k] = size/n
                if k in replays:
                    initial[k] = size/n
            y, v = expand(size, [subtree(k, prior[k], size/n) for k in drawn[p]])
            total += y
            var += v

    weights(previous['nodes'], old_weights)
    weights(sample['nodes'], initial)
    check(visited | replays == fresh.keys(), 'Unselected nodes in export')
    check(math.isclose(total, sum(result.hours.values())) and
          all(math.isclose(result.generated[d], result.count[d+1]) for d in result.seen),
          'Inconsistent weighted totals')
    result.total, result.se = total, math.sqrt(var)
    result.done = sum(r.cpu for r in prefix.values())
    result.replay = sum(fresh[k].cpu for k in replays)
    result.survey = sum(r.cpu for r in fresh.values())
    return result


def show(r):
    print(f'Survey only {r.survey:,.2f} node CPU h including {r.replay:,.2f} to replay depth 2.')
    print('Depth    measured    with kids     est nodes     est CPU h')
    for d in sorted(r.seen):
        print(f'{d:5} {r.seen[d]:11,} {r.branched[d]:12,} {r.count[d]:13,.0f} {r.hours[d]:13,.1f}')
    left = r.total - r.done
    print(f'Whole tree {sum(r.count.values()):,.0f} nodes, {r.total:,.1f} CPU h. '
          f'Source completed {r.done:,.1f} CPU h.')
    print(f'Remaining {left:,.1f} CPU h, sampling SE {r.se:,.1f} h. '
          f'Point estimate plus two SE {left + 2*r.se:,.1f} h.')
    tail = sum(r.contributions.values())
    if tail:
        top = sorted(r.contributions, key=r.contributions.get, reverse=True)
        share = sum(r.contributions[k] for k in top[:10]) / tail
        print(f'Depth 3 onward {tail:,.1f} CPU h, mean {60*tail/r.count[3]:.1f} CPU min '
              f'per depth-3 subtree. Top ten draws carry {share:.1%} of this estimate.')
        for key in top[:3]:
            print(f'  {key}   {r.contributions[key]:,.1f} weighted CPU h ({r.contributions[key]/tail:.1%})')
    print('One week from the original frontier. Hours are useful solver CPU.')
    print('slots   delivered   capacity h   days at point   days at +2 SE   min/subtree available')
    for slots, delivered in [(242, .75), (242, .90), (242, 1.), (500, 1.)]:
        per_day = 24 * slots * delivered
        allowance = 60 * (7*per_day - (left-tail)) / r.count[3] if r.count[3] else 0.
        print(f'{slots:5} {delivered:11.0%} {7*per_day:12,.0f} {left/per_day:15,.1f} '
              f'{(left + 2*r.se)/per_day:15,.1f} {allowance:23,.1f}')
    print(f'Break-even {left/168:,.1f} continuously productive slots, '
          f'{(left + 2*r.se)/168:,.1f} at +2 SE.')
    print('The +2 SE column is a stress test. Unseen large subtrees can defeat both numbers.')
    print('Slots are solver processes. Current 480 Spot vCPUs supply 240 slots plus 2 on demand.')
    print('The forecast assumes the same recipe and warm starts. The survey proves no optimum.')


def report(folder, draw=None):
    m = json.loads((folder/'manifest.json').read_text())
    check(m['run'] == RUN and m['instance'] == 'tai80b.dat' and not m['flags'], 'Wrong run or instance')
    print(f"{RUN}   {m['generated_at']}   ledger {m['status']}   {m['units_merged']} units merged")
    if m['status'] != 'finished' or m['units_not_merged']:
        print('The draw is still growing or incomplete. No forecast until every unit merges.')
        return False
    s = json.loads((draw or folder/'sample.json').read_text())
    check(s['meta'] == dict(src='tai80b-hyper-frontier', level=2, survey='tai80b-hyper-depth2',
                            by='tail', seed=20261224, tail=[2, 12, 8, 6, 4, 2], count=335) and
          s['previous']['meta'] == dict(src=s['meta']['src'], level=2, per_parent=4, seed=20261220,
                                         by='parent', count=220), 'Unexpected survey design')
    fresh = load_export(folder, m, 80, 818415043.05, attained=818415042.05)
    r = estimate(s, m['survey_frames'], fresh, 80, 818415043.05)
    check((r.seen[2], r.seen[3], r.count[2]) == (920, 822, 4299) and
          math.isclose(r.count[3], 60397) and abs(r.hours[2] - 3872.74) < .01,
          'The estimate does not reproduce the archived depth-two results')
    show(r)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--collect', action='store_true', help='fetch the AWS traces before reporting')
    group.add_argument('--collected', action='store_true', help='use the existing local collect')
    parser.add_argument('--push', action='store_true', help='publish only a complete, checked sample')
    parser.add_argument('folder', nargs='?', type=Path, help='offline copy containing all four input files')
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from survey import collect_report
    collect_report(parser, parser.parse_args(), RUN, report, 'tail.txt')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError, subprocess.CalledProcessError) as e:
        sys.exit(f'Cannot report {RUN} ({e})')
