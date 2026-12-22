"""Test forced LAP reuse across all pairs on the 18 smaller CP endpoints."""
from collections import Counter
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import verify


def main(binary, data, deeper, detail=None):
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("key m mode rep closed solved limited gained lost nodes leaves cpu".split())
    if detail:
        cells = csv.writer(detail, lineterminator="\n")
        cells.writerow("key m mode rep row col status value nodes leaves cpu".split())
    for r in csv.DictReader((data/"meta.csv").open()):
        m = int(r["m"])
        if m > 30:
            continue
        key = r["key"]
        path = data/(key+".bin")
        with path.open("rb") as src:
            if hashlib.file_digest(src, "sha256").hexdigest() != r["certificate_sha256"]:
                raise ValueError("Wrong input")
        with path.open("rb") as src:
            options = ["500000", "1", "10", "all", "2", "0", "2"] if deeper else [
                "20000", "3", "10", "all", "2", "0", "0", "1", "2"]
            result = subprocess.check_output([binary, *options], stdin=src)
            if deeper:
                src.seek(0)
                result = subprocess.check_output([binary, "20000", "1", "10", "all", "2", "0", "0"],
                                                 stdin=src) + result
        recorded = {}
        raw = iter(csv.reader(result.decode().splitlines()))
        for a in range(2 if deeper else 9):
            expected_mode = ("0", "2")[a] if deeper else None
            counts = Counter()
            decisions = {}
            nodes = leaves = 0
            cpu = 0.
            for _ in range(m*m):
                rep, row, col, status, val, visits, nleaf, sec, perm = next(raw)
                if detail:
                    cells.writerow([key, m, expected_mode, rep, row, col,
                                    status, val, visits, nleaf, sec])
                counts[status] += 1
                nodes += int(visits)
                leaves += int(nleaf)
                cpu += float(sec)
                decisions[row,col] = (status, val)
                if status == "solved":
                    prefix, fix = r["fixes"].rsplit(",",1)
                    verify(dict(instance=r["instance"], parent=prefix),fix,perm,int(val),int(row),int(col))
            end, mode = next(raw)
            if end != "end" or (deeper and mode != expected_mode):
                raise ValueError("Mismatched search mode")
            if len(decisions)!=m*m or recorded.setdefault(mode,decisions) != decisions:
                raise ValueError("Mismatch within mode")
            base = recorded["0"]
            for pos, decision in decisions.items():
                if decision[0] != "limit" and base[pos][0] != "limit" and decision != base[pos]:
                    raise ValueError("Disagreement on a completed search")
            gained = sum(k[0]=="limit" and decisions[p][0]!="limit" for p,k in base.items())
            lost = sum(k[0]!="limit" and decisions[p][0]=="limit" for p,k in base.items())
            out.writerow([key,m,mode,rep,counts["closed"],counts["solved"],counts["limit"],
                          gained,lost,nodes,leaves,round(cpu,6)])
        sys.stdout.flush()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("--deeper", action="store_true", help="compare a 500k mode 2 walk to 20k mode 0")
    p.add_argument("--detail", type=Path, help="per-cell output for the deeper comparison")
    args = p.parse_args()
    if args.detail:
        if not args.deeper:
            p.error("--detail requires --deeper")
        with args.detail.open("x") as f:
            main(args.binary, args.data, True, f)
    else:
        main(args.binary, args.data, args.deeper)
