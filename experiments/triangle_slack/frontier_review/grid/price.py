"""Price the differences between two first-pass kernels on a warm sko49t branch."""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))
from bench.parallel import State


def require(ok, what):
    if not ok:
        raise ValueError(what)


def price(work, name, solver, source, node, fix, row, col):
    key = work/f"{name}-{row}-{col}"
    output = key.with_suffix(".state")
    trace = key.with_suffix(".nodes")
    if not output.exists():
        start = key.with_suffix(".input")
        source.write(str(start), [node])
        env = {k:v for k,v in os.environ.items() if not k.startswith(("GRID_PAIR", "QAP_", "DNN_"))}
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
                   QAP_NODE_TRACE=str(trace), QAP_DNN_TRACE=str(key.with_suffix(".dnn")),
                   QAP_DNN_WARM_DIR=str(work/"warm"))
        cmd = [solver, "-p", work/(name+"-auto.par"), "-r", start, "-d", "7",
               "-s", "SYM/sko49t.sym", "-o", output, "../qaplib/sko49t.dat"]
        with key.with_suffix(".log").open("x") as log:
            subprocess.run(cmd, cwd=ROOT/"latest", env=env,
                           stdout=log, stderr=subprocess.STDOUT, check=True)
    state = State(output)
    line, = trace.read_text().splitlines()
    fields = line.split()
    require(not state.nodes and state.counters[0] == 1 and not state.found and state.obj == 23386
            and fields[2] == f"{fix},{row}:{col}" and fields[7] in ("C","D"), line)
    return fields[7], f"{state.times[0]:.6f}"


def run(work, name, solver):
    stem = work/(name+"-auto")
    data = {}
    for line in stem.with_suffix(".log").read_text().splitlines():
        if not line.startswith("PAIR "):
            continue
        _, row, col, order, both, status, visits, leaves, cpu = line.split()
        key = (int(row), int(col), int(order), int(both))
        require(key not in data and status in ("limited","excluded"), line)
        data[key] = (status, int(visits), int(leaves), cpu)
    pairs = sorted({(r,c) for r,c,_,_ in data})
    require(len(pairs) == 43 and len(data) == 172, "missing screens")
    state = State(stem.with_suffix(".state"))
    state.zero_stats()
    baseline = {}
    for text, warm in state.nodes:
        fields = text.split()
        r = int(fields[54 + int(fields[1])-1])
        c = int(fields[5+r])
        baseline[r,c] = (text, warm)
    require(set(baseline) == {(r,c) for r,c in pairs if data[r,c,0,0][0] == "limited"},
            "baseline frontier differs")
    parent = stem.with_suffix(".nodes").read_text().split()
    require(parent[7] == "B" and len(state.nodes) == int(parent[10]), "wrong frontier")
    with (work/(name+".csv")).open("w") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("case row col method status visits leaves first_s second_s outcome child_s".split())
        for row, col in pairs:
            costs = ("","")
            if data[row,col,0,0][0] != data[row,col,0,1][0]:
                require((row,col) in baseline, "unexpected loss requires control with RC off")
                costs = price(work, name, solver, state, baseline[row,col], parent[2], row, col)
                print(row, col, *costs, flush=True)
            for mode, title in enumerate(("screen","both")):
                # In order 0 screen runs first. In order 1 both runs first.
                a, b = data[row,col,mode,mode], data[row,col,1-mode,mode]
                require(a[:3] == b[:3], (row,col,mode))
                out.writerow([name,row,col,title,*a,b[3],*(costs if mode else ("",""))])
            f.flush()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("case", choices=["c35","c7"])
    p.add_argument("--solver", type=Path, default=ROOT/"latest/bnbdrv")
    a = p.parse_args()
    run(a.work.resolve(), a.case, a.solver.resolve())
