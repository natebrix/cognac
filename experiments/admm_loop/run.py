"""Compare fixed ADMM work at QAPLIB roots. All binaries are temporary."""
import argparse
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
# First and CP budgets, cutoff, regions, side, sweeps, separation period.
CASES = {
    "nug30": (140, 120, 6122.05, "5:6", 1, 3, 50),
    "sko42": (70, 60, 15810.05, "6:7", 1, 3, 30),
    "tai50b": (50, 40, 458821516.05, "infra/phase1/recipes/tai50b.regions", 0, 1, 20),
    "tai60b": (35, 25, 608215054.05, "infra/phase1/recipes/tai60b.regions", 0, 1, 20),
}
VARIANTS = {"prod": (), "project": ("projection",), "storage": ("storage",),
            "both": ("storage", "projection")}
TARGET = """
loopprobe: $(OBJS) $(DNN_CORE) probe.o
	$(CPP) $(CFLAGS) $(OBJS) $(DNN_CORE) probe.o -o $@ $(LDLIBS) $(DNN_LAPACK)
"""
# These fields have to match between builds on the same host and BLAS.
STATE = ("it", "lb", "primal", "Y", "Z", "rounds", "active", "pool", "offset", "rc",
         "nproj", "npass", "nref", "steps", "mean_kb", "mean_neg")
TIMES = ("cpu", "forward", "eig", "expand", "yz", "project", "certify", "rc_cpu",
         "refresh", "filter", "multiply", "cheb", "qr", "rrform", "rreig", "rotate",
         "syrk", "mirror", "pstep", "hpass")


def build(work, revision, variants):
    archive = subprocess.check_output(["git", "archive", revision, "latest"])
    base = work / "prod"
    base.mkdir()
    subprocess.run(["tar", "-xf", "-"], input=archive, cwd=base, check=True)
    # Keep the historical prod/storage controls even after promotion. Only
    # change the archive, and fail if neither patch direction applies.
    apply = ["git", "apply", "--no-index", "--ignore-space-change"]
    projection = HERE / "projection.patch"
    if subprocess.run([*apply, "--check", projection], cwd=base, stderr=subprocess.DEVNULL).returncode:
        subprocess.run([*apply, "--reverse", projection], cwd=base, check=True)
    shutil.copyfile(HERE / "probe.C", base / "latest/probe.C")
    with (base / "latest/makefile").open("a") as f:
        f.write(TARGET)
    for variant in dict.fromkeys(["prod", *variants]):
        target = work / variant
        if variant != "prod":
            shutil.copytree(base, target, ignore=shutil.ignore_patterns("loopprobe", "dnn.o", "dnncut.o"))
        # Copies of prod already contain the profiling statements.
        for patch in (("profile",) if variant == "prod" else VARIANTS[variant]):
            subprocess.run([*apply, HERE / (patch + ".patch")], cwd=target, check=True)
        subprocess.run(["make", "-s", "-j3", "loopprobe", "PYTHON=" + sys.executable],
                       cwd=target / "latest", check=True)


def probe(binary, case, degree):
    cmd = [binary, f"qaplib/{case}.dat", *map(str, CASES[case])]
    if degree:
        cmd.append(str(degree))
    run = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
    if run.returncode:
        sys.exit(f"{case} did not finish the fixed budgets and certificate\n{run.stdout}")
    rows = {"plain": {}, "cut": {}}
    for line in run.stdout.splitlines():
        tag, *fields = line.split() or [""]
        if tag not in ("plain", "cut", "profile", "spectral", "projection"):
            continue
        values = dict(field.split("=", 1) for field in fields)
        phase = values.pop("phase", "cut" if tag == "projection" else tag)
        rows[phase].update(values)
    if int(rows["cut"]["rounds"]) < 2 or int(rows["cut"]["active"]) < 1:
        sys.exit(f"{case} did not exercise separation and active cuts")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instances", nargs="+", choices=CASES)
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=["prod", "project"])
    parser.add_argument("--cut-degree", type=int, choices=[2, 3],
                        help="override the Chebyshev degree for CP only, for all variants")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if "prod" not in args.variants:
        parser.error("include prod as the control in --variants")
    out = args.out.resolve()
    os.chdir(ROOT)
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    with out.open("x", newline="") as f, tempfile.TemporaryDirectory(prefix="admm-") as tmp:
        work = Path(tmp).resolve()
        build(work, rev, args.variants)
        writer = csv.DictWriter(f, lineterminator="\n", fieldnames=[
            "revision", "instance", "run", "variant", "phase", "degree", *STATE, *TIMES])
        writer.writeheader()
        for case in args.instances:
            reference = {}
            for i, name in enumerate(args.variants, 1):
                rows = probe(work / name / "latest/loopprobe", case, args.cut_degree)
                for phase, row in rows.items():
                    expected = reference.setdefault(phase, row)
                    diff = [key for key in STATE if expected.get(key) != row.get(key)]
                    if diff:
                        sys.exit(f"{case} {name} {phase} differs in {diff}")
                    degree = 2 if case == "nug30" else 3
                    if phase == "cut" and args.cut_degree:
                        degree = args.cut_degree
                    writer.writerow(dict(revision=rev, instance=case, run=i, variant=name,
                                         phase=phase, degree=degree, **row))
                f.flush()
                p, c = rows["plain"], rows["cut"]
                print(f"{case} {name}   plain {p['cpu']}   cut {c['cpu']}   projection {c['project']}   "
                      f"cut lb {c['lb']}", flush=True)


if __name__ == "__main__":
    main()
