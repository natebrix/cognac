"""Measure immediate work skipped by one scale relative to the other."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from bench.parallel import State


def run(folder, tag, solver, reference):
    sides = [reference, "auto"]
    states = [State(folder / f"{tag}-{arm}.state") for arm in sides]
    if any(not s.nodes for s in states):
        raise ValueError("Need a branching node on both sides")
    warm = states[0].nodes[0][1]
    assert warm and warm.ref and Path(warm.ref).is_file()
    assert all(
        w and w.text == warm.text and w.ref == warm.ref
        for s in states
        for _, w in s.nodes
    )
    # Match full frontier records including inherited and predicted bounds.
    available = [dict(s.nodes) for s in states]
    for i, state in enumerate(states):
        state.zero_stats()
        side = tag + "-" + sides[i]
        for node in sorted(available[i].keys() - available[1 - i].keys()):
            fields = node.split()
            depth = int(fields[1])
            row = int(fields[5 + state.n + depth - 1])
            col = int(fields[5 + row])
            stem = folder / f"{side}-only-{row}-{col}"
            checkpoint = stem.with_suffix(".input")
            state.write(str(checkpoint), nodes=[(node, available[i][node])])
            env = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("QAP_", "DNN_"))
            }
            env.update(
                OPENBLAS_NUM_THREADS="1",
                OMP_NUM_THREADS="1",
                VECLIB_MAXIMUM_THREADS="1",
                QAP_DNN_WARM_DIR=str(folder / "warm"),
                QAP_NODE_TRACE=str(stem) + ".nodes",
                QAP_DNN_TRACE=str(stem) + ".dnn",
            )
            after = stem.with_suffix(".state")
            cmd = [
                solver,
                "-p",
                folder / (side + ".par"),
                "-r",
                checkpoint,
                "-d",
                str(depth),
                "-s",
                "SYM/sko49t.sym",
                "-o",
                after,
                "../qaplib/sko49t.dat",
            ]
            with stem.with_suffix(".log").open("x") as log:
                subprocess.run(
                    cmd,
                    cwd=ROOT / "latest",
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                )
            assert State(after).counters[0] == 1
            print(sides[i], stem.with_suffix(".nodes").read_text().strip(), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("tag")
    p.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    p.add_argument("--reference", choices=["fixed", "control"], default="fixed")
    a = p.parse_args()
    run(a.folder.resolve(), a.tag, a.solver.resolve(), a.reference)
