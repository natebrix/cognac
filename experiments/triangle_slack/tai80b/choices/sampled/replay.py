"""Compare branching at the same parents using stored warm traces and full child subtrees."""
from collections import Counter
from random import Random
from statistics import mean
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qpb import EXP, HERE, studies
sys.path.insert(0, str(EXP / 'line_signals'))
import signals
import warm

TRIALS = 2048


def sample(m, mode, rng):
    """Pairs of rank and expansion weight, hardest first."""
    if mode == 'all':
        return [(i, 1) for i in range(m)]
    if mode == 'uniform':
        return [(i, m/6) for i in rng.sample(range(m), 6)]
    cuts = [2 + i*(m-2)//4 for i in range(5)]
    return [(0, 1), (1, 1)] + [(rng.randrange(a, b), b-a) for a, b in zip(cuts, cuts[1:])]


def replay(tag, rec, order, cap):
    sig = signals.parse_dump(EXP / 'line_signals/dumps' / (tag + '.err'))
    assert sig['inc'] == rec['ub'] and rec['complete']
    cutoff = sig['inc'] - sig['delta']
    lines = rec['lines']
    la = signals.line_signals(sig)
    names = sorted(lines, key=lambda k: -la[k]['la'])
    # Only shortlist with parent-side information. Retain all eight to assess rank quality.
    assert len(names) == 8 and rec['rule9'] in names
    m = sig['m']
    keys = [order[tag, k][1] for k in names]
    truth = [sum(x['truth']['cpu'] for x in lines[k]['children'].values()) for k in names]
    records = {}
    for k, cells in zip(names, keys):
        children = lines[k]['children']
        assert len(cells) == len(children) == m and set(cells) == children.keys()
        for c, r in children.items():
            assert c not in records or records[c][0] == r['score']['lb']
            records.setdefault(c, (r['score']['lb'], r['score']['cpu']))
    if cap:
        tr = warm.parse(EXP / 'line_signals/dumps' / ('warm_' + tag + '.out'))
        assert tr.keys() == records.keys()
        records = {k: warm.at_cap(t, cap) for k, t in tr.items()}
    assert all(lb > 0 and cpu >= 0 for lb, cpu in records.values())
    short = {k: max(cutoff - lb, 0.) for k, (lb, cpu) in records.items()}
    print(f"\n{tag} {'warm'+str(cap) if cap else 'cold'}   Rule 9 {rec['rule9']} "
          f"{truth[names.index(rec['rule9'])]:.1f}   QPB top three " +
          ' '.join(f'{k} {v:.1f}' for k, v in zip(names[:3], truth)))
    rows = {}
    for width in (1, 2, 3, None):
        candidates = names if width is None else [
            k for side in ('row', 'col')
            for k in [name for name, _ in rec['ranking'] if name.startswith(side)][:width]]
        assert set(candidates) <= set(names)
        a = min(candidates, key=names.index)
        b = min(candidates, key=lambda k: (order[tag, k][0], names.index(k)))
        if width == 1:
            assert a == rec['rule9']
        ca, cb = truth[names.index(a)], truth[names.index(b)]
        rows[f'R9-{len(candidates)}'], rows[f'R11-{len(candidates)}'] = (ca, 0.), (cb, 0.)
        print(f'{len(candidates)} candidates, Rule 9 {a} {ca:.1f}, Rule 11 L=32 {b} {cb:.1f}')
    print('method    rho8  pick1% pick2% pick3%  child_s  probe_s  sum_s')
    print(f'QPB     {signals.spearman(list(range(8)), truth):6.2f}  100.0    0.0    0.0 {truth[0]:8.1f}      0.0 {truth[0]:6.1f}')
    # A sensitivity check preserves both sides: the two best lines and the best
    # one of the opposite orientation. All six archived top threes are columns.
    assert all(k.startswith('col') for k in names[:3])
    mixed = [0, 1, next(i for i, k in enumerate(names) if k.startswith('row'))]
    for mode in ('uniform', 'strata', 'paired', 'all'):
        chosen, cost, corr, alt = Counter(), [], [], []
        for seed in range(1 if mode == 'all' else TRIALS):
            rng = Random(f'{tag}:{seed}')
            common = sample(m, mode, rng) if mode == 'paired' else None
            scores, used, other = [], set(), set()
            for idx, cells in enumerate(keys):
                pick = common or sample(m, mode, rng)
                scores.append(sum(weight*short[cells[j]] for j, weight in pick))
                if idx < 3:
                    used.update(cells[j] for j, _ in pick)
                if idx in mixed:
                    other.update(cells[j] for j, _ in pick)
            chosen[min(range(3), key=scores.__getitem__)] += 1
            cost.append(sum(records[c][1] for c in sorted(used)))
            corr.append(signals.spearman(scores, truth) if max(scores) != min(scores) else 0.)
            alt.append((truth[min(mixed, key=scores.__getitem__)], sum(records[c][1] for c in sorted(other))))
        n = len(cost)
        child = sum(truth[k]*v for k, v in chosen.items())/n
        rows[mode] = (child, mean(cost))
        if mode == 'paired':
            rows['mixed'] = tuple(map(mean, zip(*alt)))
        print(f'{mode:7} {mean(corr):6.2f} ' + ' '.join(f'{100*chosen[i]/n:6.1f}' for i in range(3)) +
              f' {child:8.1f} {mean(cost):8.1f} {child+mean(cost):6.1f}')
    rows['oracle3'] = min(truth[:3]), 0.
    print(f"mixed finalist {names[mixed[2]]}, child {rows['mixed'][0]:.1f}, probe {rows['mixed'][1]:.1f}")
    return rows


def main():
    order = {(tag, line): (float(score), cells) for tag, line, score, *cells in
             map(str.split, (HERE/'order.txt').read_text().splitlines())}
    for problem, cap in [('tho30', 30), ('tho30', 50), ('tho40', 0)]:
        group = [replay(tag, rec, order, cap) for tag, rec in studies() if tag.startswith(problem)]
        assert len(group) == 3
        print(f"\n{problem} {'warm'+str(cap) if cap else 'cold'} across three parents, CPU seconds")
        print('method    child_s  probe_s    sum_s')
        for method in group[0]:
            c, p = map(sum, zip(*(g[method] for g in group)))
            print(f'{method:8} {c:8.1f} {p:8.1f} {c+p:8.1f}')


if __name__ == '__main__':
    main()
