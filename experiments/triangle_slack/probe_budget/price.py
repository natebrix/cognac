"""Price every step-250 walk from the seven warm grid siblings, in both orders."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from budget import ratio


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("binary", type=Path)
    a = p.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["case", "arm", "cap", "visits", "proved", "cpu_s"])
    for path in sorted(a.work.glob("c*/250.bin")):
        name = path.parent.name
        loc = a.work / (name + "-auto.rc")
        if not loc.exists():
            loc = path.parent/loc.name
        t = loc.read_text().split()
        r = dict(zip(t[::2], t[1::2], strict=True))
        cutoff = float(r["frozen_cutoff"])
        cap = ratio(200000, 1000000, cutoff-float(r["gl100"]), cutoff-float(r["gl250"]))
        limits = [200000, cap, 1000000]
        arms = ["base", "ratio", "flat1m"]
        cmd = [a.binary.resolve(), path, *map(str, limits+limits[::-1])]
        rows = subprocess.check_output(cmd, text=True)
        for arm, row in zip(arms+arms[::-1], csv.reader(rows.splitlines()), strict=True):
            out.writerow([name, arm, *row])


if __name__ == "__main__":
    main()
