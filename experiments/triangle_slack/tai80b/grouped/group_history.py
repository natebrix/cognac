"""Offline footprint of single-line packets in saved Taillard trees, no solver calls."""
from collections import Counter, defaultdict
from math import comb, ceil, sqrt
from pathlib import Path
import gzip


def read(name):
    d = Path('infra/phase1/runs') / name
    assert 'PASS: the optimum' in (d / 'compare.txt').read_text()
    nodes, children = {}, defaultdict(dict)
    with gzip.open(d / 'nodes.txt.gz', 'rt') as f:
        for line in f:
            if not line.startswith('node '):
                continue
            v = line.split()
            path = tuple(v[2].split(',')) if v[2] != '-' else ()
            assert len(path) == int(v[1]) and path not in nodes
            nodes[path] = v
    for p in nodes:
        if p:
            children[p[:-1]][p[-1]] = nodes[p]
    for p, r in nodes.items():
        if r[7] == 'B':
            assert int(r[10]) == len(children[p])
        elif p in children:
            raise ValueError('child under a terminal node')
    return nodes, children


def instance(case):
    n, *data = map(int, Path('qaplib', case+'.dat').read_text().split())
    assert len(data) == 2*n*n
    a, b = [[data[i*n:(i+1)*n] for i in range(r*n,(r+1)*n)] for r in (0,1)]
    assert a == list(map(list, zip(*a))) and not any(a[i][i] for i in range(n))
    flow = [[b[i][j]+b[j][i] for i in range(n)] for j in range(n)]
    return a, flow


def partition(a, flow):
    # Complete linkage on the distance matrix, merging ties by least index.
    # For a fixed row, the varying columns index flows. Compare symmetrized
    # flow profiles (L1 difference excluding the mutual entry) at same k.
    n = len(a)
    profile = [[sum(abs(flow[i][k]-flow[j][k]) for k in range(n) if k != i and k != j)
                for i in range(n)] for j in range(n)]

    def classes(metric):
        active = [(i,) for i in range(n)]
        while len(active) > ceil(sqrt(n)):
            _, x, y = min((max(metric[i][j] for i in u for j in v), u, v)
                          for u in active for v in active if u < v)
            active.remove(x)
            active.remove(y)
            active.append(tuple(sorted(x+y)))
        return {i: s for s in active for i in s}
    return {'r': classes(profile), 'c': classes(a)}


def opportunity(groups, kids):
    """Credit only direct child work when the entire packet qualifies."""
    stats = Counter()
    for event in ('D', 'CD'):
        ok = [v for v in kids.values() if v[7] in event]
        n, g = len(kids), len(ok)
        cpu = sum(float(v[-1]) for v in ok)
        stats[event+'total'] = cpu
        for group in groups.values():
            s = len(group)
            if s < 2:
                continue
            if event == 'CD':
                stats.update(packets=1, covered=s)
            # Exact expectation over a uniform permutation of the surviving
            # assignments within this parent, preserving all packet sizes.
            prob = comb(g, s) / comb(n, s)
            stats[event+'random'] += prob*s*cpu/max(g, 1)
            stats[event+'randomkids'] += prob*s
            if all(v[7] in event for v in group):
                stats[event] += sum(float(v[-1]) for v in group)
                stats[event+'kids'] += s
                stats[event+'packets'] += 1
    return stats


def mean_scores(a, flow, path, edges):
    """Uniform-completion mean up to a common offset and positive scale.

    Ignore fixed/fixed costs. L is induced by the current fixed assignments.
    After forcing (i,j), add L[i,j], the remaining mean linear term, the
    terms incident to i, and the mean for unordered pairs of remaining rows.
    Multiply through by (m-1)(m-2) to keep the ranking exact.
    """
    fixed = dict(tuple(map(int, edge.split(':'))) for edge in path)
    rows = [i for i in range(len(a)) if i not in fixed]
    cols = [j for j in range(len(a)) if j not in fixed.values()]
    m = len(rows)
    assert m == len(cols) and m >= 3
    ar = {i: sum(a[i][u] for u in rows) for i in rows}
    fc = {j: sum(flow[j][v] for v in cols) for j in cols}
    at, ft = sum(ar.values())//2, sum(fc.values())//2
    L = {(i, j): sum(a[i][u]*flow[j][v] for u, v in fixed.items())
         for i in rows for j in cols}
    total = sum(L.values())
    result = {}
    for edge in edges:
        i, j = map(int, edge.split(':'))
        rest = total - sum(L[i,v] for v in cols) - sum(L[u,j] for u in rows) + L[i,j]
        result[edge] = ((m-1)*(m-2)*L[i,j] + (m-2)*(rest + ar[i]*fc[j])
                        + 2*(at-ar[i])*(ft-fc[j]))
    return result


