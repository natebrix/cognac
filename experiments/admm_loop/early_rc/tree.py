"""Isolate the live probe on a real tai60b subtree, with exit RC off and on."""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "experiments/triangle_slack/production"))
from smoke import RECIPES, State, fixes, parse_output


def run(out, label, exit_rc, early):
    par = RECIPES / ("tai60b_rc.par" if exit_rc else "tai60b.par")
    if early:
        text = par.read_text().replace("[settings]", "[settings]\ncut.rc_probe_nodes = 100000", 1)
        par = out / f"{label}.par"
        par.write_text(text)
    nodes, rc, state, log = (out / f"{label}.{ext}" for ext in ("nodes", "rc", "state", "log"))
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_NODE_TRACE=str(nodes), QAP_RC_TRACE=str(rc))
    env.pop("QAP_GUIDE_FILE", None)
    path = fixes("tai60b", "t60m21", "37:22")
    cmd = ["./bnbdrv", "-p", par, "-u", "608215055", "-o", state, "-F", path, "../qaplib/tai60b.dat"]
    with log.open("x") as f:
        subprocess.run(cmd, cwd=ROOT / "latest", env=env, stdout=f, stderr=subprocess.STDOUT, check=True)
    result = parse_output(log.read_text())
    saved = State(str(state))
    if not result["finished"] or not result["nodes"] or result["objective"] is not None or saved.nodes or saved.found:
        raise RuntimeError(f"Expected an exhausted subtree and no incumbent update, got {result}")
    rows = [dict(zip(r[::2], r[1::2])) for r in map(str.split, rc.read_text().splitlines())] if rc.exists() else []
    hits = [int(r["probe_hit"]) for r in rows if "probe_hit" in r]
    if hits and not early or any(int(r["ready"]) for r in rows) != exit_rc:
        raise RuntimeError(f"Unexpected RC activity in {label}")
    cpu = sum(float(r.get("probe_cpu", 0)) for r in rows)
    return [label, result["nodes"], result["solver_time"], len(hits), hits.count(10), hits.count(50), f"{cpu:.6f}"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    out = parser.parse_args().out.resolve()
    out.mkdir(parents=True)
    with (out / "tree.csv").open("x") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["arm", "nodes", "cpu", "probed_nodes", "hit10", "hit50", "probe_cpu"])
        for label, exit_rc, early in [("early", False, True), ("exit", True, False),
                                      ("both", True, True), ("cp", False, False)]:
            row = run(out, label, exit_rc, early)
            print(*row, flush=True)
            writer.writerow(row)
            f.flush()
