"""Offline diagnostics for the published tai80b NBEST panel. Keep both warm histories."""
from collections import defaultdict
from contextlib import redirect_stdout
import gzip
from hashlib import sha256
from io import StringIO
import json
from math import hypot
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import panel
import panel_cost as cost
import rows


def nodes(folder):
    with gzip.open(folder/'nodes.txt.gz', 'rt') as f:
        return {v[2]: v for v in map(str.split, f)}


def reverse(path):
    parent, first, second = path.split(',')
    return f'{parent},{second},{first}'


def main():
    folder = panel.FOLDER
    with redirect_stdout(StringIO()) as report:
        complete = panel.report(folder, folder)
    rows.check(complete and report.getvalue() == (folder/'nbest.txt').read_text(),
               'Published comparison did not reproduce')
    plan = panel.design(json.loads((folder/'panel.json').read_text())['records'])
    manifest = json.loads((folder/'manifest.json').read_text())
    first = {}
    roots, samples, _ = rows.traces(folder, manifest, panel.frame_for(plan), run=panel.RUN,
                                    seed=panel.SEED, first_solves=first)
    records = nodes(folder)
    prior = nodes(folder.parent/'tai80b-depth2')
    repeats = prior.keys() & roots.keys()
    rows.check(len(repeats) == 12 and all(prior[k][:-1] == records[k][:-1] for k in repeats),
               'Expected twelve identical controls apart from CPU')
    print('12/12 repeated nodes match apart from CPU.')
    draws = defaultdict(list)
    for path in records.keys() - roots.keys():
        draws[path.rsplit(',', 1)[0]].append(path)
    for paths in draws.values():
        paths.sort(key=lambda x: sha256(f'{panel.SEED}:{x}'.encode()).digest())

    def hours(path):
        return float(records[path][-1]) / 3600

    frames = manifest['survey_frames']
    results = defaultdict(list)
    selected_h = rival_h = 0.
    for parent, info in plan.items():
        groups = cost.partition(parent, info, roots)
        base, wide = info['lines'][0], info['wide']
        auto = cost.select(groups, rows.CUTOFF - info['bound'], first, cost.BUDGET - info['extra'])
        print(f'\n{parent}  stock {base}  wide {wide}  auto {auto.line}')
        totals = {}
        for line, keys in groups.items():
            d2 = sum(roots[k].hours for k in keys)
            totals[line] = [d2 + sum(roots[k].kids * hours(draws[k][i]) for k in keys if roots[k].kids)
                            for i in (0, -1)]
        for label, a, b, extra in [('auto-stock', auto.line, base, auto.hours + info['extra']),
                                    ('wide-stock', wide, base, info['extra']),
                                    ('auto-wide', auto.line, wide, auto.hours)]:
            delta = [x - y + extra for x, y in zip(totals[a], totals[b])]
            se = cost.paired_se(groups[a], groups[b], roots, samples)
            results[label].append((*delta, se))

        # This draw has three distinct rows per parent and no shared probe cells.
        rows.check(all(line.startswith('r') for line in groups), 'Expected three rows')
        # Probes are paid in ascending QPB order. A truncated solve does not count.
        paid = {k for line, n, _ in auto.steps for k in groups[line][:n]}
        hits = {k for k in paid if first[k][0] >= rows.CUTOFF and roots[k].fate == 'D'}
        keys = groups[auto.line]
        direct = sum(roots[k].hours for k in keys if k in hits)

        def covered(path):
            return reverse(path).rsplit(',', 1)[0] in hits

        avoided = sum(covered(x) for k in keys for x in frames.get(k, []))
        credit, se = rows.estimate(keys, roots, draws, lambda x: hours(x) if covered(x) else 0.)
        selected_h += direct
        rival_h += credit
        print(f'First-solve reuse: selected closures {direct:.2f} h, '
              f'rival closures cover {avoided} grandchildren, {credit:.2f} h (SE {se:.2f})')

        # Compare rows at the same column. The third finalist varies by parent.
        by_col = {line: {k.split(':')[-1]: k for k in group} for line, group in groups.items()}

        def qpb(k):
            return info['cells'][k.split(',')[1]]['qpb']

        for a, left in by_col.items():
            for b, right in by_col.items():
                if a >= b:
                    continue
                diff = sum(abs(qpb(left[j]) - qpb(right[j])) for j in left) / len(left)
                agree = sum(roots[left[j]].fate == roots[right[j]].fate for j in left)
                print(f'{a}/{b}  mean absolute QPB difference {diff/1e6:.4f}M, fate matches {agree}/79')

        for a, b in [('r9', 'r11'), ('r11', 'r9')]:
            keys = groups[a]
            live = [k for k in keys if roots[k].kids]
            other = {x for k in groups[b] for x in frames.get(k, [])}
            paths = [x for k in live for x in frames[k]]
            seen = [x for k in live for x in draws[k]]
            if auto.line != wide and a == 'r9':
                for x in seen:
                    if reverse(x) in records:
                        print(f'  Matched {x}: {records[x][7]} vs {records[reverse(x)][7]} in reverse')
            print(f'{a} then {b}: {sum(roots[k].line == b for k in live)}/{len(live)} '
                  f'nonempty branches, {sum(reverse(x) in other for x in paths)}/{len(paths)} '
                  f'common, {sum(reverse(x) in records for x in seen)} timed both ways')
            for common in (True, False):
                def keep(x):
                    return (reverse(x) in other) == common

                sample = [x for x in seen if keep(x)]
                h, _ = rows.estimate(keys, roots, draws, lambda x: hours(x) if keep(x) else 0.)
                print(f'  {"common" if common else "only here"}: {len(sample)} drawn, '
                      f'{sum(records[x][7] == "B" for x in sample)} branched, estimated {h:.2f} h')

    print(f'\nReuse credits: selected {selected_h:.2f} h, rival {rival_h:.2f} h')
    print('\nCPU h difference   first    last    mean      SE')
    for name, values in results.items():
        firsts, lasts, errors = zip(*values)
        x, y = sum(firsts), sum(lasts)
        print(f'{name:16} {x:7.2f} {y:7.2f} {(x+y)/2:7.2f} {hypot(*errors):7.2f}')


if __name__ == '__main__':
    main()
