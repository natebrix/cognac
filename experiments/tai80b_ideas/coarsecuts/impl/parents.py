#!/usr/bin/env python3
"""parents.py DEPTH DIR...: an unfinished level compared parent by parent.

Each DIR holds a tree kept level by level (level.sh): nodes.DEPTH.txt is the node trace of the
level, finished or not. A node of the level belongs to the parent its fixes name but the last.
For every parent whose children are all in the trace of every DIR that branched it (the parent's
kids field in nodes.{DEPTH-1}.txt), one line per DIR: children, how they ended, the gap the
branching ones leave (cutoff - bound), DNN CPU seconds. Then the totals over the parents every
DIR finished.
"""
import sys
from collections import defaultdict
from pathlib import Path


def level(d, depth):
    """parent -> list of (outcome, gap left, cpu) for the level's nodes"""
    out = defaultdict(list)
    f = d / f"nodes.{depth}.txt"
    if not f.exists():
        return out
    for line in f.read_text().splitlines():
        t = line.split()
        if len(t) < 12 or t[0] != "node" or int(t[1]) != depth:
            continue
        parent = t[2].rsplit(",", 1)[0]
        bound = max(float(x) for x in t[3:6] if x != "-")
        out[parent].append((t[7], float(t[6]) - bound, float(t[11])))
    return out


def kids(d, depth):
    """parent -> the children it was given at the level above"""
    out = {}
    for line in (d / f"nodes.{depth - 1}.txt").read_text().splitlines():
        t = line.split()
        if len(t) >= 12 and t[0] == "node" and t[7] == "B":
            out[t[2]] = int(t[10])
    return out


def main():
    depth, dirs = int(sys.argv[1]), [Path(a) for a in sys.argv[2:]]
    lv = {d: level(d, depth) for d in dirs}
    kd = {d: kids(d, depth) for d in dirs}
    parents = sorted(set().union(*[set(k) for k in kd.values()]))
    done = [p for p in parents
            if all(p not in kd[d] or len(lv[d].get(p, [])) == kd[d][p] for d in dirs)]
    tot = {d: [0, 0, 0.0, 0.0] for d in dirs}
    for p in done:
        for d in dirs:
            if p not in kd[d]:
                print(f"{p:8s} {d.name:10s} not branched at depth {depth - 1}")
                continue
            rows = lv[d][p]
            b = [r for r in rows if r[0] == "B"]
            cpu = sum(r[2] for r in rows)
            ends = " ".join(f"{c} {sum(r[0] == c for r in rows):3d}" for c in "BDCQ")
            print(f"{p:8s} {d.name:10s} children {len(rows):3d}  {ends}  gap left {sum(r[1] for r in b):12.0f}  cpu {cpu:8.1f} s")
            for i, v in enumerate((len(rows), len(b), sum(r[1] for r in b), cpu)):
                tot[d][i] += v
    print(f"parents finished in every arm that branched them: {len(done)} of {len(parents)}")
    for d in dirs:
        n, b, g, c = tot[d]
        seen = sum(len(v) for v in lv[d].values())
        print(f"{d.name:10s} over those: children {n}, branch {b}, gap left {g:.0f}, cpu {c:.0f} s"
              f"   (level so far: {seen} nodes of {sum(kd[d].values())})")


if __name__ == "__main__":
    main()
