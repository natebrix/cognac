"""Rebuild one parent and its selected children in a fresh output location."""

import argparse
import csv
import gzip
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HISTORY = {"tai50b": "tai50b-261211-cp", "tai60b": "tai60b-261205"}


def cases(manifest=HERE / "cases.csv"):
    with manifest.open() as file:
        return {c["tag"]: c for c in csv.DictReader(file)}


def rows(name):
    path = ROOT / "infra/phase1/runs" / HISTORY[name] / "nodes.txt.gz"
    with gzip.open(path, "rt") as file:
        return {
            r[2]: r for line in file if line.startswith("node ") for r in [line.split()]
        }


def collect(probe, data, tag, case=None):
    if case is None:
        case = cases()[tag]
    name, parent, children = (case[k] for k in ("instance", "parent", "children"))
    hist = rows(name)
    kids = [hist[parent + "," + x] for x in children.split(",")]
    cutoff = kids[0][6]
    assert all(r[7] == "B" and r[6] == cutoff and r[5] != "-" for r in kids)
    data.mkdir(exist_ok=True, parents=True)
    env = dict(
        os.environ,
        DUMP_RESIDUAL="1",
        OPENBLAS_NUM_THREADS="1",
        PREFIX=str(data.resolve() / tag),
        REGIONS=str(ROOT / "infra/phase1/recipes" / (name + ".regions")),
    )
    opts = "-Q b -Wr 32 -i 300 -J 300 -s 0 -H 0 -l 1 -B .21 -G 1 -g 1 -d 3 -L 2 -r 120 -k 10 -T 1"
    cmd = [
        str(probe.resolve()),
        *opts.split(),
        "-x",
        parent,
        "-K",
        children,
        "-c",
        cutoff,
        str(ROOT / "qaplib" / (name + ".dat")),
    ]
    with (data / (tag + ".log")).open("x") as out:
        subprocess.run(cmd, env=env, stdout=out, check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("probe", type=Path)
    ap.add_argument("data", type=Path)
    ap.add_argument("tag", choices=cases())
    collect(**vars(ap.parse_args()))
