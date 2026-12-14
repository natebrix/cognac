"""Replay identical compact or raw handover certificates on several search variants."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "warm"))
from collect import cases, rows, ROOT
from residual import prepare


def verify(case, fix, perm, value, row, col):
    mat = np.fromfile(ROOT / "qaplib" / (case["instance"] + ".dat"), dtype=np.int64, sep=" ")
    n = int(mat[0])
    a, b = mat[1:].reshape(2, n, n)
    assigned = dict(tuple(map(int, f.split(":"))) for f in (case["parent"] + "," + fix).split(","))
    free = [i for i in range(n) if i not in assigned]
    labels = [j for j in range(n) if j not in assigned.values()]
    q = list(map(int, perm.split(":")))
    if row >= 0 and q[row] != col:
        raise ValueError("Wrong forced assignment")
    assigned.update({i: labels[k] for i,k in zip(free, q)})
    p = [assigned[i] for i in range(n)]
    if sorted(p) != list(range(n)) or (a*b[np.ix_(p,p)]).sum() != value:
        raise ValueError("Invalid witness")


def trial(args, folder, case, fix, output):
    key = case["tag"] + "." + fix.replace(":", "-")
    if args.only and key not in args.only:
        return
    data = folder / (key + ".pool")
    if not Path(str(data) + (".residual" if args.raw else ".rc.gz")).exists():
        if args.only:
            raise ValueError(f"Missing data {data}")
        return
    buf, poly, m, goal, base, optimum, _, _ = prepare(folder, case["tag"], fix, False,
                                                      not args.raw, case)
    line = f"staged:{base}" if args.staged else "-"
    if args.all_cells:
        line = "all"
    if args.screen:
        history = case["parent"] + "," + fix
        line = args.line or rows(case["instance"])[history][9]
        axis = "rc".index(line[0])
        occupied = {int(pair.split(":")[axis]) for pair in history.split(",")}
        original = int(line[1:])
        if original in occupied or not 0 <= original < m + len(occupied):
            raise ValueError("Line unavailable")
        line = line[0] + str(original - sum(k < original for k in occupied))
    cmd = [args.binary, str(args.cap), str(args.repeat), str(args.tail), line,
           str(int(not args.raw)), str(poly), *args.modes]
    result = subprocess.check_output(cmd, input=buf).decode()
    group = []
    for rec in csv.reader(result.splitlines()):
        if rec[0] != "end":
            group.append(rec)
            continue
        if len(group) != (m*m if args.all_cells else m if args.screen else 1):
            raise ValueError("Wrong number of decisions")
        for rep, row, col, status, value, visits, leaves, cpu, perm, *earned in group:
            if len(earned) != int(args.staged):
                raise ValueError("Missing stage result")
            if status == "solved":
                verify(case, fix, perm, int(value), int(row), int(col))
            if optimum is not None and not (args.screen or args.all_cells) and status != "limit":
                if status != "solved" or int(value) != optimum:
                    raise ValueError("Lost reference solution")
            output.writerow([key, m, goal, round(goal-base, 4), args.cap, args.tail,
                             line, rec[1], rep, row, col, status, value, visits, leaves, cpu, *earned])
        group.clear()
        sys.stdout.flush()
    if group:
        raise ValueError("Truncated trial")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("--warm", type=Path)
    p.add_argument("--heldout", type=Path)
    p.add_argument("--raw", action="store_true")
    p.add_argument("--cap", type=int)
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--tail", type=int, default=10)
    kind = p.add_mutually_exclusive_group()
    kind.add_argument("--screen", action="store_true")
    kind.add_argument("--all-cells", action="store_true")
    kind.add_argument("--staged", action="store_true")
    p.add_argument("--modes", nargs="+", default=["0", "2", "3", "4"])
    p.add_argument("--only", nargs="+")
    p.add_argument("--line", help="one original rN or cN on a selected case")
    args = p.parse_args()
    if args.line:
        if not args.only or len(args.only) != 1 or args.staged or args.all_cells:
            p.error("use --line with exactly one --only case")
        args.screen = True
    if args.cap is None:
        args.cap = 20000 if args.screen or args.all_cells else 5000000
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("key m goal gap cap tail line mode rep row col status value nodes leaves cpu".split()
                 + (["bound"] if args.staged else []))
    for name in ("warm", "heldout"):
        family = HERE.parent / name
        path = getattr(args, name) or family / "data"
        for case in cases(family / "cases.csv").values():
            for fix in case["children"].split(","):
                trial(args, path, case, fix, out)


if __name__ == "__main__":
    main()
