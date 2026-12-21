"""Price the two-stage policy on common depth-2 assignments and sampled children."""
from collections import defaultdict
import math
from pathlib import Path
import sys
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rows
import shortlist

BUDGET = 42.63  # 5% of the 852.6 h estimate for the highest parent gap band
TWO_LINES = 32.29  # expected CPU h for 2 x 79 x 110 iterations


class Selection(NamedTuple):
    line: str
    hours: float
    steps: list


def select(groups, gap, first, limit):
    """Only inspect paid probes. A shared cell is free on its second line."""
    leader, best = next(iter(groups)), math.inf
    elapsed, paid, steps = 0., {}, []
    for line, keys in groups.items():
        before = len(paid)
        partial = math.exp(-best)
        # Known crossings first, then increasing lookahead bound (stable).
        for k in sorted(keys, key=lambda k: k not in paid):
            if k not in paid:
                lb, hours, _ = first[k]
                if elapsed + hours > limit:
                    steps.append((line, len(paid) - before, 'budget'))
                    return Selection(leader, limit, steps)
                elapsed += hours
                paid[k] = min(1., max(0., (rows.CUTOFF - lb) / gap))
            if math.isfinite(best):
                partial += shortlist.term(best, paid[k])
                if partial > 1 + 1e-12:
                    steps.append((line, len(paid) - before, 'rejected'))
                    break
        else:
            score = shortlist.score([paid[k] for k in keys])
            steps.append((line, len(paid) - before, f'L={score:.4f}'))
            if score < best - 1e-12:
                leader, best = line, score
    return Selection(leader, elapsed, steps)


def partition(parent, record, roots):
    """Same depth-2 key on a row and column means the very same observations."""
    groups = {line: [] for line in record['lines']}
    for k in roots:
        ancestor, cell = k.split(',')
        if ancestor != parent:
            continue
        i, j = map(int, cell.split(':'))
        for line in (f'r{i}', f'c{j}'):
            if line in groups:
                groups[line].append(k)

    def order(k):
        cell = k.split(',')[1]
        return record['cells'][cell]['qpb'], *map(int, cell.split(':'))

    for line, keys in groups.items():
        rows.check(len(keys) == 79, f'{parent} {line} needs 79 child records')
        keys.sort(key=order)
    return groups


def paired_se(a, b, roots, draws):
    """Shared children cancel. Remaining path samples are independent by design."""
    return rows.estimate(sorted(set(a) ^ set(b)), roots, draws, lambda node: node.hours)[1]


def report(plan, roots, draws, first):
    """Primary comparison charges the full replay cost, even with no switch."""
    rows.check(bool(plan) and roots.keys() == first.keys(), 'Expected a first solve at every depth-2 node')
    for key, (lb, h, it) in first.items():
        rows.check(math.isfinite(lb) and 0 <= h < math.inf and it > 0,
                   f'Invalid first solve at {key}')
        rows.check(len(draws.get(key, [])) == min(2, roots[key].kids), f'Incomplete draws at {key}')

    print('CPU h through depth 3. Primary = budgeted auto vs stock, positive delta costs more.')
    print('Replay charges extra QPB plus ordinary first solves, with no credit against search.')
    print('Probe log gives newly completed solves, score or early stop for each attempted line.')
    sums = defaultdict(list)
    baseline = 0.
    for parent, record in plan.items():
        groups = partition(parent, record, roots)
        stock = record['lines'][0]
        extra, gap = record['extra'], rows.CUTOFF - record['bound']
        rows.check(0 <= extra <= BUDGET - TWO_LINES and 0 < gap < math.inf, f'Invalid budget or gap at {parent}')
        # Choose before inspecting any depth-3 observation.
        auto = select(groups, gap, first, BUDGET - extra)
        full = select(groups, gap, first, math.inf)
        choices = {'auto': auto, 'uncapped': full, 'wide QPB': Selection(record['wide'], 0., [])}
        print(f'\n{parent}  stock {stock}, extra QPB {extra:.5f} h')
        print('line      d2 h   d3 made     d3 h     d3 SE    d2+d3 h')
        work = {}
        for line, keys in groups.items():
            d2 = sum(roots[k].hours for k in keys)
            kids = sum(roots[k].kids for k in keys)
            d3, se = rows.estimate(keys, roots, draws, lambda node: node.hours)
            work[line] = d2 + d3
            print(f'{line:5} {d2:8.2f} {kids:9} {d3:9.2f} {se:9.2f} {work[line]:10.2f}')
        baseline += work[stock]
        sums['best observed'].append(min(work.values()))
        for name, pick in choices.items():
            se = paired_se(groups[stock], groups[pick.line], roots, draws)
            overhead = extra + pick.hours
            net = work[pick.line] + overhead
            sums[name].append((pick.line != stock, work[pick.line], overhead, se))
            print(f'{name:9} {pick.line}  DNN probes {pick.hours:.2f} h  with selection {net:.2f} h  '
                  f'delta {net-work[stock]:+.2f} h  paired SE {se:.2f} h')
            if pick.steps:
                print('  ' + '  '.join(f'{line} {n} {state}' for line, n, state in pick.steps))

    rows.check(baseline > 0, 'Expected positive stock work')
    print(f'\nSum over {len(plan)} parents. Stock {baseline:.2f} CPU h.')
    print('policy    switches    search h    extra h      all h    delta h    delta %   paired SE h')
    for name in ('auto', 'uncapped', 'wide QPB'):
        switched, work, overhead, se = zip(*sums[name])
        net = sum(work) + sum(overhead)
        print(f'{name:9} {sum(switched):8} {sum(work):11.2f} {sum(overhead):10.2f} {net:10.2f} '
              f'{net-baseline:+10.2f} {net/baseline-1:+10.2%} {math.hypot(*se):13.2f}')
    print(f"Cheapest observed line per parent with free selection {sum(sums['best observed']):.2f} h "
          '(optimistic, selected on the evaluation draws).')
    print('SE covers depth-3 sampling only. No forecast below depth 3.')
