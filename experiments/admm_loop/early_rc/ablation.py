"""Isolate the pair contribution on two warm tai60b children.

From the repository root, regenerate snapshots if needed, then replay them.

    d=experiments/admm_loop
    python3 -I "$d/adaptive/run.py" t60m23 t60m25 --early --arms 3 --out /tmp/ablate-input
    python3 -I "$d/early_rc/ablation.py" /tmp/ablate-input > /tmp/ablation.csv

Each row uses one capped CP solve and one integer GL reduction. Both searches
use the final target directly, with a fresh 100,000-visit budget and no
child screen. The second search zeros all pair costs. The scalar certificate
is offset + gl_ticks / 256. An outer reduced cost rules out an assignment
alone only if it strictly exceeds remaining_ticks = 256*(goal-1-offset)-gl_ticks.
A proof requires both a complete search and no completion below goal.
"""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REV = "bb7a5592"
CASES = [("t60m23", "39:1"), ("t60m25", "30:16")]
FIELDS = ("case child m it degree cutoff goal offset gl_ticks scalar remaining_ticks "
          "assignments ruled_out limit full_visits full_leaves full_complete full_proof "
          "outer_visits outer_leaves outer_complete outer_proof").split()


def build(work):
    src = subprocess.check_output(["git", "archive", REV, "latest", "experiments/admm_loop/adaptive",
                                   "infra/phase1/runs/tai60b-261205/nodes.txt.gz",
                                   "infra/phase1/recipes/tai60b.regions", "qaplib/tai60b.dat"],
                                  cwd=HERE.parents[2])
    subprocess.run(["tar", "-xf", "-"], cwd=work, input=src, check=True)
    latest = work / "latest"
    study = work / "experiments/admm_loop/adaptive"
    for name in ("nodes.h", "study.h", "replay.C"):
        shutil.copyfile(study / name, latest / name)
    for patch in (study / "study.patch", HERE / "ablation.patch"):
        subprocess.run(["git", "apply", "--no-index", "--ignore-space-change", patch], cwd=work, check=True)
    with (latest / "makefile").open("a") as f:
        f.write("\nreplay: $(OBJS) $(DNN_CORE) replay.o\n\t$(CPP) $(CFLAGS) $^ -o $@ $(LDLIBS) $(DNN_LAPACK)\n")
    subprocess.run(["make", "-s", "-j1", "replay", "PYTHON=" + sys.executable],
                   cwd=latest, stdout=sys.stderr, check=True)
    return study


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("snapshots", type=Path, help="directory produced by adaptive/run.py")
    args = parser.parse_args()
    snapshots = args.snapshots.resolve()
    for name, child in CASES:
        path = snapshots / f"{name}.{child}.bin"
        if not path.is_file():
            parser.error(f"missing {path}")
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    with tempfile.TemporaryDirectory(prefix="rc-ablation-") as tmp:
        work = Path(tmp).resolve()
        study = build(work)
        parent = runpy.run_path(str(study / "run.py"))["parent"]
        with (study / "cases.csv").open() as f:
            cases = {(c["name"], c["child"]): c for c in csv.DictReader(f)}
        with (study / "snapshots.csv").open() as f:
            hashes = {(c["case"], c["child"]): c["sha256"] for c in csv.DictReader(f)}
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(FIELDS)
        for name, child in CASES:
            snap = snapshots / f"{name}.{child}.bin"
            if hashlib.sha256(snap.read_bytes()).hexdigest() != hashes[name, child]:
                print(f"{snap} differs from the archived snapshot hash", file=sys.stderr)
            fixes = parent(cases[name, child]) + "," + child
            for cap in (10, 50):
                cmd = [work / "latest/replay", "tai60b", fixes, snap, "3", str(cap), "100000"]
                lines = subprocess.check_output(cmd, cwd=work, text=True).splitlines()
                row, = [line.split()[1].split(",") for line in lines if line.startswith("ablation ")]
                if len(row) + 2 != len(FIELDS) or row[:3] != [cases[name, child]["m"], str(cap), "3"]:
                    sys.exit(f"Unexpected ablation result for {name} {child} at {cap}")
                writer.writerow([name, child, *row])


if __name__ == "__main__":
    main()
