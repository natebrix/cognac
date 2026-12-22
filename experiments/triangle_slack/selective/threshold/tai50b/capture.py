"""Screen each tai50b assignment once, then retry all limited cells."""

import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
from run import LAB, cases, prepare


def main(binary, held):
    tag, fix = "h50m42", "25:48"
    case = cases(LAB / "heldout/cases.csv")[tag]
    path = held / "h50m42.25-48.pool.residual"
    manifest = (LAB / "stage_trials/dense.sha256").read_text().splitlines()
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
        if f"{digest}  {path.name}" not in manifest:
            raise ValueError("unexpected dense certificate")
    buf, poly, m, goal, base, *_ = prepare(held, tag, fix, False, False, case)
    if (m, goal) != (42, 458821518):
        raise ValueError("unexpected parent")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("kind row col status nodes leaves cpu".split())
    for row in range(m):
        header = f"{base} {poly} r{row}\n".encode()
        result = subprocess.check_output([binary, "--all-screens"], input=header + buf)
        # Setup is repeated to reuse the existing single-line driver. Time only the searches.
        for record in result.decode().splitlines()[1:]:
            kind, r, c, status, value, nodes, leaves, cpu, *perm = record.split()
            if int(r) != row or status not in ("closed", "limit") or int(value) or perm:
                raise ValueError(record)
            out.writerow([kind, r, c, status, nodes, leaves, cpu])
        sys.stdout.flush()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("held", type=Path)
    args = p.parse_args()
    main(args.binary.resolve(), args.held)
