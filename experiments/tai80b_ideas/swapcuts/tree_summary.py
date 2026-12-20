#!/usr/bin/env python3
"""tree_summary.py DIR NAME...: one line per full solve from its log, node trace and DNN trace
(DIR/NAME.log, .trace, .dnn): the objective proved, nodes, branched nodes, fathoms by cause, DNN
solves and iterations (first solves + cut phases), rows, CPU seconds."""
import re
import sys
from collections import Counter
from pathlib import Path


def summary(d, name):
    log = (d / f"{name}.log").read_text()
    obj = re.findall(r"New objective value:\s*(\S+)", log)
    done = "---- RESULTS ----" in log
    fate, cpu, deepest = Counter(), 0.0, 0
    for line in (d / f"{name}.trace").read_text().splitlines():
        t = line.split()
        fate[t[7]] += 1
        cpu += float(t[-1])
        if t[7] == "B":
            deepest = max(deepest, int(t[1]))
    solves = first = phases = cp = rows = active = 0
    for line in (d / f"{name}.dnn").read_text().splitlines():
        solves += 1
        f = line.split(" | ")
        first += int(re.search(r" iters (\d+)", f[1]).group(1))
        if f[2].startswith("cut 1"):
            phases += 1
            cp += int(re.search(r" iters (\d+)", f[2]).group(1))
            m = re.search(r" swap (\d+)/(\d+)", f[2])
            if m:
                active += int(m.group(1))
                rows += int(m.group(2))
    nodes = sum(v for k, v in fate.items() if k != "P")
    return (f"{name}: {'finished' if done else 'NOT FINISHED'} objective {obj[-1] if obj else '-'} | nodes {nodes} "
            f"branched {fate['B']} (deepest {deepest}) fathomed D {fate['D']} C {fate['C']} Q {fate['Q']} enumerated {fate['E']} "
            f"discarded {fate['P']} | DNN solves {solves} phases {phases} iterations {first} + {cp} = {first + cp} | "
            f"rows {active}/{rows} | cpu {cpu:.0f} s")


if __name__ == "__main__":
    d = Path(sys.argv[1])
    for name in sys.argv[2:]:
        print(summary(d, name))
