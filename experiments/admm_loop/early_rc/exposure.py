"""Measure where CP time went in a collected run, before choosing a probe size limit."""
import argparse
from pathlib import Path


def report(run, n):
    text = (run / "results.txt").read_text()
    table = text.split("Cut phase by level:", 1)[1].strip().split("\n\n")[0]
    rows = []
    for line in table.splitlines()[1:]:
        depth, nodes, _, seconds = line.split()
        rows.append((n-int(depth), int(nodes), float(seconds)))
    if not rows or min(r[0] for r in rows) < 0:
        raise ValueError("Check the instance size and cut-phase table")
    total = sum(t for _, _, t in rows)
    print(f"{run.name}   CP nodes    CPU h     % of CP")
    low = 1
    for high in sorted({n, *(i for i in (30, 40, 45, 50, 55) if i < n)}):
        group = [r for r in rows if low <= r[0] <= high]
        nodes = sum(r[1] for r in group)
        cpu = sum(r[2] for r in group)
        print(f"{low:2d}-{high:2d} free {nodes:10d} {cpu/3600:9.2f} {100*cpu/total if total else 0:10.2f}")
        low = high + 1


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run", type=Path)
    p.add_argument("--n", type=int, default=60, help="original problem size (60 for tai60b)")
    args = p.parse_args()
    report(args.run, args.n)