def main(name):
    nodes, children = read(name)
    a, flow = instance(name.split('-')[0])
    part = partition(a, flow)
    print(f"{name}, node CPU {sum(float(r[-1]) for r in nodes.values())/3600:.3f} h")
    for axis in 'cr':
        acc = Counter()
        comp = Counter()
        print(f"{axis} sizes", *sorted(map(len, set(part[axis].values()))))
        for p, kids in children.items():
            line = nodes[p][9]
            if line[0] != axis or len(kids) < 2:
                continue
            groups = defaultdict(list)
            label = {}
            for edge, v in kids.items():
                i, j = map(int, edge.split(':'))
                fixed, varying = (j, i) if axis == 'c' else (i, j)
                assert fixed == int(line[1:])
                label[edge] = part[axis][varying]
                groups[label[edge]].append(v)
            stats = opportunity(groups, kids)
            acc.update(parents=1, kids=len(kids))
            acc.update(stats)
            if len(kids) >= 3:
                score = mean_scores(a, flow, p, kids)
                protect = label[min(score, key=lambda e: (score[e], e))]
                outside = [v for e, v in kids.items() if label[e] != protect]
                if len(outside) >= 2:
                    comp.update(opportunity({0: outside}, kids))
            if name == 'tai60b-next-base' and axis == 'c' and len(kids) >= 6:
                print(f'  {",".join(p)} {line}, {len(kids)} kids, protected {min(protect)}..{max(protect)}')
                for g, t in sorted(groups.items()):
                    assert g == tuple(range(min(g), max(g)+1))
                    print(f'    {min(g)}..{max(g)}: {dict(Counter(v[7] for v in t))} CPU {sum(float(v[-1]) for v in t):.1f} s')
        print(f'  {acc["parents"]} parents, {acc["kids"]} retained, D CPU {acc["Dtotal"]/3600:.3f} h, C/D CPU {acc["CDtotal"]/3600:.3f} h')
        for policy, stats in (("groups", acc), ("complement", comp)):
            print(f'  {policy}: {stats["packets"]} packets covering {stats["covered"]}')
            for e in ('D', 'CD'):
                print(f'    {e} qualifying packets {stats[e+"packets"]}, '
                      f'kids {stats[e+"kids"]} vs random {stats[e+"randomkids"]:.1f}, '
                      f'CPU h {stats[e]/3600:.3f} vs random {stats[e+"random"]/3600:.3f}, '
                      f'CPU s/attempt {stats[e]/max(1,stats["packets"]):.1f}')


def root_check():
    a, flow = instance("tai80b")
    part = partition(a, flow)
    _, _, *p = map(int, Path("QAPSOLN/tai80b.sln").read_text().split())
    for axis in "cr":
        edges = [f"{k}:7" if axis == "c" else f"6:{k}" for k in range(80)]
        score = mean_scores(a, flow, (), edges)
        best = min(edges, key=lambda e: (score[e], e))
        protected = part[axis][edges.index(best)]
        ref = p.index(8) if axis == "c" else p[6]-1
        print(f"tai80b {axis} min mean {best}, protecting {len(protected)} values, "
              f"reference {edges[ref]} protected: {ref in protected}")


if __name__ == '__main__':
    for name in ('tai60b-next-base', 'tai60b-next-sweeps', 'tai60b-frozen', 'tai50b-261211-cp'):
        main(name)
    root_check()
