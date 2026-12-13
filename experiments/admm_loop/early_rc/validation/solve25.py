"""Full tai25b checks with and without post-CP RC. Each pair changes one budget."""
import argparse
import csv
import gzip
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "experiments/triangle_slack/production"), str(ROOT / "tools")]
import smoke
import tree_check


def run(solver, out, post, frozen):
    name = ("rc" if post else "cp") + ("-frozen" if frozen else "")
    recipe = smoke.RECIPES / ("tai50b_cp_rc.par" if post else "tai50b_cp.par")
    par = smoke.laptop_params(out, name, recipe)
    if frozen:
        par.write_text(par.read_text().replace("[settings]", "[settings]\ncut.rc_frozen_nodes = 100000", 1))
    base = out / name
    env = {k:v for k,v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_NODE_TRACE=f"{base}.nodes", QAP_RC_TRACE=f"{base}.rc", QAP_DNN_TRACE=f"{base}.dnn")
    with base.with_suffix(".log").open("x") as log:
        subprocess.run([solver, "-p", par, "-u", "344355647", "-o", f"{base}.state", "../qaplib/tai25b.dat"],
                       cwd=ROOT / "latest", env=env, check=True, stdout=log, stderr=subprocess.STDOUT)
    return collect(out, name)


def collect(out, name):
    base = out / name
    result = smoke.parse_output(base.with_suffix(".log").read_text())
    saved = smoke.State(str(base.with_suffix(".state")))
    p = list(map(int, saved.perm))
    data = smoke.read_instance(ROOT / "qaplib/tai25b.dat")
    if (not result["finished"] or not saved.found or saved.nodes or sorted(p) != list(range(25)) or
            smoke.objective(data, p) != 344355646 or saved.obj != 344355646 or result["objective"] != 344355646):
        raise ValueError(f"Bad result for {name}")
    with gzip.open(f"{base}.nodes.gz", "wb") as f:
        f.write(base.with_suffix(".nodes").read_bytes())
    if tree_check.check(f"{base}.nodes.gz"):
        raise ValueError(f"Incomplete tree for {name}")
    rc = base.with_suffix(".rc")
    lines = rc.read_text().splitlines() if rc.exists() else []
    checks = [dict(zip(x[::2], x[1::2])) for x in map(str.split, lines) if "frozen_it" in x]
    if ("frozen" not in name and checks) or any(c["frozen_ready"] != "1" for c in checks):
        raise ValueError(f"Unexpected probe activity in {name}")
    dnn = base.with_suffix(".dnn").read_text().splitlines()
    return [name, result["nodes"], len(dnn), sum(" | cut 1 " in x for x in dnn), len(checks),
            sum(int(c["frozen_hit"]) for c in checks), round(sum(float(c["frozen_cpu"]) for c in checks), 6),
            result["solver_time"], int(saved.obj)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    with (out / "tai25b.csv").open("x") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow("arm nodes dnn cp probes hits probe_s cpu_s optimum".split())
        for post, frozen in [(True, False), (True, True), (False, True), (False, False)]:
            writer.writerow(run(args.solver.resolve(), out, post, frozen))
            f.flush()
