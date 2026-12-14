"""Compare two selective retry policies on the A29/B29 or A24/B24 warm subtrees."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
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

BASE = ROOT / "infra/phase1/recipes/tai60b_retry.par"
CLOUD = ROOT / "infra/phase1/runs/tai60b-retry/nodes.txt.gz"


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


@dataclass(frozen=True)
class Policy:
    name: str
    pct: int
    cap: int = 0

    def path(self, work):
        return BASE if self.name == "baseline" else work/(self.name+".par")

    def recipe(self):
        if self.name == "baseline":
            return BASE.read_text()
        pct = "" if self.name == "quarter" else f"cut.rc_child_retry_pct = {self.pct}\n"
        return BASE.read_text().replace("[settings]\n",
            f"[settings]\n{pct}cut.rc_child_retry_cap = {self.cap}\n", 1)

    def limit(self, m):
        return min(self.cap or m, m*self.pct//100)


@dataclass(frozen=True)
class Study:
    col: int
    control: Policy
    treatment: Policy

    def cases(self):
        return {f"a{self.col}": f"44:58,43:45,1:{self.col}",
                f"b{self.col}": f"44:45,43:58,1:{self.col}"}

    def arms(self):
        return self.control, self.treatment


STUDIES = {29: Study(29, Policy("baseline", 25, 10), Policy("quarter", 25)),
           24: Study(24, Policy("p25", 25), Policy("p40", 40))}


def prepare(work, path, study):
    """Use exported children of the two depth-2 parents from the root replay."""
    folder = work/"inputs"
    (folder/"warm").mkdir(parents=True)
    for case, prefix in study.cases().items():
        parent = State(path/case[0]/"parent.state")
        rows = [(s, w) for s, w in parent.nodes if s.split()[6] == str(study.col)]
        require(len(rows) == 1, f"{case} requires an actual r1 child")
        parent.zero_stats()
        dest = folder/(case+".state")
        parent.write(str(dest), rows, link_dir=str(folder/"warm"))
        ordered, opt_path, sha, warm = validate(dest)
        require(ordered == prefix and not opt_path, case)
        print(case, sha, warm)


def solve(solver, folder, par, start, parent, data=DATA):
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
    cmd += ["-r", start, "-o", folder/"frontier.state", data]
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


def parents(work, case, study):
    prefix_in = study.cases()[case]
    info = {}
    policies = {}
    for spec in study.arms():
        arm = spec.name
        require(spec.path(work).read_text() == spec.recipe(), f"wrong {arm} recipe")
        folder = work/arm/case
        settings = [line.split() for line in (folder/"log").read_text().splitlines()
                    if line.startswith("setting ")]
        # Paths to per-process traces are different, as is the recipe hash.
        policy = {row[1]: " ".join(row[2:-2]) for row in settings
                  if row[-1] == "policy" and row[1] != "par.hash"}
        require(policy.pop("cut.rc_child_retry_cap") == str(spec.cap), arm)
        # The original A29/B29 build had the quarter hard-coded.
        require(policy.pop("cut.rc_child_retry_pct", "25" if study.col == 29 else None)
                == str(spec.pct), arm)
        require(policy["cut.rc_child_nodes"] == "20000" and
                policy["cut.rc_child_retry"] == "500000", arm)
        policies[arm] = policy
        state, row, rc = load(folder, prefix_in)
        require(row[7] == "B" and row[9] == "r22" and int(row[10]) == len(state.nodes), folder)
        require(rc["m"] == "57" and rc["children"] == "57" and
                not int(rc["child_solved"]) and not int(rc["retry_invalid"]), folder)
        children = {}
        for text, warm in state.nodes:
            tokens = text.split()
            require(tokens[1] == "4" and tokens[65:69] == ["44","43","1","22"], text)
            prefix = ",".join(i+":"+tokens[5+int(i)] for i in tokens[65:69])
            require(prefix.startswith(prefix_in+",22:") and prefix not in children, text)
            children[prefix] = text
        require(all(w is state.nodes[0][1] for _,w in state.nodes), folder)
        info[arm] = state, row, rc, children
    control, treatment = study.control.name, study.treatment.name
    require(policies[control] == policies[treatment], "unexpected policy difference")
    a, old, x, before = info[control]
    b, new, y, after = info[treatment]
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
    require(study.control.limit(57) < n <= study.treatment.limit(57) and int(x["retry_count"]) == 0 and
            int(x["child_limited"]) == n == int(y["retry_count"]) and
            int(y["retry_excluded"]) == n-len(after) and
            int(y["retry_limited"]) == int(y["child_limited"]) == len(after), case)
    return info


def child_folder(work, case, prefix):
    return work/"leaves"/case/prefix.split(":")[-1]


def leaves(work, solver, pool, study):
    # Every child in the archived full run was a leaf. Schedule the previously
    # slow ones first. Only the order uses old timings. Measure all costs anew.
    with gzip.open(CLOUD, "rt") as f:
        prior = {r[2]: float(r[-1]) for r in map(str.split, f)}
    tasks = []
    for case in study.cases():
        state, _, _, children = parents(work, case, study)[study.control.name]
        state.zero_stats()
        for prefix, node in zip(children, state.nodes, strict=True):
            folder = child_folder(work, case, prefix)
            if (folder/"frontier.state").exists():
                load(folder, prefix)
                continue
            source = folder.with_suffix(".state")
            state.write(str(source), [node])
            require(validate(source)[0] == prefix, prefix)
            tasks.append((prior.get(prefix, 0), folder, source))
    tasks.sort(reverse=True)
    list(pool.map(lambda t: solve(solver, t[1], study.control.path(work), t[2], False), tasks))


def summarize(work, study, csv_path=None):
    control, treatment = study.control.name, study.treatment.name
    records = []
    totals = {control: 0, treatment: 0}
    for case in study.cases():
        group = parents(work, case, study)
        retained = group[treatment][3]
        costs = {}
        for prefix in group[control][3]:
            state, row, rc = load(child_folder(work, case, prefix), prefix)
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
        for arm in totals:
            state, _, rc, children = group[arm]
            child_cpu = sum(costs[p] for p in children)
            total = state.times[0] + child_cpu
            totals[arm] += total
            print(f"{case} {arm:8}  parent {state.times[0]:8.2f}  retry {float(rc['retry_cpu']):6.2f}"
                  f"  visits {int(rc['retry_visits']):8}  kept {len(children):2}"
                  f"  child {child_cpu:8.2f}  total {total:8.2f}")
        removed = sum(costs[p] for p in costs if p not in retained)
        delta = group[treatment][0].times[0] - group[control][0].times[0]
        print(f"{case} removed {removed:.2f} s, parent change {delta:+.2f} s, saved {removed-delta:.2f} s")
    if csv_path:
        with csv_path.open("w") as f:
            out = csv.writer(f, lineterminator="\n")
            out.writerow(["case","fixes","outcome",f"kept_by_{treatment}","cpu_s"])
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
    parser.add_argument("--pair", type=int, choices=STUDIES, default=29,
                        help="29 compares ten vs uncapped at 25%%, 24 compares uncapped 25%% vs 40%%")
    args = parser.parse_args()
    study = STUDIES[args.pair]
    work, solver = args.work.resolve(), args.solver.resolve()
    if args.phase == "prepare":
        if not args.root_replay:
            parser.error("prepare needs --root-replay")
        return prepare(work, args.root_replay.resolve(), study)
    if args.phase == "summary":
        summarize(work, study, args.csv)
        if args.traces:
            with zipfile.ZipFile(args.traces, "x", compression=zipfile.ZIP_DEFLATED) as z:
                for spec in study.arms():
                    z.write(spec.path(work), spec.name+".par")
                for part in (study.control.name, study.treatment.name, "leaves"):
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
            tasks = []
            for spec in study.arms():
                par = spec.path(work)
                if par != BASE:
                    with par.open("x") as f:
                        f.write(spec.recipe())
                for case, prefix in study.cases().items():
                    start = work/"inputs"/(case+".state")
                    require(validate(start)[:2] == (prefix,False), case)
                    tasks.append((solver, work/spec.name/case, par, start, True))
            list(pool.map(lambda t: solve(*t), tasks))
        else:
            leaves(work, solver, pool, study)


if __name__ == "__main__":
    main()
