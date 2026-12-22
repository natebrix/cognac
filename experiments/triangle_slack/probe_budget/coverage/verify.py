"""Supplement the original short c35 trace with independent cold fixed-node solves.

Without --rerun, verify the archived rows. With --rerun, produce the rows
again in a temporary directory. Neither mode changes the collected tree.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from hashlib import sha256
import json
from math import fsum
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from grid_screen import DATA, ROOT, OPT, check, load

PARENT = ("22:1", "28:41")
FOLDER = HERE / "observed"
LATEST = ROOT / "latest"
CUTOFF = Decimal("15810.05")


def missing():
    # load validates the objective on the actual transposed instance, each
    # ordered path, parent, branching line, and child count. Inspect its
    # complete list of shortages before applying any supplement.
    tree, _, _, short = load("live", FOLDER)
    check(short == {PARENT: (25, 24)} and tree[PARENT][9] == "c35", short)
    manifest = json.loads((FOLDER / "manifest.json").read_text())
    check(manifest["node_lines"] == len(tree) and manifest["dnn_lines"] == 38231
          and not any(manifest[k] for k in ("units_not_merged", "units_without_nodes", "dnn_missing")),
          manifest)
    # With symmetric integer A and B, off-diagonal terms occur in pairs.
    n, a, b, c = DATA
    check(n == 42 and not c and OPT == 15812, "instance")
    check(all(a[i][i] * b[j][j] % 2 == 0 and a[i][j] == a[j][i] and b[i][j] == b[j][i]
              for i in range(n) for j in range(n)), "even objective")
    possible = {f"{i}:35" for i in range(n) if i not in (22, 28)}
    present = {p[-1] for p in tree if p[:-1] == PARENT}
    check(len(present) == 24 and present <= possible, present)
    print("Original tree check fails at 22:1,28:41 (25 reported, 24 recorded).")
    print("Original nodes.txt.gz SHA256", sha256((FOLDER / "nodes.txt.gz").read_bytes()).hexdigest())
    return {",".join((*PARENT, pair)) for pair in possible - present}


def solve(fixes):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        out = root / "nodes"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
        env.update(QAP_NODE_TRACE=str(out), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                   VECLIB_MAXIMUM_THREADS="1")
        # Point -s at a deliberately absent file to disable all symmetry.
        run = subprocess.run([LATEST / "bnbdrv", "-s", root / "no-symmetry",
                              "-p", "../infra/phase1/recipes/sko42_probe2m.par",
                              "-u", str(OPT), "-F", fixes, "-o", root / "state",
                              "../qaplib/sko42t.dat"], cwd=LATEST, env=env,
                             check=True, capture_output=True, text=True)
        check("assuming no symmetry" in run.stdout, fixes)
        check((root / "state").read_text().endswith("nodes 0\nend\n"), fixes)
        row, = out.read_text().splitlines()
        return row


def verify(required, lines):
    seen = set()
    seconds = []
    for line in lines:
        row = line.split()
        check(len(row) == 12 and row[:2] == ["node", "3"], line)
        path = row[2]
        check(path in required and path not in seen, path)
        check(row[7] in ("D", "C") and row[8:11] == ["-"] * 3, line)
        check(Decimal(row[6]) == CUTOFF, line)
        value = Decimal(row[4 if row[7] == "D" else 5])
        check(value.is_finite() and value - Decimal("0.00005") > CUTOFF, line)
        seconds.append(float(row[11]))
        seen.add(path)
    check(seen == required, sorted(required - seen))
    print(f"All {len(required)} absent alternatives closed independently. All 40 rows covered.")
    print(f"Extra verification CPU {fsum(seconds):.2f} s, excluded from the measured solve.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rerun", action="store_true")
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    required = missing()
    if args.rerun:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            lines = list(pool.map(solve, sorted(required)))
    else:
        lines = (HERE / "cold.nodes").read_text().splitlines()
    for line in lines:
        print(line)
    verify(required, lines)
