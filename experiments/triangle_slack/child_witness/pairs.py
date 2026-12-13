"""Run serial tai20b and tai25b pairs with and without child witnesses."""

import argparse
import csv
import gzip
import os
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from coord.common import State, objective, read_instance
import tree_check

COUNTS = "parent_nodes children child_nodes child_leaves child_solved child_limited child_invalid child_updated".split()


def policy(n, parent):
    # Short CP stress test at n=20. Production laptop CP limits at n=25.
    cp, giveup = (40, 20) if n == 20 else (2000, 1000)
    with ZipFile(ROOT / "experiments/admm_loop/early_rc/dec13/laptop-data.zip") as archive:
        text = archive.read("tai35b-child/policy.par").decode()
    for old, new in [
        ("cut.rc_nodes = 0", f"cut.rc_nodes = {parent}"),
        ("tai35b.comb.txt", f"tai{n}b.comb.txt"),
        ("cut.cp_iters = 6000", f"cut.cp_iters = {cp}"),
        ("cut.giveup = 2400:0", f"cut.giveup = {giveup}:0"),
        ("[block d5-33]", f"[block d5-{n-2}]"),
        ("when = depth 5:33", f"when = depth 5:{n-2}"),
    ]:
        if text.count(old) != 1:
            raise ValueError(f"Unexpected archived setting {old}")
        text = text.replace(old, new)
    return text


def run(solver, folder, text, use, n):
    data = ROOT / f"qaplib/tai{n}b.dat"
    opt = int((ROOT / f"QAPSOLN/tai{n}b.sln").read_text().split()[1])
    folder.mkdir()
    par, state, trace, rc = (folder / name for name in ("run.par", "final.state", "nodes", "rc"))
    par.write_text(text.replace("[settings]", f"[settings]\ncut.rc_child_witness = {use}", 1))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_NODE_TRACE=str(trace), QAP_RC_TRACE=str(rc))
    with (folder / "run.log").open("x") as log:
        start = time.monotonic()
        subprocess.run([solver, "-p", par, "-u", str(opt + 1), "-o", state, data],
                       cwd=ROOT / "latest", stdout=log, stderr=subprocess.STDOUT, env=env, check=True)
        wall = time.monotonic() - start

    inst, st = read_instance(data), State(str(state))
    perm = list(map(int, st.perm))
    if (st.nodes or not st.found or st.obj != opt or sorted(perm) != list(range(inst[0]))
            or objective(inst, perm) != opt):
        raise ValueError(f"Unfinished solve or incorrect incumbent in {folder}")
    nodes = trace.read_bytes()
    with gzip.open(folder / "nodes.gz", "wb") as f:
        f.write(nodes)
    if (not nodes.startswith(b"node 0 - ") or len(nodes.splitlines()) != st.counters[0] + sum(st.arrays["pop_f_level"])
            or tree_check.check(str(folder / "nodes.gz"))):
        raise ValueError(f"Invalid tree in {folder}")
    records = [dict(zip(t[::2], t[1::2])) for t in map(str.split, rc.read_text().splitlines())]
    root, = (r for r in records if r["fixes"] == "-")
    for r in records:
        if not int(r["children"]):
            continue
        if int(r["child_invalid"]) or (int(r["child_updated"]) and not use):
            raise ValueError(r)
        if int(r["child_solved"]):
            p = list(map(int, r["child_perm"].split(",")))
            fixed = [] if r["fixes"] == "-" else r["fixes"].split(",")
            pairs = [tuple(map(int, fix.split(":"))) for fix in fixed + [r["child_fix"]]]
            if (sorted(p) != list(range(inst[0])) or any(p[i] != j for i, j in pairs)
                    or objective(inst, p) != int(r["child_best"]) or int(r["child_best"]) != opt):
                raise ValueError(r)
    counts = [int(root[k]) if int(root["children"]) or k == "parent_nodes" else 0 for k in COUNTS]
    return [round(st.times[0], 6), round(wall, 6), st.counters[0], int(st.obj),
            *counts, root.get("child_best", ""), root.get("child_fix", "")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--size", type=int, choices=(20, 25), default=20)
    args = parser.parse_args()
    if args.reps < 1:
        parser.error("--reps must be positive")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with (out / "pairs.csv").open("x", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["parent_limit", "rep", "witness", "cpu_s", "wall_s", "nodes", "objective",
                         *("root_" + key for key in COUNTS), "root_child_best", "root_child_fix"])
        parents = (0, 200, 5000000) if args.size == 20 else (1000, 5000000)
        for parent in parents:
            text = policy(args.size, parent)
            for rep in range(1, args.reps + 1):
                for use in ((0, 1) if rep % 2 else (1, 0)):
                    result = run(args.solver.resolve(), out / f"p{parent}-r{rep}-w{use}", text, use, args.size)
                    writer.writerow([parent, rep, use, *result])
                    f.flush()
