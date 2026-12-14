"""Retain the first screen. Charge extra work only on limited cells of selected lines."""
from collections import defaultdict
from pathlib import Path
import csv
import gzip
import statistics

HERE = Path(__file__).resolve().parent


def read(name, mode, rep):
    with gzip.open(HERE/name, "rt") as f:
        rows = [r for r in csv.DictReader(f) if r["rep"] == str(rep) and r["mode"] == str(mode)]
    data = {(r["key"], r["row"], r["col"]): r for r in rows}
    if len(data) != len(rows):
        raise ValueError("duplicate")
    return data


def test(fresh, rep):
    first = read("cells.csv.gz" if fresh else "screens.csv.gz", 0, rep)
    extra = read("cells.csv.gz" if fresh else "deeper.csv.gz", 2, rep)
    if first.keys() != extra.keys() or len(first) != (9828 if fresh else 600):
        raise ValueError("unmatched")
    lines = defaultdict(list)
    for pos, r in first.items():
        if fresh:
            # Each cell appears once in each family of alternative lines.
            for side in ("row", "col"):
                lines[pos[0], side, r[side]].append(pos)
        else:
            lines[pos[0]].append(pos)
    totals = {}
    for pct in (0, 10, 25, 50, 100):
        retry = remaining = cleared = 0
        secs = 0.
        for group in lines.values():
            m = int(first[group[0]]["m"])
            if len(group) != m:
                raise ValueError("incomplete line")
            secs += sum(float(first[k]["cpu"]) for k in group)
            misses = [k for k in group if first[k]["status"] == "limit"]
            left = len(misses)
            if 0 < left <= min(10, m*pct//100):
                retry += 1
                secs += sum(float(extra[k]["cpu"]) for k in misses)
                left = sum(extra[k]["status"] == "limit" for k in misses)
            remaining += left
            cleared += left == 0
        totals[pct] = (len(lines), retry, remaining, cleared, secs)
    return totals


def combined(mode, retry):
    with (HERE/"mixed.csv").open() as f:
        parents = [r for r in csv.DictReader(f) if r["mode"] == str(mode)]
    times = []
    counts = set()
    for rep in range(3):
        parents_in_rep = [r for r in parents if r["rep"] == str(rep)]
        if len(parents_in_rep) != 17:
            raise ValueError("missing parents")
        open_keys = {r["key"] for r in parents_in_rep if r["status"] == "limit"}
        cost = sum(float(r["cpu"]) for r in parents_in_rep)
        first = read("screens.csv.gz", 0, rep)
        extra = read("deeper.csv.gz", 2, rep)
        open_children = 0
        for key in open_keys:
            group = [k for k in first if k[0] == key]
            cost += sum(float(first[k]["cpu"]) for k in group)
            missing = [k for k in group if first[k]["status"] == "limit"]
            if retry and len(missing) <= min(10, len(group)//4):
                cost += sum(float(extra[k]["cpu"]) for k in missing)
                missing = [k for k in missing if extra[k]["status"] == "limit"]
            if any(first[k]["status"] == "solved" or extra[k]["status"] == "solved" for k in group):
                raise ValueError("need a witness policy")
            open_children += len(missing)
        counts.add((len(open_keys), open_children))
        times.append(cost)
    if len(counts) != 1:
        raise ValueError("inconsistent counts")
    return *counts.pop(), statistics.median(times)


if __name__ == "__main__":
    for fresh in (False, True):
        trials = [test(fresh, rep) for rep in range(1 if fresh else 3)]
        print("Earlier CP, all rows and columns" if fresh else "Archived branching lines")
        print("pct    lines   retried    limited   complete   CPU s")
        for pct, counts in trials[0].items():
            cpu = statistics.median(t[pct][-1] for t in trials)
            if any(t[pct][:-1] != counts[:-1] for t in trials):
                raise ValueError("inconsistent")
            print(f"{pct:3d} {counts[0]:8d} {counts[1]:9d} {counts[2]:10d} {counts[3]:10d} {cpu:7.3f}")

    print("Fixed-line simulation, screens only after unfinished parents")
    print("mode   retry   open parents   open children   CPU s")
    for mode in (0, 16):
        for retry in (False, True):
            parents, children, time = combined(mode, retry)
            print(f"{mode:4} {int(retry):7} {parents:14} {children:15} {time:7.3f}")
