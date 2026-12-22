#!/usr/bin/env python3
"""subtrees.py OFF.trace ON.trace [PREFIX]: two node traces of the same problem (QAP_NODE_TRACE of
two finished depth-first solves from the same incumbent), per subtree below PREFIX (default: per
depth-one node): the root's fate (B branched, C fathomed by the cut phase, D by the first solve),
nodes, branched nodes and CPU seconds in each. Prints the subtrees that differ or hold more than
one node, then the totals."""
import sys


def subtrees(path, prefix):
    out = {}
    for line in open(path):
        w = line.split()
        if len(w) < 8 or w[1] == "0":
            continue
        fixes = w[2].split(",")
        if fixes[:len(prefix)] != prefix or len(fixes) <= len(prefix):
            continue
        s = out.setdefault(fixes[len(prefix)], [0, 0, 0.0, "?"])
        s[0] += 1
        s[1] += w[-5] == "B"
        s[2] += float(w[-1])
        if len(fixes) == len(prefix) + 1:
            s[3] = w[-5]
    return out


def main():
    prefix = sys.argv[3].split(",") if len(sys.argv) > 3 else []
    a, b = subtrees(sys.argv[1], prefix), subtrees(sys.argv[2], prefix)
    ta, tb = [0, 0, 0.0], [0, 0, 0.0]
    for k in list(a) + [k for k in b if k not in a]:
        x, y = a.get(k, [0, 0, 0.0, "-"]), b.get(k, [0, 0, 0.0, "-"])
        for i in range(3):
            ta[i] += x[i]
            tb[i] += y[i]
        if x[0] > 1 or y[0] > 1 or x[3] != y[3]:
            print(f"{k:<6} off {x[3]} nodes {x[0]:5d} branched {x[1]:3d} cpu {x[2]:6.0f} | "
                  f"on {y[3]} nodes {y[0]:5d} branched {y[1]:3d} cpu {y[2]:6.0f}")
    print(f"all    off   nodes {ta[0]:5d} branched {ta[1]:3d} cpu {ta[2]:6.0f} | "
          f"on   nodes {tb[0]:5d} branched {tb[1]:3d} cpu {tb[2]:6.0f}")


if __name__ == "__main__":
    main()
