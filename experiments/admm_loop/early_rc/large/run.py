"""Generate tai60b frontiers and compare the frozen solve on every retained child."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from frontier import ROOT, split

REV = "bbe3bce3"
RECIPE = "../infra/phase1/recipes/tai60b_rc.par"
DATA = "../qaplib/tai60b.dat"
PATHS = dict(s.split() for s in (HERE / "parents.txt").read_text().splitlines())
GROUPS = [*PATHS, "49"]
ENV = {k: v for k, v in os.environ.items()
       if not k.startswith("QAP_") and k not in ("PAIRED_FROZEN", "TEST_FROZEN_EXIT")}
ENV.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")


def build(out, variant="build"):
    work = out / variant
    work.mkdir()
    archive = subprocess.check_output(["git", "archive", REV, "latest"], cwd=ROOT)
    subprocess.run(["tar", "-xf", "-"], cwd=work, input=archive, check=True)
    cmd = ["make", "-s", "-C", work / "latest", "bnb", "PYTHON=" + sys.executable]
    patches = ["observe.patch"]
    if variant != "build":
        patches.append(variant + ".patch")
    else:
        subprocess.run(cmd, check=True)
        (work / "latest/bnbdrv").rename(work / "parent")
    for patch in patches:
        subprocess.run(["git", "apply", "--no-index", "--ignore-space-change", HERE / patch],
                       cwd=work, check=True)
    subprocess.run(cmd, check=True)


def parent_path(out, name):
    if name == "49":
        # Follow the optimum through the branch actually selected at m=51.
        control, = [c for c in split(out, "50", PATHS["50"], write_states=False) if c["control"]]
        return PATHS["50"] + "," + control["child"]
    return PATHS[name]


def solve(out, tag, path, checkpoint=None, stop=False):
    base = out / tag
    env = dict(ENV, QAP_DNN_WARM_DIR=str(out / "warm"), QAP_DNN_TRACE_HIST="1",
               QAP_NODE_TRACE=f"{base}.nodes", QAP_DNN_TRACE=f"{base}.dnn", QAP_RC_TRACE=f"{base}.rc")
    start = ["-r", checkpoint] if checkpoint else ["-u", "608215055", "-F", path]
    binary = out / "build/parent"
    if stop:
        binary = out / "stop/latest/bnbdrv"
        env["TEST_FROZEN_EXIT"] = "1"
    cmd = [binary, "-p", RECIPE, *start,
           "-d", str(len(path.split(","))), "-o", f"{base}.state", DATA]
    print(f"Starting {tag}", flush=True)
    with (out / f"{tag}.log").open("x") as log:
        subprocess.run(cmd, cwd=ROOT / "latest", env=env, stdout=log, stderr=subprocess.STDOUT, check=True)


def parent(out, name):
    path = parent_path(out, name)
    start = out / f"50.{path.split(',')[-1]}.state" if name == "49" else None
    solve(out, "p"+name, path, start)
    return frontier(out, name)


def frontier(out, name, write_states=True):
    path = parent_path(out, name)
    lines = (out / f"p{name}.nodes").read_text().splitlines()
    if len(lines) != 1 or lines[0].split()[2] != path:
        raise ValueError(f"{name} expected one forced parent")
    row = lines[0].split()
    if row[7] != "B" or not int(row[10]):
        if name != "46b":
            raise ValueError(f"{name} parent lost the published solution")
        print(f"{name} parent closed, no children", flush=True)
        return []
    children = split(out, name, path, write_states)
    if len(children) != int(row[10]) or children[0]["line"] != row[9]:
        raise ValueError(f"{name} inconsistent frontier and node trace")
    for i, c in enumerate(children):
        c["order"] = i % 2
    print(f"{name} {row[9]} has {len(children)} survivors", flush=True)
    # Run known controls and previously expensive children first. Keep
    # all children, including those without a historical counterpart.
    return sorted(children, key=lambda c: (-c["control"], -float(c["hist_s"]) if c["hist_s"] != "-" else 0))


def child(out, c, detail=False):
    tag = f"{c['group']}.{c['child']}"
    binary = out / ("detail" if detail else "build") / "latest/bnbdrv"
    cmd = [binary, "-p", RECIPE, "-r", out / f"{tag}.state", "-d", str(60-int(c["m"])), DATA]
    if detail:
        tag = "detail." + tag
    with (out / f"{tag}.log").open("x") as log:
        subprocess.run(cmd, cwd=ROOT / "latest", env=dict(ENV, PAIRED_FROZEN=str(c["order"])),
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    lines = (out / f"{tag}.log").read_text().splitlines()
    if "paired identical" not in lines:
        raise ValueError(f"{tag} did not reach the paired frozen solve")
    if int(c["control"]) and any("proof=1" in line for line in lines if line.startswith("probe ")):
        raise ValueError(f"{tag} would exclude the published solution")
    print(f"Matched {tag}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory for binaries, checkpoints and traces")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--groups", nargs="+", choices=GROUPS, default=GROUPS)
    args = parser.parse_args()
    if "49" in args.groups and "50" not in args.groups:
        parser.error("group 49 needs group 50 for its parent checkpoint")
    if len(args.groups) != len(set(args.groups)) or args.jobs < 1:
        parser.error("choose distinct groups and at least one worker")
    out = args.out.resolve()
    out.mkdir(parents=True)
    (out / "warm").mkdir()
    build(out)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        parents = {pool.submit(parent, out, name): name for name in args.groups if name != "49"}
        trials = []
        warm = None
        for f in as_completed(parents):
            children = f.result()
            if parents[f] == "50" and "49" in args.groups:
                warm = pool.submit(parent, out, "49")
            trials.extend(pool.submit(child, out, c) for c in children)
        if warm is not None:
            trials.extend(pool.submit(child, out, c) for c in warm.result())
        for f in as_completed(trials):
            f.result()
    from report import report
    report(out, args.groups)


if __name__ == "__main__":
    main()
