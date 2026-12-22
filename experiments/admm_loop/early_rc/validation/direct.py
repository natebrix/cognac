"""Time one complete tai60b node in each arm, with the usual CP policy enabled."""
import argparse
import csv
import math
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from roots import ENV, LIMIT, RECIPE, ROOT, State, history
from report import production


def compare(solver, out, checkpoint, collect):
    state = State(checkpoint)
    (node, warm), = state.nodes
    if state.obj != 608215055 or state.found or not warm:
        raise ValueError(f"Unexpected checkpoint at {checkpoint}")
    fixes = history(node)
    tag = checkpoint.stem.replace(".", "-").replace(":", "_")
    results = []
    for arm in ("off", "on"):
        base = out / f"{tag}-{arm}"
        if not collect:
            par = RECIPE
            if arm == "on":
                par = out / f"{tag}.par"
                par.write_text(RECIPE.read_text().replace(
                    "[settings]", f"[settings]\ncut.rc_frozen_nodes = {LIMIT}", 1))
            env = dict(ENV, QAP_NODE_TRACE=f"{base}.nodes", QAP_DNN_TRACE=f"{base}.dnn",
                       QAP_RC_TRACE=f"{base}.rc")
            with base.with_suffix(".log").open("x") as log:
                subprocess.run([solver, "-p", par, "-r", checkpoint, "--allow-settings-change",
                                "-d", str(len(fixes.split(","))), "-o", f"{base}.state",
                                "../qaplib/tai60b.dat"], cwd=ROOT / "latest", env=env,
                               stdout=log, stderr=subprocess.STDOUT, check=True)
        row = production(out, base.name, fixes)
        end = State(base.with_suffix(".state"))
        if (end.nodes or end.found or end.obj != state.obj or
                row["warm"] != "1" or row["pool"] != "1"):
            raise ValueError(f"Unexpected result for {base}")
        results.append(row)
    control, probe = results
    line, = base.with_suffix(".rc").read_text().splitlines()
    rc = dict(zip(line.split()[::2], line.split()[1::2]))
    if (not int(control["cp_it"]) or int(probe["cp_it"]) or probe["status"] != "D"
            or float(probe["bound"]) != 608215055 or rc["frozen_hit"] != "1"
            or not 1 <= int(rc["frozen_visits"]) <= LIMIT
            or control["first_it"] != probe["first_it"] or probe["first_it"] != rc["frozen_it"]
            or not math.isclose(float(control["first"]), float(rc["frozen_best"]),
                                rel_tol=0, abs_tol=0.000051)):
        raise ValueError(f"Failed to reproduce the proof on {tag}")
    return dict(case=tag, path=fixes, m=control["m"], iterations=control["first_it"],
                first=control["first"], gl=rc["frozen_gl"], visits=rc["frozen_visits"],
                probe_s=rc["frozen_cpu"], baseline_status=control["status"],
                cp_iterations=control["cp_it"], cp_s=control["cp_s"],
                baseline_s=control["parent_s"], treatment_s=probe["parent_s"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("checkpoints", type=Path, nargs="+")
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=args.collect)
    rows = [compare(args.solver.resolve(), out, c.resolve(), args.collect) for c in args.checkpoints]
    with (out / "direct.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
