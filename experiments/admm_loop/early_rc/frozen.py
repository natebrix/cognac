"""Test RC on the multiplier of the last frozen iteration, before CP starts.

    python3 -I experiments/admm_loop/early_rc/frozen.py --out /tmp/frozen

The archived CSV supplies reference SHA-256 digests by default. To check
against a local BLAS build instead, add --adaptive DIR and --siblings DIR,
pointing at the original snapshots from adaptive/run.py and capture.py.
The live multiplier is unavailable in those files, so this regenerates the
parent and frozen solve. For each of the 18 children open at the original
handover we start from the same warm input with independent 10, 50, 110 and
300 iteration limits. sha256_300 validates the last snapshot against the
live CP study. The RC cutoff test is diagnostic and cannot prune the tree.

In frozen.csv, first is the running frozen bound and final_gl is a fresh
exact GL certificate at the exit multiplier with the spectral penalty.
fixed_gl includes the integer offset and entrywise rounding to 1/256.
The direct test seeds improve with floor(cutoff) to target the next integer.
Only a result above cutoff is a proof. The seed is never reported as a bound.
cpu_s covers recertification (cert_s) and all subsequent RC work (rc_s).
The regenerated parent and child solves are excluded from cpu_s.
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
ROOT = HERE.parents[2]
REVISION = "bb7a5592"
FIELDS = ("case child m cap published cutoff first final_gl fixed_gl limit visits leaves "
          "closed cert_s rc_s cpu_s sha256_300").split()


def build(work):
    archive = subprocess.check_output(["git", "archive", REVISION, "latest",
                                       "experiments/admm_loop/adaptive"], cwd=ROOT)
    subprocess.run(["tar", "-xf", "-"], cwd=work, input=archive, check=True)
    latest = work / "latest"
    for name in ("save.C", "nodes.h"):
        shutil.copyfile(work / "experiments/admm_loop/adaptive" / name, latest / name)
    subprocess.run(["git", "apply", "--no-index", HERE / "frozen.patch"], cwd=work, check=True)
    with (latest / "makefile").open("a") as f:
        f.write("\nsave: $(OBJS) $(DNN_CORE) save.o\n\t$(CPP) $(CFLAGS) $^ -o $@ $(LDLIBS) $(DNN_LAPACK)\n")
    subprocess.run(["make", "-s", "-j1", "save", "PYTHON=" + sys.executable],
                   cwd=latest, check=True)
    return latest / "save"


def groups():
    adaptive = HERE.parent / "adaptive"
    parent = runpy.run_path(str(adaptive / "run.py"))["parent"]
    with (adaptive / "cases.csv").open() as f:
        cases = {row["name"]: row for row in csv.DictReader(f)}
    yield "t60m23", parent(cases["t60m23"]), ["39:1"]
    yield "t60m25", parent(cases["t60m25"]), ["30:16", "30:7"]
    siblings = runpy.run_path(str(HERE / "capture.py"))["selected"]
    for name, history, children in sorted(siblings()):
        # m23 54:52 closed in the initial 300-iteration solve.
        live = [c for c in children if (name, c) != ("m23", "54:52")]
        yield name, history, live


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report(out, references, manifest):
    perm = [int(x)-1 for x in (ROOT / "QAPSOLN/tai60b.sln").read_text().split()[2:]]
    with (out / "frozen.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for name, history, children in groups():
            lines = (out / f"{name}.log").read_text().splitlines()
            probes = [dict(x.split("=", 1) for x in line.split()[1:])
                      for line in lines if line.startswith("probe ")]
            if [(p["child"], int(p["cap"])) for p in probes] != [
                (child, cap) for child in children for cap in (10, 50, 110, 300)
            ]:
                sys.exit(f"{name} frozen survivors changed, see {name}.log")
            for p in probes:
                child = p["child"]
                file = f"{name}.{child}.bin"
                sha = digest(out / file)
                if references:
                    reference = references[0] if name.startswith("t60") else references[1]
                    expected = digest(reference / file)
                else:
                    expected = manifest[name, child]
                if sha != expected:
                    sys.exit(f"Snapshot mismatch for {file}, check BLAS and reference files")
                pairs = (map(int, s.split(":")) for s in (history + "," + child).split(","))
                published = all(perm[i] == j for i, j in pairs)
                if published and int(p["closed"]):
                    sys.exit(f"RC excluded a published optimum at {file}")
                writer.writerow(dict(p, case=name, limit=100000, published=int(published), sha256_300=sha))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    parser.add_argument("--adaptive", type=Path)
    parser.add_argument("--siblings", type=Path)
    args = parser.parse_args()
    if bool(args.adaptive) != bool(args.siblings):
        parser.error("provide both reference directories or neither")
    references, manifest = None, {}
    if args.adaptive:
        references = (args.adaptive.resolve(), args.siblings.resolve())
    else:
        with (HERE / "frozen.csv").open() as f:
            manifest = {(r["case"], r["child"]): r["sha256_300"] for r in csv.DictReader(f)}
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    out = args.out.resolve()
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="frozen-rc-") as tmp:
        save = build(Path(tmp).resolve())
        for name, path, children in groups():
            cmd = [save, "tai60b", path, ",".join(children), out / name]
            with (out / f"{name}.log").open("x") as log:
                subprocess.run(cmd, cwd=ROOT, stdout=log, check=True)
            print(f"{name} regenerated {len(children)} children", flush=True)
    report(out, references, manifest)
    print(out / "frozen.csv")


if __name__ == "__main__":
    main()
