"""Replay each actual tai40b child through depth one with the witness switch.
Also run the old screen at 23:31 from the same warm input. See README.md.
"""
import argparse
import csv
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from coord.common import State, objective, read_instance

DATA = ROOT / "qaplib/tai40b.dat"
OPT = 637250948
TARGET = 31  # retained assignment 23:31, zero-based
FIELDS = ("depth fix witness cpu_s fate kids open_nodes incumbent parent_nodes children "
          "excluded child_nodes child_leaves child_solved child_limited child_invalid "
          "child_updated child_best child_fix").split()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def run(solver, out, name, policy, depth, args):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_DNN_WARM_DIR=str(out / "warm"))
    for key in ("NODE", "DNN", "RC"):
        env[f"QAP_{key}_TRACE"] = str(out / (name + "." + key.lower()))
    state = out / (name + ".state")
    with (out / (name + ".log")).open("x") as log:
        subprocess.run([solver, "-p", policy, *args, "-o", state, "-d", str(depth), DATA],
                       cwd=ROOT / "latest", env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    return State(str(state))


def collect(out, name, depth, fix, use, st, parent_limit=0):
    raw = (out / (name + ".node")).read_text().splitlines()
    check(len(raw) == 1 and st.counters[0] == 1, name + " expected a single outer node")
    x = raw[0].split()
    check(x[:3] == ["node", str(depth), fix], name + " unexpected fixes")
    rc = out / (name + ".rc")
    row = {}
    if rc.is_file():
        line, = rc.read_text().splitlines()
        t = line.split()
        row = dict(zip(t[::2], t[1::2]))
        check(row["fixes"] == fix and 0 <= int(row["parent_nodes"]) <= parent_limit, name + " unexpected RC call")
    check(len(st.nodes) == (int(x[10]) if x[7] == "B" else 0), name + " stack size")
    check(int(row.get("child_invalid", 0)) == 0, name + " invalid child")
    if st.found:
        p = list(map(int, st.perm))
        check(sorted(p) == list(range(40)) and st.obj == objective(read_instance(DATA), p) == OPT,
              name + " invalid incumbent")
    else:
        check(st.obj == OPT + 1, name + " unexpected cutoff")
    return {**{k: row.get(k, "") for k in FIELDS}, "depth": depth, "fix": fix, "witness": use,
            "cpu_s": round(st.times[0], 6), "fate": x[7], "kids": x[10],
            "open_nodes": len(st.nodes), "incumbent": int(st.obj) if st.found else ""}


def main(out, solver, jobs, reuse):
    with ZipFile(ROOT / "experiments/admm_loop/early_rc/dec13/laptop-data.zip") as archive:
        policy = archive.read("tai40b-child/policy.par").decode()
    out.mkdir(parents=True, exist_ok=True)
    (out / "warm").mkdir(exist_ok=True)
    base = out / "child.par"
    if reuse:
        check(base.read_text() == policy, "different root policy")
        root = State(str(out / "root.state"))
    else:
        with base.open("x") as f:
            f.write(policy)
        root = run(solver, out, "root", base, 0, ["-u", str(OPT + 1)])
    initial = collect(out, "root", 0, "-", 0, root)
    check(not root.found and root.n == 40 and initial["fate"] == "B", "unexpected root")
    frontier = {}
    for line, warm in root.nodes:
        fields = line.split()
        check(warm and fields[1] == fields[4] == "1" and fields[45] == "23", "expected warm row 23")
        j = int(fields[5 + 23])
        check(0 <= j < 40 and j not in frontier, "unexpected child")
        frontier[j] = (line, warm)
    check(TARGET in frontier, "target absent")
    root.zero_stats()
    trial = out / "witness.par"
    with trial.open("x") as f:
        f.write(policy.replace("[settings]", "[settings]\ncut.rc_child_witness = 1", 1))

    def child(case):
        j, use = case
        name = f"c{j}-w{use}"
        start = out / (name + "-in.state")
        root.write(str(start), nodes=[frontier[j]])
        st = run(solver, out, name, trial if use else base, 1,
                 ["--allow-settings-change", "-r", start])
        result = collect(out, name, 1, f"23:{j}", use, st)
        print(name, result["fate"], result["open_nodes"], result["cpu_s"], flush=True)
        return result

    cases = [(TARGET, 0), (TARGET, 1)] + [(j, 1) for j in sorted(frontier) if j != TARGET]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        rows = list(pool.map(child, cases))
    with (out / "replay40.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows([initial, *rows])
    control, treated = rows[:2]
    for field in ("children", "child_nodes", "child_leaves", "child_solved", "child_limited", "child_best", "child_fix"):
        check(control[field] == treated[field], "unmatched " + field)
    for use in (0, 1):
        t = (out / f"c{TARGET}-w{use}.rc").read_text().split()
        r = dict(zip(t[::2], t[1::2]))
        p = list(map(int, r["child_perm"].split(",")))
        i, j = map(int, r["child_fix"].split(":"))
        check(sorted(p) == list(range(40)) and p[23] == TARGET and p[i] == j and
              objective(read_instance(DATA), p) == int(r["child_best"]) == OPT, "invalid screen witness")
        check(int(r["child_updated"]) == use, "update status")
    check(control["open_nodes"] == 1 and not control["incumbent"] and treated["incumbent"] == OPT,
          "unexpected witness result")
    check(not any(r["open_nodes"] for r in rows[1:]), "unfinished depth-one frontier")
    cpu = initial["cpu_s"] + sum(r["cpu_s"] for r in rows[1:])
    print(f"Verified {OPT} with {len(frontier)} children and no open nodes. "
          f"Total root + treated CPU {cpu:.3f} s. Extra control omitted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--reuse-root", action="store_true", help="use an existing root in OUT")
    a = parser.parse_args()
    main(a.out.resolve(), a.solver.resolve(), a.jobs, a.reuse_root)
