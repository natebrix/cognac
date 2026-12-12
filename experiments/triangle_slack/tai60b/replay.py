"""Warm depth-three replays. See README.md for the isolated build and protocol."""
import argparse
import gzip
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "bench"), str(HERE.parent / "production")]
from parallel import State
import smoke

ARCHIVE = ROOT / "infra/phase1/runs/tai60b-261205/nodes.txt.gz"
RECIPE = smoke.RECIPES / "tai60b_rc.par"
PARENTS = {"a": "44:58,43:45", "b": "44:45,43:58"}
COLS = (33, 39, 24, 59, 19, 29)
UB = 608215055


def cases():
    with gzip.open(ARCHIVE, "rt") as f:
        rows = {x[2]: x for x in map(str.split, f)
                if x[0] == "node" and x[1] == "3" and x[7] == "B"}
    assert set(rows) == {f"{path},1:{j}" for path in PARENTS.values() for j in COLS}
    for j in COLS:
        for key, path in PARENTS.items():
            row = rows[f"{path},1:{j}"]
            assert row[9].startswith("r") and row[10] == "57" and row[6] == "608215054.0500"
            yield key, j, row


def one_node(frontier, path, fix, dest):
    # The archived child can differ from the row chosen by the regenerated
    # parent. Use only the common parent bound and warm data in that case.
    state = State(str(frontier))
    assert state.n == 60 and state.obj == UB and not state.found
    prior = path.split(",") if path else []
    d = len(prior)
    first, warm = state.nodes[0]
    assert warm is not None and warm.ref and Path(warm.ref).is_file()
    x = first.split()
    assert all(w is warm and s.split()[2] == x[2] for s, w in state.nodes)
    assert x[1] == x[4] == str(d + 1) and len(x) == 125
    p = x[5:65]
    history = x[65:]
    p[int(history[d])] = "-1"
    assert ["%s:%s" % (i, p[int(i)]) for i in history[:d]] == prior
    assert warm.text.split(maxsplit=61)[:61] == [str(60 - d)] + p
    i, j = map(int, fix.split(":"))
    assert p[i] == "-1" and str(j) not in p
    p[i], history[d] = str(j), str(i)
    found = [(s, w) for s, w in state.nodes if s.split()[5:] == p + history]
    if not found:
        print("Reconstructed", dest, "from common parent data", flush=True)
        x[3] = x[2]  # never inherit an unrelated child's predicted bound
        found = [(" ".join(x[:5] + p + history), warm)]
    assert len(found) == 1
    state.zero_stats()
    state.write(str(dest), nodes=found)
    return dest


def solve(solver, prefix, args, controls, recipe=RECIPE, instance="tai60b"):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    for k in ("QAP_GUIDE_FILE", "QAP_DNN_WARM_DIR", "REPLAY_ROW", "REPLAY_NO_RC", "REPLAY_STOP"):
        env.pop(k, None)
    env.update(controls)
    prefix.parent.mkdir(parents=True, exist_ok=True)
    for key, ext in [("NODE", "nodes"), ("DNN", "dnn"), ("RC", "rc")]:
        dest = prefix.with_suffix("." + ext)
        if dest.exists():
            raise FileExistsError(dest)
        env[f"QAP_{key}_TRACE"] = str(dest)
    print("Starting", prefix, flush=True)
    with prefix.with_suffix(".log").open("x") as f:
        subprocess.run([solver, "-p", recipe, *args, f"../qaplib/{instance}.dat"],
                       cwd=ROOT / "latest", env=env, stdout=f, stderr=subprocess.STDOUT,
                       check=True)
    rows = prefix.with_suffix(".nodes").read_text().splitlines()
    assert len(rows) == 1, prefix
    print("Finished", prefix, rows[0], flush=True)
    return rows[0].split()


def parent(solver, out, key):
    folder = out / key
    (folder / "warm").mkdir(exist_ok=True, parents=True)
    args = ["-u", str(UB), "-F", PARENTS[key], "-d", "2", "-o", folder / "parent.state"]
    row = solve(solver, folder / "parent", args, {
        "QAP_DNN_WARM_DIR": str(folder / "warm"), "REPLAY_NO_RC": "1",
        "QAP_DNN_TRACE_HIST": "1",
    })
    assert row[7] == "B" and row[2] == PARENTS[key]


def ancestors(solver, out, key):
    # Follow just one path from the serial root. Depths one and two both
    # exceed the historical unit budget, so ship the parent after each.
    folder = out / key
    folder.mkdir(exist_ok=True)
    frontier = out / "root.state"
    path = ""
    for depth, fix in enumerate(PARENTS[key].split(","), start=1):
        name = "first" if depth == 1 else "parent"
        state = one_node(frontier, path, fix, folder / (name + "-in.state"))
        path = path + "," + fix if path else fix
        frontier = folder / (name + ".state")
        row = solve(solver, folder / name, ["-r", state, "-d", str(depth), "-o", frontier],
                    {"QAP_DNN_WARM_DIR": str(out / "warm"), "QAP_DNN_TRACE_HIST": "1"})
        assert row[7] == "B" and row[2] == path


def child(solver, out, case):
    key, j, archived = case
    folder = out / key
    state = one_node(folder / "parent.state", PARENTS[key], f"1:{j}", folder / f"{j}.state")
    prefix = folder / str(j)
    row = solve(solver, prefix, ["-r", state, "-d", "3"],
                {"REPLAY_ROW": archived[9][1:], "QAP_DNN_TRACE_HIST": "1"})
    assert row[2] == archived[2]
    assert " warm 1 pool 1 " in prefix.with_suffix(".dnn").read_text()


def pilot(solver, out, phase):
    folder = out / phase
    folder.mkdir(exist_ok=True, parents=True)
    for name, (tag, fix, recipe, _) in smoke.CASES.items():
        par = smoke.RECIPES / (recipe + "_rc.par")
        if name == "tai25b":
            par = smoke.laptop_params(folder, "rc", par)
        path = smoke.fixes(name, tag, fix)
        opt = int((ROOT / "QAPSOLN" / (name + ".sln")).read_text().split()[1])
        args = ["-u", str(opt + 1)]
        if path:
            args.extend(["-F", path])
        args.extend(["-o", folder / (name + ".state")])
        controls = {"REPLAY_STOP": "1"} if phase == "early" else {}
        solve(solver, folder / name, args, controls, par, name)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("phase", choices=("root", "ancestors", "parents", "heavy", "others",
                                          "nodes", "pilot", "early"))
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    solver, out = args.solver.resolve(), args.out.resolve()
    if args.phase == "root":
        (out / "warm").mkdir(exist_ok=True, parents=True)
        solve(solver, out / "root", ["-u", str(UB), "-o", out / "root.state", "-d", "0"],
              {"QAP_DNN_WARM_DIR": str(out / "warm"), "QAP_DNN_TRACE_HIST": "1"})
    elif args.phase in ("pilot", "early"):
        pilot(solver, out, args.phase)
    else:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            if args.phase == "parents":
                list(pool.map(lambda k: parent(solver, out, k), PARENTS))
            elif args.phase == "ancestors":
                list(pool.map(lambda k: ancestors(solver, out, k), PARENTS))
            else:
                todo = [c for c in cases() if args.phase == "nodes" or
                        (c[1] == 33) == (args.phase == "heavy")]
                list(pool.map(lambda c: child(solver, out, c), todo))
