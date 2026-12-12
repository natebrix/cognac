"""Run isolated nug30 variants, all from the same revision and r4_rc20k recipe.

    python3 -I experiments/nug30_record/next/run.py base order norms both both norms order base
    python3 -I experiments/nug30_record/next/run.py both project project both
"""
import argparse
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "bench"))
from parallel import State

ORDER = HERE / "order.patch"
NORMS = HERE / "norms.patch"
PROJECTION = ROOT / "experiments/admm_loop/projection.patch"
VARIANTS = {
    "base": (),
    "order": (ORDER,),
    "norms": (NORMS,),
    "both": (ORDER, NORMS),
    "project": (ORDER, NORMS, PROJECTION),
}


def build(work, names, revision):
    # Use tracked sources only. Keep the user's solver, objects and checkout intact.
    archive = subprocess.check_output(["git", "archive", revision, "latest"])
    common = work / "base"
    common.mkdir()
    subprocess.run(["tar", "-xf", "-"], input=archive, cwd=common, check=True)
    # Reconstruct the R5 control before either change entered production.
    # Reject incompatible patch contexts before collecting timings.
    apply = ["git", "apply", "--no-index", "--ignore-space-change"]
    for patch in (PROJECTION, NORMS):
        if subprocess.run([*apply, "--check", patch], cwd=common, stderr=subprocess.DEVNULL).returncode:
            subprocess.run([*apply, "--reverse", patch], cwd=common, check=True)
    for name in dict.fromkeys(["base", *names]):
        target = work / name
        if name != "base":
            # Rebuild touched objects even on filesystems with coarse mtimes.
            rebuild = ["bnbdrv", "bnb.o", "dnn.o"]
            if PROJECTION in VARIANTS[name]:
                rebuild.append("dnncut.o")
            shutil.copytree(common, target, ignore=shutil.ignore_patterns(*rebuild))
        for patch in VARIANTS[name]:
            subprocess.run([*apply, patch], cwd=target, check=True)
        subprocess.run(["make", "-C", target / "latest", "-j4", "PYTHON=" + sys.executable],
                       stdout=subprocess.DEVNULL, check=True)


def run(work, name, out, jobs, revision):
    label = "r5_" + name + ("" if jobs == 8 else f"-j{jobs}")
    dest = out / label
    i = 1
    while dest.exists():
        i += 1
        dest = out / f"{label}-{i}"
    dest.mkdir(parents=True)
    print(time.strftime("%H:%M:%S"), dest.name, flush=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1", QAP_NODE_TRACE=str(dest / "nodes.txt"),
               QAP_DNN_TRACE=str(dest / "dnn.txt"))
    load = subprocess.check_output(["uptime"], text=True)
    (dest / "env.txt").write_text(f"{revision}\nub 6124\nvariant {name}\n{load}")
    job = work / dest.name
    recipe = HERE.parent / "par" / "r4_rc20k.par"
    cmd = [sys.executable, "-B", "bench/parallel.py", "qaplib/nug30.dat", "--jobs", str(jobs),
           "--solver", work / name / "latest/bnbdrv", "--ub", "6124", "--params", recipe,
           "--workdir", job, "--checkpoint", job / "final.state", "--checkpoint-every", "100000"]
    with (dest / "log.txt").open("w") as log, (dest / "err.txt").open("w") as err:
        subprocess.run(cmd, env=env, stdout=log, stderr=err, check=True)
    lines = (dest / "log.txt").read_text().splitlines()
    for line in lines:
        if line.lstrip().startswith(("DNN bound:", "cut phase:")):
            print(line, flush=True)
    print(next(line for line in lines if line.startswith("parallel:") and " workers," in line), flush=True)
    state = State(str(job / "final.state"))
    if state.obj != 6124 or state.nodes:
        sys.exit(f"{dest.name} finished at {state.obj} with {len(state.nodes)} nodes open")
    nodes = (dest / "nodes.txt").read_bytes()
    if not nodes or len(nodes.splitlines()) != state.counters[0]:
        sys.exit(f"{dest.name} trace count disagrees with the solver")
    with gzip.open(job / "nodes.gz", "wb") as compressed:
        compressed.write(nodes)
    subprocess.run([sys.executable, "-B", "tools/tree_check.py", job / "nodes.gz"], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("variants", nargs="+", choices=VARIANTS)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--out", type=Path, default=HERE.parent / "runs")
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    out = args.out.resolve()
    os.chdir(ROOT)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    with tempfile.TemporaryDirectory(prefix="nug30-") as tmp:
        work = Path(tmp).resolve()
        build(work, args.variants, revision)
        for name in args.variants:
            run(work, name, out, args.jobs, revision)


if __name__ == "__main__":
    main()
