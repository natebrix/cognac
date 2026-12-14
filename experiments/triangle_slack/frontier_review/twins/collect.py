"""Combine the four paired trials after checking that the instrumented reruns agree."""
import argparse
import csv
from pathlib import Path
from zipfile import ZipFile
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from replay import CASES, FIELDS, OLD, original, require


def check_paths(work):
    with ZipFile(OLD) as archive:
        for case in CASES:
            for col in (31,48):
                folder = work/case/str(col)
                record = archive.read(f"leaves/{case}/{col}/nodes").decode().split()
                node = (folder/"nodes").read_text().split()
                require(record[:-1] == node[:-1] and record[7] == "C", node)
                t = (folder/"rc").read_text().split()
                rc = dict(zip(t[::2],t[1::2],strict=True))
                expected = original(case,col)
                for key in expected:
                    if key != "pid" and "cpu" not in key:
                        require(expected[key] == rc[key], (folder,key,expected[key],rc[key]))


def main(work):
    check_paths(work)
    out = csv.DictWriter(sys.stdout, [*FIELDS,"sha256"], lineterminator="\n")
    out.writeheader()
    for step in (100,250,500,750,0):
        with (work/f"replay{step}.csv").open() as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            require(row["step"] == str(step), row)
            out.writerow(row)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work",type=Path)
    main(p.parse_args().work)
