#!/usr/bin/env python3
"""d1_summary.py CUTOFF DIR...: the depth-one children of d1.sh's arms, from each DIR/dnn.txt.

Per arm: children bounded by DNN, fathomed by the first (pooled) solve, by the cut phase, left
open; the open children's gaps (cutoff - best certified bound: sum, mean, largest); iterations and
CPU of first solves and phases; inherited rows of 4+ members. With two or more arms, the children
(matched by their fix) are compared with the first arm: differences of the first-solve bound and of
the final certified bound over the children whose first solve missed in both arms (a solve that
fathoms stops at the cutoff, so its bound says nothing more), and each such child's line."""
import re, sys

def read(d):
    kids = {}
    for line in open(d + "/dnn.txt"):
        m = re.search(r"depth 1 fixes (\S+) \| first lb ([\d.]+) .*? status (\w+) iters (\d+) cpu ([\d.]+)", line)
        if not m: continue
        k = {"first": float(m.group(2)), "it1": int(m.group(4)), "cpu1": float(m.group(5)), "best": float(m.group(2)),
             "itc": 0, "cpuc": 0.0, "phase": 0}
        m4 = re.search(r"kept (\d+) dropped (\d+)(?: kept4 (\d+))?", line)
        k["kept"] = int(m4.group(1)); k["kept4"] = int(m4.group(3) or 0)
        c = re.search(r"\| cut 1 best ([\d.]+) rounds \d+ iters (\d+) cpu ([\d.]+)", line)
        if c: k.update(best=max(k["first"], float(c.group(1))), itc=int(c.group(2)), cpuc=float(c.group(3)), phase=1)
        k["fath"] = int(re.search(r"fathomed (\d)", line.split("| cutoff")[1]).group(1))
        kids[m.group(1)] = k
    return kids

cutoff = float(sys.argv[1]); arms = [(d.rstrip("/").split("/")[-1], read(d)) for d in sys.argv[2:]]
for name, kids in arms:
    f1 = sum(1 for k in kids.values() if k["fath"] and not k["phase"]); fc = sum(1 for k in kids.values() if k["fath"] and k["phase"])
    gaps = [cutoff - k["best"] for k in kids.values() if not k["fath"]]
    print(f"{name:14s} children {len(kids):3d}  fathomed: first solve {f1:2d}, phase {fc:2d}; open {len(gaps):2d}"
          + (f" (gap sum {sum(gaps):.0f}, mean {sum(gaps)/len(gaps):.0f}, largest {max(gaps):.0f})" if gaps else "")
          + f" | first solves {sum(k['it1'] for k in kids.values())} iters {sum(k['cpu1'] for k in kids.values()):.0f} s"
          f" | phases {sum(k['phase'] for k in kids.values())}: {sum(k['itc'] for k in kids.values())} iters {sum(k['cpuc'] for k in kids.values()):.0f} s"
          f" | inherited rows {sum(k['kept'] for k in kids.values())}, of 4+ members {sum(k['kept4'] for k in kids.values())}")
base = arms[0][1]
for name, kids in arms[1:]:
    common = [f for f in kids if f in base]
    miss = [f for f in common if kids[f]["phase"] and base[f]["phase"]]      # both first solves missed: comparable bounds
    d1 = [kids[f]["first"] - base[f]["first"] for f in miss]
    db = [kids[f]["best"] - base[f]["best"] for f in miss if not kids[f]["fath"] and not base[f]["fath"]]
    only = [sum(1 for f in common if a[f]["phase"] and not b[f]["phase"]) for a, b in ((base, kids), (kids, base))]
    print(f"{name} - {arms[0][0]}: {len(common)} children in both; first solve missed in both: {len(miss)}"
          + (f" (first-solve bound mean {sum(d1)/len(d1):+.0f}, better in {sum(x > 0 for x in d1)})" if d1 else "")
          + f"; missed only in {arms[0][0]}: {only[0]}, only in {name}: {only[1]}"
          + (f"; final bound over the {len(db)} open in both: mean {sum(db)/len(db):+.0f}, better in {sum(x > 0 for x in db)}" if db else ""))
    for f in sorted(set(f for f in common if kids[f]["phase"] or base[f]["phase"])):
        a, b = base[f], kids[f]
        print(f"   {f:6s} {arms[0][0]}: first {a['first']:.0f} ({a['it1']} it) best {a['best']:.0f} ({a['itc']} it) fathomed {a['fath']} | "
              f"{name}: first {b['first']:.0f} ({b['it1']} it) best {b['best']:.0f} ({b['itc']} it) fathomed {b['fath']}")
