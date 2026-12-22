"""Tabulate pair_probe output for the requests of score.py.

  python3 -I table.py N DIR REQUESTS OUTPUT

Gains are fractions of the root gap: (lb_child - lb0) / (cutoff - lb0), lb0 the better of
the root's own certified bound and its frozen-pool continuation with the same step cap
(the `root` request), 1 for a fathomed child. `nodes` is the size of a tree in which every
node repeats the same split until the accumulated gain reaches the gap:
N(G) = 1 + sum_i N(G - g_i), N(G <= 0) = 1 (a crude estimate; inf when a child gains nothing)."""
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
UNITS = 400


def tree(gains):
    """Nodes of the uniform tree for these child gains (fractions of the gap)."""
    steps = [min(UNITS, int(g * UNITS)) for g in gains]      # rounded down: pessimistic
    if min(steps) <= 0:
        return float('inf')

    @lru_cache(None)
    def nodes(g):
        return 1 if g <= 0 else 1 + sum(nodes(g - s) for s in steps)
    return nodes(UNITS)


def main():
    n, d = int(sys.argv[1]), Path(sys.argv[2])
    best = int((ROOT / f'QAPSOLN/tai{n}b.sln').read_text().split()[1])
    cutoff = best + 0.05
    rootlb = float((d / 'dnn').read_text().split(' best ')[1].split()[0])
    notes = {}
    for line in (d / sys.argv[3]).read_text().splitlines():
        if line.startswith('# '):
            t = line.split()
            key = (t[1], t[2], t[3] if t[1][1] == 'P' else None)
            notes[key] = line[2:]
    res, kids = {}, []
    for line in (d / sys.argv[4]).read_text().splitlines():
        t = line.split()
        if t[0] == 'node':
            res[t[1]] = (float(t[3]), int(t[2]), t[4], float(t[5]))
        elif t[0] == 'child':
            kids.append((int(t[2]), int(t[3]), int(t[4]), float(t[5]), t[6], float(t[7])))
    cont = res['root'][0]
    lb0 = max(rootlb, cont)
    gap = cutoff - lb0
    print(f'tai{n}b: cutoff {cutoff:.2f}, root bound {rootlb:.0f} (gap {100 * (cutoff - rootlb) / cutoff:.3f}%), '
          f'continued {res["root"][1]} steps on the frozen pool {cont:.0f}; lb0 {lb0:.0f}, gap {gap:.0f}')

    def gain(lb):
        return 1.0 if lb > cutoff else (lb - lb0) / gap

    cl = list(map(int, (d / 'clusters.txt').read_text().split()))
    sets = [set(map(int, x.split())) for x in (d / 'sets.txt').read_text().splitlines() if x.strip()]
    opt = list(map(int, (d / 'opt.txt').read_text().split()))        # facility at each location
    loc = {f: i for i, f in enumerate(opt)}
    print('| kind | split | moment | gain yes | gain no | optimum on | min | product | nodes | CPU s |')
    print('|---|---|---:|---:|---:|---|---:|---:|---:|---:|')
    summary = {}
    for key, note in notes.items():
        t = note.split()
        kind = t[0]
        if kind[1] == 'P':
            name = f'{t[1]}:{t[2]}:{t[4]}'
            a, b = res.get(f'{kind}:{name}:S'), res.get(f'{kind}:{name}:D')
            label, moment = f'facilities {t[1]},{t[2]} same side of ' + ('clusters' if t[4] == '-1' else f'set {t[4]} ({t[6]} loc)'), t[8]
            i, j, part = loc[int(t[1])], loc[int(t[2])], int(t[4])
            yes = cl[i] == cl[j] if part < 0 else (i in sets[part]) == (j in sets[part])
        else:
            name = f'{t[1]}:{t[3]}'
            a, b = res.get(f'{kind}:{name}:I'), res.get(f'{kind}:{name}:O')
            label, moment = f'facility {t[1]} in set {t[3]} ({t[5]} loc)', t[7]
            yes = loc[int(t[1])] in sets[int(t[3])]
        if a is None or b is None:
            continue
        g1, g2 = gain(a[0]), gain(b[0])
        nodes = tree([g1, g2])
        summary.setdefault(kind, []).append((min(g1, g2), g1 * g2, nodes, g1 if yes else g2, g2 if yes else g1))
        print(f'| {kind} | {label} | {moment} | {g1:.3f} | {g2:.3f} | {"yes" if yes else "no"} | {min(g1, g2):.3f} | '
              f'{g1 * g2:.4f} | {nodes:.3g} | {a[3] + b[3]:.1f} |')
    for kind, v in summary.items():
        best_ = max(v)
        med = lambda k: sorted(x[k] for x in v)[len(v) // 2]
        print(f'{kind}: best min gain {best_[0]:.3f} (product {best_[1]:.4f}, nodes {best_[2]:.3g}); '
              f'median min gain {med(0):.3f}; median gain of the side with the optimum {med(3):.3f}, without {med(4):.3f}')
    if kids:
        gains = sorted(gain(k[3]) for k in kids)
        closed = sum(g >= 1 for g in gains)
        open_ = [g for g in gains if g < 1]
        q = lambda p: open_[min(len(open_) - 1, int(p * len(open_)))] if open_ else float('nan')
        nodes = tree(gains)
        print(f'A: line of {len(kids)} children: {closed} close, {len(open_)} survive; survivor gains '
              f'min {q(0):.3f} quartile {q(0.25):.3f} median {q(0.5):.3f} upper quartile {q(0.75):.3f}; '
              f'nodes {nodes:.3g}; CPU s {sum(k[5] for k in kids):.1f}')
        print('   survivors (location:facility gain, * holds the optimum):',
              ' '.join(f'{k[0]}:{k[1]} {gain(k[3]):.2f}' + ('*' if opt[k[0]] == k[1] else '') for k in kids if gain(k[3]) < 1))
        its = sorted(k[2] for k in kids if gain(k[3]) >= 1)
        if its:
            print(f'   closed children: iterations median {its[len(its) // 2]}, max {its[-1]}')


if __name__ == '__main__':
    main()
