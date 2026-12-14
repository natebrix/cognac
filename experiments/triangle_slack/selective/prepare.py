"""Rebuild warm parents, then isolate tai60b subtrees for compare.py."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import DATA, HERE, OPT, ROOT, State, validate
sys.path.insert(0, str(ROOT/"experiments/admm_loop/early_rc/large"))
from frontier import _warm

CASES = {"t60m21": ["33:16", "33:14"],
         "t60m25": ["35:22", "35:1", "30:7", "30:16"],
         "t60m40": ["34:1"], "h60m40": ["34:16", "34:46"],
         "t60m57": ["1:55"]}


def source(tag):
    if tag == "t60m57":
        return "44:58,43:45"
    family = "warm" if tag.startswith("t") else "heldout"
    with (HERE.parent/family/"cases.csv").open() as f:
        return next(r["parent"] for r in csv.DictReader(f) if r["tag"] == tag)


def isolate(folder, tag):
    prefix = source(tag)
    state = State(folder/(tag+".state"))
    if state.obj != OPT+1 or state.found or state.n != 60 or not state.nodes:
        raise ValueError("Expected a branching parent")
    fixes = [tuple(map(int, t.split(":"))) for t in prefix.split(",")]
    fixed = [-1]*state.n
    for i, j in fixes:
        fixed[i] = j
    _warm(state, fixed, state.n-len(fixes))
    trace = (folder/(tag+".nodes")).read_text().split()
    if len(trace) != 12 or trace[2] != prefix or trace[7] != "B":
        raise ValueError("Parent trace mismatch")
    bound, = {text.split()[2] for text, _ in state.nodes}
    if abs(float(bound)-max(float(x) for x in trace[3:6] if x != "-")) > 1.e-3:
        raise ValueError("Expected the same certified parent bound on every child")
    state.zero_stats()
    depth = len(fixes)+1
    warm = state.nodes[0][1]
    for pair in CASES[tag]:
        i, j = map(int, pair.split(":"))
        if fixed[i] != -1 or j in fixed:
            raise ValueError(pair)
        p = fixed.copy()
        p[i] = j
        # Use an actual solver export where possible. For a different
        # branching line retain only the parent's certified lower bound.
        # No predicted bound or sibling-specific information transfers.
        rows = [r for r, _ in state.nodes if list(map(int, r.split()[5:65])) == p]
        if rows:
            node, = rows
        else:
            if tag == "t60m57":
                raise ValueError("Expected an actual r1 child from the root-path run")
            history = [r for r, _ in fixes]+[i]+[-1]*(state.n-depth)
            node = " ".join(map(str, ["node", depth, bound, 0, depth, *p, *history]))
        name = tag+"."+pair.replace(":", "-")
        dest = folder/(name+".state")
        if dest.exists():
            raise FileExistsError(dest)
        state.write(str(dest), [(node,warm)])
        path, _, sha, warm_sha = validate(dest)
        [(check, ref)] = State(dest).nodes
        if path != prefix+","+pair or check != node or ref.text != warm.text:
            raise ValueError("Invalid child state")
        print(name, "exported" if rows else "alternative", sha, warm_sha, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("tags", choices=CASES, nargs="+")
    p.add_argument("--solver", type=Path, default=ROOT/"latest/bnbdrv")
    p.add_argument("--root-parent", type=Path,
                   help="directory with the depth-two parent.state and parent.nodes from the A path")
    args = p.parse_args()
    folder = args.folder.resolve()
    (folder/"warm").mkdir(parents=True, exist_ok=True)
    for tag in args.tags:
        if tag == "t60m57":
            if not args.root_parent:
                p.error("t60m57 requires --root-parent")
            origin = args.root_parent / "parent.state"
            dest = folder/(tag+".state")
            if dest.exists():
                raise FileExistsError(dest)
            with origin.with_suffix(".nodes").open("rb") as inp, dest.with_suffix(".nodes").open("xb") as out:
                shutil.copyfileobj(inp, out)
            State(origin).write(str(dest), link_dir=str(folder/"warm"))
            isolate(folder, tag)
            continue
        prefix = source(tag)
        env = {k:v for k,v in os.environ.items() if not k.startswith(("DNN_", "QAP_"))}
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
                   QAP_DNN_WARM_DIR=str(folder/"warm"), QAP_NODE_TRACE=str(folder/(tag+".nodes")))
        cmd = [args.solver.resolve(), "-p", "../infra/phase1/recipes/tai60b.par",
               "-u", str(OPT+1), "-F", prefix, "-d", str(len(prefix.split(","))),
               "-o", folder/(tag+".state"), DATA]
        with (folder/(tag+".log")).open("x") as log:
            subprocess.run(cmd, cwd=ROOT/"latest", env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        isolate(folder, tag)


if __name__ == "__main__":
    main()
