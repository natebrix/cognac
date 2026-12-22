"""Reconstruct the four depth-one frontiers for the small tai30b study."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / 'bench'))
from parallel import State


def main():
    d = Path('n30')
    s = State(d / 'root.state')
    n = s.n
    assert n == 30 and not s.found and s.counters[0] == 1 and len(s.nodes) == n
    b = s.nodes[0][0].split()[2]
    w = s.nodes[0][1]
    assert w and w.ref and all(warm is w and line.split()[2] == b for line, warm in s.nodes)
    assert all(line.split()[5+22] != '-1' for line, _ in s.nodes)
    s.zero_stats()
    s.write(str(d / 'r22.state'))
    for j in (12, 19):
        nodes = []
        for i in range(n):
            p = ['-1']*n
            p[i] = str(j)
            hist = [str(i)] + ['-1']*(n-1)
            nodes.append((' '.join(['node', '1', b, b, '1', *p, *hist]), w))
        s.write(str(d / f'c{j}.state'), nodes=nodes)
    # Only for this diagnostic. Read the locally repeated probe, not the archive.
    records = [x.split() for x in (d / 'combined200.txt').read_text().splitlines()]
    g, = (x for x in records if x[:2] == ['group', '2-geo'])
    rows = sorted(int(x[2]) for x in records if x[:2] == ['member', '2-geo'] and x[3] == '19')
    if rows != list(range(10, 30)) or g[2] != '19' or float(g[5]) <= s.obj - .95:
        sys.exit('c19 did not reproduce. No survivor replay prepared.')
    s.write(str(d / 'c19kept.state'), nodes=nodes[:10])


if __name__ == '__main__':
    main()
