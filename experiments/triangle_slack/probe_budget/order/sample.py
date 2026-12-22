"""Capture the instrumented direct search on stored live CP certificates."""
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tai", type=Path, help="twin captures with a24 and b24")
    p.add_argument("grid", type=Path, help="grid captures with c7, c9 and siblings")
    p.add_argument("bin", type=Path, help="directory containing measure and reverse")
    a = p.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["case", "step", "sha256", "status", "visits", "leaves", "f200", "r20", "r200"])
    for root, pattern in [(a.tai, "*/*/[1-9]*.bin"), (a.grid, "c*/[1-9]*.bin")]:
        for snap in sorted(root.glob(pattern)):
            case = str(snap.parent.relative_to(root))
            with snap.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            def search(exe, cap):
                cmd = [a.bin.resolve()/exe, snap, str(cap)]
                data = subprocess.check_output(cmd, text=True)
                *samples, last = csv.reader(data.splitlines())
                return last[:3], {int(r[1]): r[3] for r in samples}
            (status, visits, leaves), fwd = search("measure", 1000000)
            (_, rev_visits, _), rev = search("reverse", 200000)
            if int(rev_visits) != min(200000, int(visits)):
                raise ValueError(f"Order changed visit count on {snap}")
            out.writerow([case, snap.stem, digest, status, visits, leaves,
                          fwd.get(200000), rev.get(20000), rev.get(200000)])


if __name__ == "__main__":
    main()
