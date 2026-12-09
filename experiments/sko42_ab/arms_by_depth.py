"""Whole-tree arms side by side, by depth, from their per-node traces (collect.sh's runs/RUN/nodes.txt.gz,
QAP_NODE_TRACE's format, latest/bnb.C). Written for sko49's step-2 arms on sko42 (docs/next_runs.md, Dec 8).

  python3 -I experiments/sko42_ab/arms_by_depth.py [--split D] RUNDIR... (the first is the reference)

Prints, per arm: CPU h and nodes by depth; CPU above and from depth D (5) against the reference; the nodes
branched at depths 3-8; and when the arm found its incumbent, as seconds before its last status (incumbent.json's
found_at against status.json's updated) with the nodes decided before then (their cutoff is the starting one).
CPU here is the trace's (each node's, pop to line), a little under compare.txt's.
"""
import collections
import gzip
import json
import os
import sys


def read(run):
    cpu, nodes, branched = collections.Counter(), collections.Counter(), collections.Counter()
    cutoffs = collections.Counter()
    with gzip.open(os.path.join(run, "nodes.txt.gz"), "rt") as f:
        for line in f:
            x = line.split()
            if len(x) < 12 or x[0] != "node":
                continue
            d = int(x[1])
            nodes[d] += 1
            cpu[d] += float(x[11])
            if x[7] == "B":
                branched[d] += 1
            if x[7] != "P":
                cutoffs[x[6]] += 1
    inc = json.load(open(os.path.join(run, "incumbent.json")))
    st = json.load(open(os.path.join(run, "status.json")))
    early = st["updated"] - inc["found_at"]
    first = max(cutoffs, key=lambda c: float(c) if c != "-" else -1)  # the starting cutoff is the highest
    return cpu, nodes, branched, early, cutoffs[first]


def main(argv):
    split = 5
    if argv[:1] == ["--split"]:
        split, argv = int(argv[1]), argv[2:]
    if not argv:
        sys.exit(__doc__)
    names = [os.path.basename(r.rstrip("/")) for r in argv]
    R = [read(r) for r in argv]
    deep = max(max(r[1]) for r in R)
    w = max(16, max(len(n) for n in names) + 1)
    print("CPU h (nodes) by depth")
    print("depth" + "".join(f"{n:>{w}}" for n in names))
    for d in range(deep + 1):
        print(f"{d:5d}" + "".join(f"{f'{r[0][d] / 3600:.1f} ({r[1][d]})':>{w}}" for r in R))
    print("total" + "".join(f"{f'{sum(r[0].values()) / 3600:.1f} ({sum(r[1].values())})':>{w}}" for r in R))

    def part(r, deep_part):
        keep = (lambda d: d >= split) if deep_part else (lambda d: d < split)
        return (sum(v for d, v in r[0].items() if keep(d)) / 3600, sum(v for d, v in r[1].items() if keep(d)))

    print(f"\nabove depth {split} and from it, against {names[0]}")
    print(f"{'arm':{w}s}{'CPU h <' + str(split):>10s}{'':>8s}{'CPU h ' + str(split) + '+':>10s}{'':>8s}"
          f"{'nodes ' + str(split) + '+':>10s}{'':>8s}  branched d3-d8   incumbent found   nodes before")
    a0, b0 = part(R[0], False), part(R[0], True)
    for n, r in zip(names, R):
        a, b = part(r, False), part(r, True)
        pct = lambda x, y: f"{100 * (x / y - 1):+6.1f}%"
        print(f"{n:{w}s}{a[0]:10.1f}{pct(a[0], a0[0]):>8s}{b[0]:10.1f}{pct(b[0], b0[0]):>8s}{b[1]:10d}"
              f"{pct(b[1], b0[1]):>8s}  {' '.join(str(r[2][d]) for d in range(3, 9)):15s}"
              f"  {r[3]:7.0f} s early  {r[4]:7d}")


if __name__ == "__main__":
    main(sys.argv[1:])
