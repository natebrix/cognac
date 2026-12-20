#!/usr/bin/env python3
"""levels_compare.py CUTOFF DIR_A DIR_B [DEPTH...]: the nodes two level-by-level trees share at each
DEPTH (default 2 3), from DIR/dnn.DEPTH.txt: how many each arm fathoms, and for every shared node
that either arm had to run a cut phase on, both arms' first-solve bound, final certified bound and
iterations."""
import re, sys

def read(f, L):
    kids = {}
    for line in open(f):
        m = re.search(r"depth (\d+) fixes (.*?) \| first lb ([\d.]+) .*? status (\w+) iters (\d+)", line)
        if not m or int(m.group(1)) != L: continue
        k = {"first": float(m.group(3)), "it1": int(m.group(5)), "best": float(m.group(3)), "phase": 0, "itc": 0}
        c = re.search(r"\| cut 1 best ([\d.]+) rounds \d+ iters (\d+)", line)
        if c: k.update(best=max(k["first"], float(c.group(1))), phase=1, itc=int(c.group(2)))
        k["fath"] = int(re.search(r"fathomed (\d)", line.split("| cutoff")[1]).group(1))
        kids[m.group(2)] = k
    return kids

cutoff = float(sys.argv[1]); A, B = sys.argv[2].rstrip("/"), sys.argv[3].rstrip("/")
na, nb = A.split("/")[-1], B.split("/")[-1]
for L in [int(x) for x in sys.argv[4:]] or [2, 3]:
    a, b = read(f"{A}/dnn.{L}.txt", L), read(f"{B}/dnn.{L}.txt", L)
    common = [f for f in a if f in b]
    print(f"depth {L}: {na} {len(a)} DNN nodes, {nb} {len(b)}, shared {len(common)}; of the shared, fathomed: {na} {sum(a[f]['fath'] for f in common)}, "
          f"{nb} {sum(b[f]['fath'] for f in common)}; iterations on them: {na} {sum(a[f]['it1'] + a[f]['itc'] for f in common)}, "
          f"{nb} {sum(b[f]['it1'] + b[f]['itc'] for f in common)}")
    for f in common:
        if a[f]["phase"] or b[f]["phase"]:
            x, y = a[f], b[f]
            print(f"   {f:20s} {na}: first {x['first']:.0f} best {x['best']:.0f} gap {max(0, cutoff - x['best']):9.0f} ({x['it1']}+{x['itc']} it) fathomed {x['fath']} | "
                  f"{nb}: first {y['first']:.0f} best {y['best']:.0f} gap {max(0, cutoff - y['best']):9.0f} ({y['it1']}+{y['itc']} it) fathomed {y['fath']}")
