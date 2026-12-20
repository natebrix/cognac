#!/usr/bin/env python3
"""levels_summary.py DIR...: the trees kept level by level by level.sh (and d1.sh for level 1).

Per DIR and level: nodes bounded, by outcome (B branched, D fathomed by the first DNN solve, C by
the cut phase, Q by QPB, E enumerated, P fathomed when taken off the stack), iterations and CPU seconds of the first solves and of the phases from the
DNN trace, inherited rows of 4+ members, and whether the level finished (its state file exists)."""
import os, re, sys

def level(d, L):
    nt = f"{d}/nodes.{L}.txt"; dt = f"{d}/dnn.{L}.txt"
    if L == 1 and not os.path.exists(nt): nt, dt = f"{d}/nodes.txt", f"{d}/dnn.txt"
    if not os.path.exists(nt): return None
    out = {}
    for line in open(nt):
        f = line.split()
        if f and f[0] == "node" and int(f[1]) == L: out[f[-5]] = out.get(f[-5], 0) + 1
    it1 = itc = ph = k4 = 0; c1 = cc = 0.0
    if os.path.exists(dt):
        for line in open(dt):
            if f" depth {L} " not in line: continue
            a, b = line.split(" | cut ", 1)
            m = re.search(r"iters (\d+) cpu ([\d.]+)", a); it1 += int(m.group(1)); c1 += float(m.group(2))
            m = re.search(r"kept4 (\d+)", a); k4 += int(m.group(1)) if m else 0
            m = re.search(r"iters (\d+) cpu ([\d.]+)", b)
            if m: ph += 1; itc += int(m.group(1)); cc += float(m.group(2))
    done = os.path.exists(f"{d}/d{L}.state")
    return out, it1, c1, ph, itc, cc, k4, done

for d in sys.argv[1:]:
    d = d.rstrip("/"); tot = [0, 0, 0.0]
    for L in range(0, 40):
        r = level(d, L)
        if r is None:
            if L > 1: break
            continue
        out, it1, c1, ph, itc, cc, k4, done = r
        n = sum(out.values()); tot[0] += n; tot[1] += it1 + itc; tot[2] += c1 + cc
        print(f"{os.path.basename(d):12s} depth {L:2d}: nodes {n:4d}  B {out.get('B',0):3d} D {out.get('D',0):4d} C {out.get('C',0):3d} Q {out.get('Q',0):3d} E {out.get('E',0):2d} P {out.get('P',0):2d}"
              f" | first solves {it1:6d} it {c1:7.1f} s | phases {ph:3d}: {itc:6d} it {cc:7.1f} s | inherited rows of 4+ {k4:7d}"
              + ("" if done else " | UNFINISHED level"))
    print(f"{os.path.basename(d):12s} total: nodes {tot[0]}, DNN iterations {tot[1]}, DNN CPU {tot[2]:.0f} s")
