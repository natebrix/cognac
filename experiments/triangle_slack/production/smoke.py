"""Compare CP and two-level bounds on tai25b and two Taillard subtrees."""

import argparse
import csv
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RECIPES = ROOT / "infra/phase1/recipes"
sys.path[:0] = [str(ROOT), str(ROOT / "bench")]
from bench import parse_output
from coord.common import State, objective, read_instance

# Pilot tag, last fix, baseline recipe, expected improving solution (if any).
CASES = {
    "tai25b": (None, None, "tai50b_cp", 344355646),
    "tai60b": ("t60m21", "37:22", "tai60b", None),
    "tai50b": ("t50m20", "43:45", "tai50b_cp", 458821517),
}
BUDGETS = ["cut.rc_nodes = 5000000", "cut.rc_child_nodes = 20000"]


def params(path):
    return [
        text
        for line in path.read_text().splitlines()
        if (text := line.partition("#")[0].strip())
    ]


def fixes(name, tag, fix):
    if tag is None:
        return ""
    with (HERE.parent / "warm/cases.csv").open() as f:
        case = next(r for r in csv.DictReader(f) if r["tag"] == tag)
    if case["instance"] != name or fix not in case["children"].split(","):
        raise ValueError(f"Unexpected pilot subtree for {name}")
    return case["parent"] + "," + fix


def laptop_params(out, arm, source):
    # Adapt the tai50b pair identically for a shorter full-tree check.
    replacements = {
        "cut.regions = ../infra/phase1/recipes/tai50b.regions":
            "cut.regions = ../experiments/bound_lab/regions/regions/tai25b.comb.txt",
        "cut.cp_iters = 6000": "cut.cp_iters = 2000",
        "cut.giveup = 2400:0": "cut.giveup = 1000:0",
        "[block d5-48]": "[block d5-23]",
        "when = depth 5:48": "when = depth 5:23",
    }
    lines = params(source)
    if replacements.keys() - set(lines):
        raise ValueError(f"Unexpected settings in {source}")
    path = out / f"tai25b-{arm}.par"
    with path.open("x") as f:
        for line in lines:
            print(replacements.get(line, line), file=f)
    return path


def run(out, name, arms):
    tag, fix, recipe, expected = CASES[name]
    path = fixes(name, tag, fix)
    solution = (ROOT / "QAPSOLN" / (name + ".sln")).read_text().split()
    ub = int(solution[1]) + 1
    par = {"cp": RECIPES / (recipe + ".par"), "rc": RECIPES / (recipe + "_rc.par")}
    base = params(par["cp"])
    if params(par["rc"]) != base[:1] + BUDGETS + base[1:]:
        raise ValueError(f"Unmatched settings in {par['rc']}")
    for arm in arms:
        prefix = out / (name + "-" + arm)
        trace = prefix.with_suffix(".nodes")
        log = prefix.with_suffix(".log")
        state = prefix.with_suffix(".state")
        for file in (trace, state):
            if file.exists():
                raise FileExistsError(file)
        env = dict(
            os.environ,
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            VECLIB_MAXIMUM_THREADS="1",
            QAP_NODE_TRACE=str(trace),
        )
        env.pop("QAP_RC_TRACE", None)
        env.pop("QAP_GUIDE_FILE", None)
        rc_trace = prefix.with_suffix(".rc")
        if arm == "rc":
            if rc_trace.exists():
                raise FileExistsError(rc_trace)
            env["QAP_RC_TRACE"] = str(rc_trace)
        settings = laptop_params(out, arm, par[arm]) if name == "tai25b" else par[arm]
        cmd = [
            "./bnbdrv",
            "-p",
            str(settings),
            "-u",
            str(ub),
            "-o",
            str(state),
            *(["-F", path] if path else []),
            f"../qaplib/{name}.dat",
        ]
        print(f"Running {name} {arm} with UB {ub}, log in {log}", flush=True)
        with log.open("x") as f:
            subprocess.run(
                cmd,
                cwd=ROOT / "latest",
                env=env,
                stdout=f,
                stderr=subprocess.STDOUT,
                check=True,
            )
        result = parse_output(log.read_text())
        saved = State(str(state))
        if (
            not result["finished"]
            or not result.get("nodes")
            or result["objective"] != expected
            or saved.nodes
            or bool(saved.found) != (expected is not None)
        ):
            raise RuntimeError(
                f"Expected a full subtree and objective update {expected}, got {result}"
            )
        if expected is not None:
            p = list(map(int, saved.perm))
            inst = read_instance(ROOT / "qaplib" / f"{name}.dat")
            if (sorted(p) != list(range(inst[0])) or objective(inst, p) != expected
                    or saved.obj != expected):
                raise RuntimeError(f"Invalid incumbent in {state}")
        if arm == "rc" and (
            not rc_trace.exists() or " ready 1 " not in rc_trace.read_text()
        ):
            raise RuntimeError(f"No usable RC certificate recorded for {name}")
        update = expected if expected is not None else "none"
        print(
            f"{name} {arm}  nodes {result['nodes']}  CPU s {result['solver_time']}  "
            f"objective update {update}",
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path, help="directory for fresh per-arm logs and traces")
    p.add_argument("--case", choices=CASES)
    p.add_argument("--arm", choices=["cp", "rc"])
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for name in [args.case] if args.case else CASES:
        run(args.out.resolve(), name, [args.arm] if args.arm else ["cp", "rc"])
