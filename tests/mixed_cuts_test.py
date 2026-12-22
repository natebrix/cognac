#!/usr/bin/env python3
"""Exercise simultaneous regional, cross-cluster and interchange cuts through a checkpoint.

  python3 tests/mixed_cuts_test.py [--solver PATH]

Without interchange cuts every node has a local bound. With them only permutations
that are globally optimal are guaranteed to satisfy all the rows (see dnncut.h).
"""

import argparse
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile

from brute_force import DEFAULT_SOLVER, make_instance, write_dat
from rcbound_integration import PARAMS, State, enumerate_all, pairs


def check_bounds(trace, costs, swap):
    # A path's possible completions are its parent's with one more assignment.
    # Check the pooled first solve as well as the re-separated CP bound.
    opt = min(costs.values())
    matches = {(): [p for p, z in costs.items() if not swap or z == opt]}
    deepest = -1
    for row in map(str.split, trace.splitlines()):
        path = pairs(row[2])
        if path:
            i, j = path[-1]
            matches[path] = [p for p in matches[path[:-1]] if p[i] == j]
        if swap and not matches[path]:
            continue
        exact = min(costs[p] for p in matches[path])
        for bound in row[4:6]:
            if bound != "-":
                assert float(bound) <= exact + 0.0001, (row, exact)
        if row[5] != "-":
            deepest = max(deepest, len(path))
    assert deepest >= 2, "no CP bound checked after the restart"


def run(solver, folder, costs, side, swap):
    # Short solves and a loose starting target keep a warm frontier at depth two.
    extra = f"""ship.bits = 64
cut.regions = regions
cut.clusters = auto:3
cut.cc = 100:100
cut.pent = 100
cut.hyper = 100:6
cut.swap = {30 if swap else 0}
cut.swap_eff = 0
cut.warm_basis = 1
"""
    params = PARAMS.format(side=side, parent=0, child=0).replace(
        "[settings]\n", "[settings]\n" + extra).replace("cut.cp_iters = 10", "cut.cp_iters = 25")
    (folder / "mixed.par").write_text(params)
    nodes = folder / "nodes"
    nodes.write_text("")
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_DNN_POOL_CHECK="100", QAP_NODE_TRACE=str(nodes))

    def solve(*flags):
        result = subprocess.run([solver, "-p", "mixed.par", "-s", "none.sym", *flags, "x.dat"],
                                cwd=folder, env=env, timeout=30, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr + result.stdout[-1000:]

    opt = min(costs.values())
    solve("-u", str(opt + 1000), "-d", "1", "-o", "saved")
    state = State(folder / "saved")
    assert state.nodes
    # Exercise the same Python state reader and writer used when splitting a frontier.
    state.write(str(folder / "in"))
    kinds = {int(row.split(",")[0]) for token in (folder / "in").read_text().split()
             if token.startswith(f"P1/{side}/") for row in token.split("/")[-1].split(";") if row}
    # Require positive prices in the saved pool. Just requesting a cut in the
    # recipe would miss a configuration that silently switches off a family.
    for family in [{4}, range(10, 26), range(30, 34), range(40, 56)]:
        assert kinds.intersection(family), (side, swap, family, kinds)
    assert (9 in kinds) == swap, kinds

    dnn = folder / "resumed.dnn"
    dnn.write_text("")
    env["QAP_DNN_TRACE"] = str(dnn)
    solve("-r", "in", "-o", "done")
    done = State(folder / "done")
    assert not done.nodes and done.found and done.obj == costs[tuple(map(int, done.perm))] == opt
    inherited = [line for line in dnn.read_text().splitlines() if " depth 2 " in line and " warm 1 pool 1 " in line]
    assert any(re.search(r" kept4 [1-9]", line) for line in inherited)
    assert any(" kept_swap " in line for line in inherited) == swap
    check_bounds(nodes.read_text(), costs, swap)
    print(f"ok   mixed cuts, side {side}, swap {swap}, {len(inherited)} pooled children, optimum {opt}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, default=Path(DEFAULT_SOLVER))
    solver = parser.parse_args().solver.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        data = make_instance("asymB", 8, random.Random(6))
        write_dat(folder / "x.dat", *data)
        costs = enumerate_all(*data)
        (folder / "regions").write_text("0 1 2\n3 4 5\n6 7\n0 1 2 3 4 5\n")
        for side in (0, 1):
            for swap in (False, True):
                run(solver, folder, costs, side, swap)


if __name__ == "__main__":
    main()
