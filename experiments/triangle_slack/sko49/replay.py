"""Recreate three parents and replay selected warm children, one node per call."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from bench.parallel import State

RECIPE = ROOT / "infra/phase1/recipes/sko49_d2r10_sb_r12_hocp_sbd2.par"
PARENTS = {
    "a": "45:0,27:1,40:16",
    "b": "45:0,27:1,40:9",
    "c": "45:0,27:1,40:23,43:48,9:26",
}
KIDS = {"a7": "46:7", "b7": "46:7", "c35": "46:35", "c7": "46:7"}
UB = 23386


def select(folder, tag):
    """Use the parent's shared Y/Z, cuts and X. Never borrow a sibling's bound."""
    parent = tag[0]
    state = State(folder / f"{parent}.state")
    assert (
        state.n == 49 and state.obj == UB and not state.found and state.counters[0] == 1
    )
    warm = state.nodes[0][1]
    assert warm and warm.ref and Path(warm.ref).is_file()
    assert all(w is warm for _, w in state.nodes)
    expected = [-1] * 49
    history = []
    for fix in PARENTS[parent].split(","):
        i, j = map(int, fix.split(":"))
        history.append(i)
        expected[i] = j
    w = warm.text.split()
    assert list(map(int, w[1:50])) == expected
    assert w[-2].startswith("P1/") and int(w[-2].split("/")[4]) > 0
    i, j = map(int, KIDS[tag].split(":"))
    assert expected[i] == -1 and j not in expected
    expected[i] = j
    history.append(i)
    matching = [
        node
        for node in state.nodes
        if list(map(int, node[0].split()[5:54])) == expected
    ]
    if matching:
        (chosen,) = matching
        assert list(map(int, chosen[0].split()[54 : 54 + len(history)])) == history
        origin = "shipped"
    else:
        # Rule 12 may choose a different line from the original run. Use
        # the same parent state for the requested counterfactual child.
        row = (folder / f"{parent}.nodes").read_text().split()
        assert (
            row[2] == PARENTS[parent]
            and row[7] == "B"
            and row[9] not in (f"r{i}", f"c{j}")
        )
        # Bound recorded to four decimal places. Round down conservatively.
        lb = max(float(row[4]), float(row[5])) - 0.001
        d = len(history)
        chosen = (
            " ".join(
                map(
                    str, ["node", d, lb, lb, d, *expected, *history, *([-1] * (49 - d))]
                )
            ),
            warm,
        )
        origin = "projected"
    state.zero_stats()
    return state, chosen, origin


def run(folder, tag, arm, solver):
    is_parent = tag in PARENTS
    if is_parent != (arm == "parent"):
        raise ValueError("Use parent for a,b,c and control, fixed or auto for children")
    folder.mkdir(exist_ok=True, parents=True)
    (folder / "warm").mkdir(exist_ok=True)
    stem = folder / (tag if is_parent else tag + "-" + arm)
    settings = "cut.cp_iters = 350"
    depth = len(PARENTS[tag[0]].split(","))
    if is_parent:
        args = ["-F", PARENTS[tag], "-u", str(UB)]
    else:
        state, chosen, origin = select(folder, tag)
        print(tag, origin, flush=True)
        checkpoint = stem.with_suffix(".input")
        state.write(str(checkpoint), nodes=[chosen])
        args = ["-r", str(checkpoint), "--allow-settings-change"]
        depth += 1
        if arm != "control":
            settings += f"""
cut.rc_auto_scale = {int(arm == "auto")}
cut.rc_frozen_nodes = 100000
cut.rc_probe_nodes = 200000
cut.rc_probe_late = 1
cut.rc_probe_max = 49
cut.rc_child_nodes = 20000"""
    par = stem.with_suffix(".par")
    with par.open("x") as f:
        f.write(
            RECIPE.read_text().replace(
                "[settings]\n", "[settings]\n" + settings + "\n", 1
            )
        )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
        QAP_DNN_WARM_DIR=str(folder / "warm"),
        QAP_DNN_TRACE_HIST="1",
        QAP_NODE_TRACE=str(stem) + ".nodes",
        QAP_RC_TRACE=str(stem) + ".rc",
        QAP_DNN_TRACE=str(stem) + ".dnn",
    )
    after = stem.with_suffix(".state")
    cmd = [
        solver,
        "-p",
        par,
        *args,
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
    for ext in (".nodes", ".rc"):
        trace = stem.with_suffix(ext)
        if trace.exists():
            print(trace.read_text().strip())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("tag", choices=[*PARENTS, *KIDS])
    p.add_argument("arm", choices=["parent", "control", "fixed", "auto"])
    p.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    a = p.parse_args()
    run(a.folder.resolve(), a.tag, a.arm, a.solver.resolve())
