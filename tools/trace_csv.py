"""A run's tree as CSV, for readers outside the repository (JP's site, Dec 6).

    python3 tools/trace_csv.py nodes NODES.txt[.gz] OUT.csv[.gz]
    python3 tools/trace_csv.py levels results.txt OUT.csv

nodes: one row per line of the solver's per-node trace (QAP_NODE_TRACE; format in latest/bnb.C), in the
trace's order:

  id          the line's place in the trace, from 0. A laptop run's processes append each node as it is
              decided, so the order is the order of decisions; a coordinator run's trace is its units' traces
              in merge order, so the order is by unit, not by time
  parent      the parent's id (the node whose fixes are this node's less the last pair); empty at the root
  depth       the number of facilities fixed
  facility, location   the pair this node fixed (0-based; empty at the root)
  qpb, dnn, cut        the bounds computed at the node: QPB (or GLB), the DNN bound's first solve, the cut
                       phase's best; empty where not computed
  bound       the largest of the three: the node's lower bound
  cutoff      the incumbent less just under the objective's step, against which the node was decided
  outcome     B branched; Q, D, C fathomed by QPB, the DNN first solve, the cut phase; E enumerated (three or
              fewer free facilities); P discarded when popped (its bound was above a newer incumbent)
  branch_on   for B: r<facility> (each child puts that facility at one free location) or c<location> (each
              child puts one free facility there)
  children    for B: the children it made
  cpu_s       CPU seconds the node took

levels: one row per depth from a run's results.txt: the solver's own counts (nodes, the fathoms by cause,
popped, the CPU seconds of the level) and branched, the nodes neither fathomed nor enumerated.
"""
import csv
import gzip
import sys

WORDS = {'B': 'branched', 'Q': 'fathomed (QPB)', 'D': 'fathomed (DNN)', 'C': 'fathomed (cut phase)',
         'E': 'enumerated', 'P': 'discarded'}


def opener(path, mode):
    return gzip.open(path, mode + 't', newline='') if path.endswith('.gz') else open(path, mode, newline='')


def nodes(src, out):
    ids, rows = {}, []
    with opener(src, 'r') as f:
        for line in f:
            x = line.split()
            if not x or x[0] != 'node':
                continue
            depth, fixes = int(x[1]), x[2]
            nid = len(rows)
            ids[fixes] = nid
            if fixes == '-':
                parent, fac, loc = '', '', ''
            else:
                pairs = fixes.split(',')
                head = ','.join(pairs[:-1]) or '-'
                parent = ids.get(head)
                if parent is None:   # fixes listed in another order: match as a set
                    want = frozenset(pairs[:-1])
                    parent = next((ids[k] for k in ids if k != '-' and frozenset(k.split(',')) == want and
                                   k.count(',') == depth - 2), None) if depth > 1 else ids.get('-')
                fac, loc = pairs[-1].split(':')
            vals = [None if v == '-' else float(v) for v in x[3:6]]
            got = [v for v in vals if v is not None]
            rows.append([nid, '' if parent is None else parent, depth, fac, loc,
                         *['' if v is None else f'{v:.4f}' for v in vals],
                         f'{max(got):.4f}' if got else '', '' if x[6] == '-' else x[6], x[7],
                         '' if x[9] == '-' else x[9], '' if x[10] == '-' else x[10], x[11]])
    with opener(out, 'w') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['id', 'parent', 'depth', 'facility', 'location', 'qpb', 'dnn', 'cut', 'bound', 'cutoff',
                    'outcome', 'branch_on', 'children', 'cpu_s'])
        w.writerows(rows)
    missing = sum(1 for r in rows if r[1] == '' and r[2] > 0)
    print(f'{out}: {len(rows)} nodes, {missing} without a parent in the trace')


def table(lines, header):
    """the rows under the first line that starts with header, up to the next blank or non-numeric line"""
    rows, on = [], False
    for line in lines:
        if line.startswith(header):
            on = True
            continue
        if on:
            x = line.split()
            if not x or not x[0].isdigit():
                break
            rows.append(x)
    return rows


def levels(src, out):
    lines = open(src).read().splitlines()
    main = {int(r[0]): r for r in table(lines, 'level    nodes\t%fathom')}
    cause = {int(r[0]): r for r in table(lines, 'level  fathoms')}
    enum_total = next((int(l.split('/')[-1]) for l in lines if l.strip().startswith('Nodes:')), 0)
    deepest = max(main)
    with open(out, 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['depth', 'nodes', 'fathomed', 'fathomed_qpb', 'fathomed_dnn', 'fathomed_cut', 'popped',
                    'branched', 'cpu_s'])
        for d in sorted(main):
            n = int(main[d][1])
            c = cause.get(d)
            fq, fd, fc, pop = (int(v) for v in c[2:6]) if c else (0, 0, 0, 0)
            fat = fq + fd + fc
            enum = enum_total if d == deepest else 0   # the enumerated leaf: not branched (see below)
            w.writerow([d, n, fat, fq, fd, fc, pop, n - fat - enum, main[d][4]])
    print(f'{out}: {len(main)} depths')


if __name__ == '__main__':
    if len(sys.argv) != 4 or sys.argv[1] not in ('nodes', 'levels'):
        sys.exit(__doc__.split('\n\n')[1])
    (nodes if sys.argv[1] == 'nodes' else levels)(sys.argv[2], sys.argv[3])
