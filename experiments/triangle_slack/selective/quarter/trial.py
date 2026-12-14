"""Compare the ten-child ceiling with the quarter-line test alone on A29 and B29."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import gzip
from pathlib import Path
import os
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from compare import DATA, ROOT, OPT, State, digest, validate

PREFIX = {"a29": "44:58,43:45,1:29", "b29": "44:45,43:58,1:29"}
ARMS = ("baseline", "quarter")
BASE = ROOT / "infra/phase1/recipes/tai60b_retry.par"
CLOUD = ROOT / "infra/phase1/runs/tai60b-retry/nodes.txt.gz"


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def recipe():
    return BASE.read_text().replace("[settings]", "[settings]\ncut.rc_child_retry_cap = 0", 1)


def prepare(work, path):
    """Use exported children of the two depth-2 parents from the root replay."""
    folder = work/"inputs"
    (folder/"warm").mkdir(parents=True)
    for case, prefix in PREFIX.items():
        parent = State(path/case[0]/"parent.state")
        rows = [(s, w) for s, w in parent.nodes if s.split()[6] == "29"]
        require(len(rows) == 1, f"{case} requires an actual r1 child")
        parent.zero_stats()
        dest = folder/(case+".state")
        parent.write(str(dest), rows, link_dir=str(folder/"warm"))
        ordered, opt_path, sha, warm = validate(dest)
        require(ordered == prefix and not opt_path, case)
        print(case, sha, warm)


def solve(solver, folder, par, start, parent):
    folder.mkdir(parents=True, exist_ok=False)
    (folder/"warm").mkdir()
    env = {k:v for k,v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_NODE_TRACE=str(folder/"nodes"), QAP_DNN_TRACE=str(folder/"dnn"),
               QAP_RC_TRACE=str(folder/"rc"), QAP_DNN_WARM_DIR=str(folder/"warm"))
    cmd = [solver, "-p", par]
    if parent:
        # The parent starts at a checkpoint from the older root-path recipe.
        cmd += ["--allow-settings-change", "-d", "3"]
    cmd += ["-r", start, "-o", folder/"frontier.state", DATA]
    with (folder/"log").open("x") as out:
        subprocess.run(cmd, cwd=ROOT/"latest", env=env, stdout=out, stderr=subprocess.STDOUT,
                       check=True)
    print(folder, (folder/"nodes").read_text().strip(), flush=True)


def load(folder, prefix):
    state = State(folder/"frontier.state")
    require(not state.found and state.obj == OPT+1 and state.counters[0] == 1, folder)
    row, = [line.split() for line in (folder/"nodes").read_text().splitlines()]
    require(row[2] == prefix and abs(state.times[0] - float(row[11])) < 1, folder)
    rc = {}
    if (folder/"rc").exists() and (folder/"rc").stat().st_size:
        tokens = (folder/"rc").read_text().split()
        rc = dict(zip(tokens[::2], tokens[1::2], strict=True))
        require(rc["fixes"] == prefix and not int(rc.get("child_invalid", 0)), folder)
    return state, row, rc


def parents(work, case):
    info = {}
    policies = {}
    for arm in ARMS:
        folder = work/arm/case
        settings = [line.split() for line in (folder/"log").read_text().splitlines()
                    if line.startswith("setting ")]
        # Paths to per-process traces are different, as is the recipe hash.
        policy = {row[1]: " ".join(row[2:-2]) for row in settings
                  if row[-1] == "policy" and row[1] != "par.hash"}
        require(policy.pop("cut.rc_child_retry_cap") == ("10" if arm == "baseline" else "0"), arm)
        require(policy["cut.rc_child_nodes"] == "20000" and
                policy["cut.rc_child_retry"] == "500000", arm)
        policies[arm] = policy
        state, row, rc = load(folder, PREFIX[case])
        require(row[7] == "B" and row[9] == "r22" and int(row[10]) == len(state.nodes), folder)
        require(rc["m"] == "57" and rc["children"] == "57" and
                not int(rc["child_solved"]) and not int(rc["retry_invalid"]), folder)
        children = {}
        for text, warm in state.nodes:
            tokens = text.split()
            require(tokens[1] == "4" and tokens[65:69] == ["44","43","1","22"], text)
            prefix = ",".join(i+":"+tokens[5+int(i)] for i in tokens[65:69])
            require(prefix.startswith(PREFIX[case]+",22:") and prefix not in children, text)
            children[prefix] = text
        require(all(w is state.nodes[0][1] for _,w in state.nodes), folder)
        info[arm] = state, row, rc, children
    require(policies["baseline"] == policies["quarter"], "unexpected policy difference")
    a, old, x, before = info["baseline"]
    b, new, y, after = info["quarter"]
    require(old[:10] == new[:10] and a.root_bound == b.root_bound, case)
    require(list(after) == [p for p in before if p in after] and
            all(before[p] == after[p] for p in after), "different child state or ordering")
    if after:
        u, v = a.nodes[0][1], b.nodes[0][1]
        require(u.text.rsplit(" @",1)[0] == v.text.rsplit(" @",1)[0] and
                digest(u.ref) == digest(v.ref), "warm data differ")
    for key in ("parent_nodes","parent_leaves","base","bound","scale","gl_loss","frozen_best"):
        require(x[key] == y[key], key)
    for key, extra in (("child_nodes","retry_visits"), ("child_leaves","retry_leaves")):
        require(int(y[key]) - int(y[extra]) == int(x[key]), key)
    n = len(before)
    require(10 < n <= 57//4 and int(x["retry_count"]) == 0 and
            int(x["child_limited"]) == n == int(y["retry_count"]) and
            int(y["retry_excluded"]) == n-len(after) and
            int(y["retry_limited"]) == int(y["child_limited"]) == len(after), case)
    return info


def child_folder(work, prefix):
    return work/"leaves"/("a29" if prefix.startswith("44:58,") else "b29")/prefix.split(":")[-1]


def leaves(work, solver, pool):
    # Every child in the archived full run was a leaf. Schedule the previously
    # slow ones first. Only the order uses old timings. Measure all costs anew.
    with gzip.open(CLOUD, "rt") as f:
        prior = {r[2]: float(r[-1]) for r in map(str.split, f)}
    tasks = []
    for case in PREFIX:
        state, _, _, children = parents(work, case)["baseline"]
        state.zero_stats()
        for prefix, node in zip(children, state.nodes, strict=True):
            folder = child_folder(work, prefix)
            if (folder/"frontier.state").exists():
                load(folder, prefix)
                continue
            source = folder.with_suffix(".state")
            state.write(str(source), [node])
            require(validate(source)[0] == prefix, prefix)
            tasks.append((prior.get(prefix, 0), folder, source))
    tasks.sort(reverse=True)
    list(pool.map(lambda t: solve(solver, t[1], BASE, t[2], False), tasks))


def summarize(work, csv_path=None):
    require((work/"quarter.par").read_text() == recipe(), "wrong quarter recipe")
    records = []
    totals = {arm: 0 for arm in ARMS}
    for case in PREFIX:
        group = parents(work, case)
        retained = group["quarter"][3]
        costs = {}
        for prefix in group["baseline"][3]:
            state, row, rc = load(child_folder(work, prefix), prefix)
            # No child can reach another branching decision. Hence the
            # retry ceiling cannot affect any shared child below the parent.
            require(not state.nodes and row[7] in ("C", "D") and
                    int(rc.get("children",0)) == 0, f"not a terminal child: {prefix}")
            costs[prefix] = state.times[0]
            records.append([case, prefix, row[7], int(prefix in retained), f"{state.times[0]:.6f}"])
        print(case, "child assignment, outcome, kept after retry, solver seconds")
        for c, prefix, fate, kept, cpu in records:
            if c == case:
                print(f"  {prefix.split(',')[-1]:5} {fate} {kept} {float(cpu):9.3f}")
        for arm in ARMS:
            state, _, rc, children = group[arm]
            child_cpu = sum(costs[p] for p in children)
            total = state.times[0] + child_cpu
            totals[arm] += total
            print(f"{case} {arm:8}  parent {state.times[0]:8.2f}  retry {float(rc['retry_cpu']):6.2f}"
                  f"  visits {int(rc['retry_visits']):8}  kept {len(children):2}"
                  f"  child {child_cpu:8.2f}  total {total:8.2f}")
        removed = sum(costs[p] for p in costs if p not in retained)
        delta = group["quarter"][0].times[0] - group["baseline"][0].times[0]
        print(f"{case} removed {removed:.2f} s, parent change {delta:+.2f} s, saved {removed-delta:.2f} s")
    if csv_path:
        with csv_path.open("w") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(["case","fixes","outcome","kept_by_quarter","cpu_s"])
            out.writerows(records)
    a,b = totals.values()
    print(f"Paired CPU seconds with shared leaves charged identically  {a:.2f} -> {b:.2f} ({b/a-1:+.2%})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", choices=["prepare", "parents", "leaves", "summary"])
    parser.add_argument("--root-replay", type=Path)
    parser.add_argument("--solver", type=Path, default=ROOT/"latest/bnbdrv")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--traces", type=Path)
    args = parser.parse_args()
    work, solver = args.work.resolve(), args.solver.resolve()
    if args.phase == "prepare":
        if not args.root_replay:
            parser.error("prepare needs --root-replay")
        return prepare(work, args.root_replay.resolve())
    if args.phase == "summary":
        summarize(work, args.csv)
        if args.traces:
            with zipfile.ZipFile(args.traces, "x", compression=zipfile.ZIP_DEFLATED) as z:
                z.write(BASE, "baseline.par")
                z.write(work/"quarter.par", "quarter.par")
                for part in (*ARMS,"leaves"):
                    for f in sorted((work/part).rglob("*")):
                        if f.name in ("rc","nodes","dnn"):
                            z.write(f, f.relative_to(work))
                        elif f.name == "frontier.state":
                            # Record exact CPU from the state file. Do not archive the warm matrices.
                            lines = f.read_text().splitlines()
                            stats = [s for s in lines if s.startswith(("counters ", "times ", "nodes "))]
                            z.writestr(str(f.parent.relative_to(work)/"stats"), "\n".join(stats)+"\n")
        return
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        if args.phase == "parents":
            with (work/"quarter.par").open("x") as f:
                f.write(recipe())
            tasks = []
            for arm in ARMS:
                for case, prefix in PREFIX.items():
                    start = work/"inputs"/(case+".state")
                    require(validate(start)[:2] == (prefix,False), case)
                    par = BASE if arm == "baseline" else work/"quarter.par"
                    tasks.append((solver, work/arm/case, par, start, True))
            list(pool.map(lambda t: solve(*t), tasks))
        else:
            require((work/"quarter.par").read_text() == recipe(), "wrong quarter recipe")
            leaves(work, solver, pool)


if __name__ == "__main__":
    main()
