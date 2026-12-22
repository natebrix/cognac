"""Check the unique-cell trace and score each alternative line separately."""

from collections import defaultdict
import csv
import gzip
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[2]
M = 42
TRACE = HERE / "calls.csv.gz"


def read_trace(path):
    records = {"screen": {}, "retry": {}}
    with gzip.open(path, "rt") as file:
        for row in csv.DictReader(file):
            key = int(row["row"]), int(row["col"])
            group = records[row["kind"]]
            limit = {"screen": 20000, "retry": 500000}[row["kind"]]
            visits, leaves = int(row["nodes"]), int(row["leaves"])
            cpu = float(row["cpu"])
            if (key in group or row["status"] not in ("limit", "closed")
                    or not 0 <= leaves <= visits <= limit
                    or (row["status"] == "limit" and visits != limit)
                    or not math.isfinite(cpu) or cpu < 0):
                raise ValueError(row)
            group[key] = row
    if set(records["screen"]) != {(i, j) for i in range(M) for j in range(M)}:
        raise ValueError("incomplete screen matrix")
    if set(records["retry"]) != {k for k, r in records["screen"].items() if r["status"] == "limit"}:
        raise ValueError("expected one retry per first-pass limit")
    return records


def coordinates():
    with (LAB / "heldout/cases.csv").open() as file:
        case, = (r for r in csv.DictReader(file) if r["tag"] == "h50m42")
    fixed = [tuple(map(int, s.split(":"))) for s in (case["parent"] + ",25:48").split(",")]
    return [sorted(set(range(50)) - set(axis)) for axis in zip(*fixed)]


def check_line(records, labels):
    # The historical branching line uses the original QAP labels.
    with (LAB / "heldout/line.csv").open() as file:
        line, = (r["line"] for r in csv.DictReader(file)
                 if r["case"] == "h50m42" and r["fix"] == "25:48")
    with (HERE.parents[1] / "validation/calls.csv").open() as file:
        history = [r for r in csv.DictReader(file) if r["key"] == "h50m42.25-48"]
    if {r["original"] for r in history} != {line}:
        raise ValueError("archived line mismatch")
    if {r["kind"]: r["status"] for r in history if r["row"] == "-1"} != {
            "staged": "limit", "split": "closed"}:
        raise ValueError("parent outcomes changed")
    axis = "rc".index(line[0])
    local = labels[axis].index(int(line[1:]))
    ref = {(r["kind"], (int(r["row"]), int(r["col"]))): r
           for r in history if r["kind"] in records}
    for kind, group in records.items():
        for cell, trial in group.items():
            if cell[axis] == local:
                old = ref.pop((kind, cell))
                if any(trial[k] != old[k] for k in ("status", "nodes", "leaves")):
                    raise ValueError((trial, old))
    if ref:
        raise ValueError("missing archived calls")
    return line


def main(path):
    records = read_trace(path)
    if path.resolve() != TRACE:
        baseline = read_trace(TRACE)
        for kind, group in records.items():
            for cell, row in group.items():
                if any(row[k] != baseline[kind][cell][k] for k in ("status", "nodes", "leaves")):
                    raise ValueError((kind, cell, "rerun differs"))
    labels = coordinates()
    chosen = check_line(records, labels)
    retry = records["retry"]
    closed = {cell for cell, r in retry.items() if r["status"] == "closed"}

    def seconds(cells):
        return sum(float(retry[k]["cpu"]) for k in cells)

    lines = {}
    for axis, side in enumerate("rc"):
        for i, original in enumerate(labels[axis]):
            lines[f"{side}{original}"] = {k for k in retry if k[axis] == i}
    if len(lines) != 2*M or sum(map(len, lines.values())) != 2*len(retry):
        raise ValueError("inconsistent line counts")
    print(f"Unique cells {M*M}, first-pass CPU {sum(float(r['cpu']) for r in records['screen'].values()):.3f} s")
    print(f"Retries {len(retry)}, excluded {len(closed)}, limited {len(retry)-len(closed)}, CPU {seconds(retry):.3f} s")
    actual = lines[chosen]
    print(f"Archived {chosen} matched, retries {len(actual)}, excluded {len(actual & closed)}, CPU {seconds(actual):.3f} s")
    print(f"Complete lines after retry {sum(cells <= closed for cells in lines.values())} of {len(lines)}")

    print("\nLine alternatives grouped by first-pass limits, no absolute ceiling")
    print("Each retried cell occurs on one row and one column. CPU/excl is seconds per exclusion.")
    print("limits  min %  lines  retries  excluded  limited  CPU s  CPU/excl")
    by_count = defaultdict(list)
    for cells in lines.values():
        by_count[len(cells)].append(cells)
    for n, group in sorted(by_count.items()):
        calls = [key for cells in group for key in cells]
        saved = sum(key in closed for key in calls)
        cost = seconds(calls)
        ratio = f"{cost/saved:.3f}" if saved else "-"
        print(f"{n:6} {(100*n+M-1)//M:6} {len(group):6} {len(calls):8} {saved:9} "
              f"{len(calls)-saved:8} {cost:6.2f} {ratio:>9}")

    print("\nLines beyond 25% in original labels")
    print("line  retries  excluded  limited  visits  CPU s")
    wide = []
    for line, cells in lines.items():
        if 4*len(cells) > M:
            wide.extend(cells)
            count = len(cells & closed)
            visits = sum(int(retry[k]["nodes"]) for k in cells)
            print(f"{line:4} {len(cells):8} {count:9} {len(cells)-count:8} {visits:7} {seconds(cells):6.3f}")
    for title, group in (("Line appearances", wide), ("Distinct cells", set(wide))):
        print(f"{title} beyond 25% {len(group)}, excluded {sum(k in closed for k in group)}, "
              f"retry CPU {seconds(group):.3f} s")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else TRACE)
