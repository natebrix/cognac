"""Extract the CP best, unrounded GL and cutoff associated with each snapshot."""
import argparse
import csv
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent


def extract():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("tai", type=Path)
    p.add_argument("grid", type=Path)
    args = p.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["case", "step", "cutoff", "best", "gl"])
    with (HERE.parent / "order/samples.csv").open() as f:
        for row in csv.DictReader(f):
            case, step = row["case"], row["step"]
            folder = (args.tai if "/" in case else args.grid) / case
            trace = folder / ("dnn" if "/" in case else case + "-auto.dnn")
            (gl, best), = re.findall(fr" gl{step} ([0-9.]+) best{step} ([0-9.]+)", trace.read_text())
            with (folder / (step + ".bin")).open("rb") as snap:
                cutoff = struct.unpack("3q3d", snap.read(48))[-1]
            out.writerow([case, step, cutoff, best, gl])


if __name__ == "__main__":
    extract()
