"""Check a run's tree from its per-node trace (infra/phase1/runs/RUN/nodes.txt.gz, QAP_NODE_TRACE's
format, latest/bnb.C): every node but the root has a branched parent (the node whose fixes are its own
less one pair), no node appears twice, and every branched node has as many children as the trace says it
made (its kids field). A unit lost by the coordinator would show as a branched node short of children.
Prints the counts and exits 1 if any is not zero.

    python3 tools/tree_check.py infra/phase1/runs/tai60b-261205/nodes.txt.gz [...]
"""
import collections
import gzip
import sys


def check(path):
    nodes, dup = {}, 0
    outcomes = collections.Counter()
    lines = {}
    for line in gzip.open(path, 'rt'):
        f = line.split()
        if not f or f[0] != 'node':
            continue
        fixes = frozenset() if f[2] == '-' else frozenset(f[2].split(','))
        kids = int(f[10]) if f[7] == 'B' and f[10] != '-' else None
        if kids is not None:
            lines[fixes] = (f[2], f[9])
        if fixes in nodes:
            dup += 1
        nodes[fixes] = (int(f[1]), f[7], kids)
        outcomes[f[7]] += 1
    found = collections.Counter()
    orphans = unbranched = 0
    for fixes, (d, _, _) in nodes.items():
        if d == 0:
            continue
        parents = [fixes - {p} for p in fixes if nodes.get(fixes - {p}, (None,))[0] == d - 1]
        if not parents:
            orphans += 1
        elif not any(nodes[q][1] == 'B' for q in parents):
            unbranched += 1
        else:
            found[next(q for q in parents if nodes[q][1] == 'B')] += 1
    short = extra = missing = 0
    for fixes, (d, k, kids) in nodes.items():
        if k == 'B' and kids is not None:
            if found[fixes] != kids and short + extra < 5:
                history, line = lines[fixes]
                print(f"child count mismatch at depth {d}, fixes {history}, line {line}, "
                      f"expected {kids}, found {found[fixes]}", file=sys.stderr)
            if found[fixes] < kids:
                short += 1
                missing += kids - found[fixes]
            elif found[fixes] > kids:
                extra += 1
    print(f"{path}: {len(nodes) + dup} records, {dict(outcomes)}; duplicates {dup}, without a parent {orphans}, "
          f"parent not branched {unbranched}, branched nodes short of children {short} ({missing} children), "
          f"with more than they made {extra}")
    return dup + orphans + unbranched + short + extra


if __name__ == '__main__':
    bad = sum(check(p) for p in sys.argv[1:])
    sys.exit(1 if bad else 0)
