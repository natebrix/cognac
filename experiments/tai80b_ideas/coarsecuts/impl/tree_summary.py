#!/usr/bin/env python3
"""tree_summary.py PREFIX...: one line per run of tree.sh (PREFIX.log, PREFIX.trace, PREFIX.dnn).

Nodes by outcome from the node trace (B branched, D fathomed by the first DNN solve, C by the cut
phase, Q by QPB, E enumerated, P fathomed when taken off the stack: the log's node count leaves P out), DNN iterations (first solves, phases) and CPU from the DNN trace,
rows of 4+ members separated / active at the end of the phases / inherited by pooled solves, and the
solver's total time. --depth D counts only nodes of depth <= D (equal-depth comparison of
unfinished trees)."""
import re, sys

def run(prefix, maxdepth):
    out = {}
    for line in open(prefix + ".trace"):
        f = line.split()
        if f[0] != "node" or int(f[1]) > maxdepth: continue
        out[f[-5]] = out.get(f[-5], 0) + 1
    it1 = itc = ph = 0; cpu1 = cpuc = 0.0; sep = act = inh = pooled = 0
    for line in open(prefix + ".dnn"):
        m = re.search(r"depth (\d+) ", line)
        if int(m.group(1)) > maxdepth: continue
        a, b = line.split(" | cut ", 1)
        m = re.search(r"iters (\d+) cpu ([\d.]+) warm \d+ pool (\d+)", a)
        it1 += int(m.group(1)); cpu1 += float(m.group(2)); pooled += int(m.group(3))
        m = re.search(r"kept4 (\d+)", a)
        if m: inh += int(m.group(1))
        m = re.search(r"iters (\d+) cpu ([\d.]+)", b)
        if m: ph += 1; itc += int(m.group(1)); cpuc += float(m.group(2))
        m = re.search(r"hyper (\d+) (?:hyper_)?active (\d+)", b)
        if m: sep += int(m.group(1)); act += int(m.group(2))
    log = open(prefix + ".log").read()
    t = re.search(r"Total Time: ([\d.]+)", log)
    obj = re.findall(r"New objective value: (\d+)", log)
    n = sum(out.values())
    print(f"{prefix.split('/')[-1]:12s} nodes {n:6d}  B {out.get('B',0):5d} D {out.get('D',0):5d} C {out.get('C',0):5d} Q {out.get('Q',0):5d} "
          f"E {out.get('E',0):4d} P {out.get('P',0):4d} | first solves: iters {it1:8d} cpu {cpu1:8.1f} pooled {pooled:5d} | phases {ph:5d} iters {itc:8d} cpu {cpuc:8.1f} | "
          f"rows4+ separated {sep:6d} active {act:6d} inherited {inh:7d} | total {t.group(1) if t else 'unfinished'} s, objective {obj[-1] if obj else '-'}")

args = sys.argv[1:]
maxdepth = 10**9
if "--depth" in args:
    i = args.index("--depth"); maxdepth = int(args[i + 1]); del args[i:i + 2]
for p in args: run(p, maxdepth)
