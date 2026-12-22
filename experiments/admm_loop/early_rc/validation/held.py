"""Rebuild four held-out tai60b parents and test every retained child at m = 46."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from roots import ENV, RECIPE, ROOT, State, history, pairs, _warm


def paths():
    # The last (textually sorted) branched history in each depth-three
    # subtree still branching at depth thirteen in the pre-RC archive.
    groups = defaultdict(list)
    with gzip.open(ROOT / "infra/phase1/runs/tai60b-261205/nodes.txt.gz", "rt") as trace:
        for line in trace:
            fields = line.split()
            if fields[:2] == ["node", "13"] and fields[7] == "B":
                groups[tuple(fields[2].split(",")[:3])].append(fields[2])
    selected = {a.split(":")[1]+"_"+c.split(":")[1]: max(groups[a,b,c]) for a,b,c in sorted(groups)}
    if len(groups) != 4 or len(selected) != 4:
        raise ValueError("Expected four distinct depth-three subtrees")
    return selected


def parent(solver, folder, name, path):
    base = folder / name
    env = dict(ENV, QAP_DNN_TRACE_HIST="1", QAP_NODE_TRACE=f"{base}.nodes", QAP_DNN_TRACE=f"{base}.dnn",
               QAP_RC_TRACE=f"{base}.rc", QAP_DNN_WARM_DIR=str(folder / "warm"))
    with base.with_suffix(".log").open("x") as log:
        subprocess.run([solver, "-p", RECIPE, "-u", "608215055", "-F", path, "-d", "13",
                        "-o", f"{base}.state", "../qaplib/tai60b.dat"],
                       cwd=ROOT / "latest", env=env, stdout=log, stderr=subprocess.STDOUT, check=True)


def selection(folder, name, path):
    line, = (folder / f"{name}.nodes").read_text().splitlines()
    row = line.split()
    if row[2] != path or row[6] != "608215054.0500":
        raise ValueError(f"Unexpected parent at {path}")
    state = State(folder / f"{name}.state")
    if state.found or state.obj != 608215055 or len(state.nodes) != (int(row[10]) if row[7] == "B" else 0):
        raise ValueError(f"Unexpected incumbent or frontier at {path}")
    info = dict(parent=name, path=path, bound=row[5], status=row[7], line=row[9],
                survivors=len(state.nodes), cpu_s=row[11])
    cases = []
    if state.nodes:
        perm = [-1]*60
        for fix in path.split(","):
            i, j = map(int, fix.split(":"))
            perm[i] = j
        _warm(state, perm, 47)
        state.zero_stats()
        for index, (node, _) in enumerate(state.nodes):
            prev, fix = history(node).rsplit(",", 1)
            i, j = fix.split(":")
            if prev != path or row[9] not in ("r"+i, "c"+j):
                raise ValueError(f"Wrong branch for {node}")
            cases.append((dict(parent=name, path=path, position=index+1, child=fix), state, index))
    return info, cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--source", type=Path, help="use existing parent checkpoints instead of regenerating")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    out, solver = args.out.resolve(), args.solver.resolve()
    source = args.source.resolve() if args.source else out / "parents"
    histories = paths()
    if not args.source and not args.collect:
        (source / "warm").mkdir(parents=True)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            tasks = [pool.submit(parent, solver, source, k, v) for k, v in histories.items()]
            for task in tasks:
                task.result()
    out.mkdir(exist_ok=True, parents=True)
    parents, cases = [], []
    for key, path in histories.items():
        info, children = selection(source, key, path)
        parents.append(info)
        cases.extend(children)
    with (out / "parents.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, parents[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(parents)
    if cases:
        pairs(solver, out / "pairs", cases, args.jobs, args.collect, "held.csv")
