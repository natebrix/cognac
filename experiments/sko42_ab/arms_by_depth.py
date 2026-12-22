"""Whole-tree arms side by side, by depth, from their per-node traces (collect.sh's runs/RUN/nodes.txt.gz,
QAP_NODE_TRACE's format, latest/bnb.C). Written for sko49's step-2 arms on sko42 (docs/next_runs.md, Dec 8).

  python3 -I experiments/sko42_ab/arms_by_depth.py [--split D] RUNDIR... (the first is the reference)

Prints, per arm: CPU h and nodes by depth; CPU above and from depth D (5) against the reference; the nodes
branched at depths 3-8; and when the arm found its incumbent, as seconds before its last status (incumbent.json's
found_at against status.json's updated) with the nodes decided before then (their cutoff is the starting one).
CPU here is the trace's (each node's, pop to line), a little under compare.txt's.

Host speed: the arms' workers are different machines, and the same work can take several percent more on one
(sko42-261208: identical DNN leaves, the same fixes and bounds, took 3.9% more CPU on sbg's worker than on
base2's). Each arm's factor is its ms per DNN first-solve iteration at depths 3-6 (results.txt, "DNN bound by
level"; the matrix is the same size at a depth whatever the settings) against the reference's, weighted by the
reference's iterations; "norm" divides the arm's CPU by it. Every node is divided, the coordinator's included
(about 13% of the slots, another machine), so the correction is a little too large.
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
    # Older collections such as tai60b-261205 lack the discovery timestamp.
    # The cutoffs and CPU breakdown are still present in the node trace.
    early = None
    inc_path = os.path.join(run, "incumbent.json")
    if os.path.isfile(inc_path):
        with open(inc_path) as f:
            found = json.load(f).get("found_at")
        if found is not None:
            with open(os.path.join(run, "status.json")) as f:
                early = json.load(f)["updated"] - found
    first = max(cutoffs, key=lambda c: float(c) if c != "-" else -1)  # the starting cutoff is the highest
    it = {}
    with open(os.path.join(run, "results.txt")) as f:
        on = False
        for line in f:
            if line.startswith("DNN bound by level"):
                on = True
                continue
            x = line.split()
            if on and len(x) == 7 and x[0].isdigit():
                it[int(x[0])] = (int(x[4]), float(x[6]))
            elif on and x and x[0] != "level":
                break
    return cpu, nodes, branched, early, cutoffs[first], it


HOST_DEPTHS = (3, 4, 5, 6)


def factor(r, ref):
    """The arm's DNN time per iteration at HOST_DEPTHS against the reference's, weighted by the reference's."""
    num = sum(r[5][d][1] / r[5][d][0] * ref[5][d][0] for d in HOST_DEPTHS)
    return num / sum(ref[5][d][1] for d in HOST_DEPTHS)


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
        timing = "n/a" if r[3] is None else f"{r[3]:7.0f} s early"
        print(f"{n:{w}s}{a[0]:10.1f}{pct(a[0], a0[0]):>8s}{b[0]:10.1f}{pct(b[0], b0[0]):>8s}{b[1]:10d}"
              f"{pct(b[1], b0[1]):>8s}  {' '.join(str(r[2][d]) for d in range(3, 9)):15s}"
              f"  {timing:>15s}  {r[4]:7d}")

    F = [factor(r, R[0]) for r in R]
    print(f"\nhost-normalized against {names[0]}: ms per DNN iteration at depths "
          f"{HOST_DEPTHS[0]}-{HOST_DEPTHS[-1]}, the factor, and CPU / factor")
    print(f"{'arm':{w}s}" + "".join(f"{'ms/it d' + str(d):>11s}" for d in HOST_DEPTHS)
          + f"{'factor':>9s}{'norm h':>9s}{'':>8s}{'<' + str(split):>9s}{'':>8s}{str(split) + '+':>9s}{'':>8s}")
    n0 = sum(R[0][0].values()) / 3600
    for n, r, k in zip(names, R, F):
        a, b = part(r, False), part(r, True)
        pct = lambda x, y: f"{100 * (x / y - 1):+6.1f}%"
        tot = sum(r[0].values()) / 3600 / k
        print(f"{n:{w}s}" + "".join(f"{1000 * r[5][d][1] / r[5][d][0]:11.1f}" for d in HOST_DEPTHS)
              + f"{k:9.4f}{tot:9.1f}{pct(tot, n0):>8s}{a[0] / k:9.1f}{pct(a[0] / k, a0[0]):>8s}"
              f"{b[0] / k:9.1f}{pct(b[0] / k, b0[0]):>8s}")


if __name__ == "__main__":
    main(sys.argv[1:])
