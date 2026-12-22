"""Locate hard child screens in the older solve logs. No projected savings."""
import csv
import gzip
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"warm"))
from collect import cases, rows


def load(name):
    with gzip.open(HERE/name, "rt") as f:
        return {(r["key"], r["row"], r["col"], r["mode"]): r for r in csv.DictReader(f)
                if r["rep"] == "0"}


def main():
    tags = {**cases(), **cases(HERE.parent/"heldout/cases.csv")}
    past = {name: rows(name) for name in ("tai50b", "tai60b")}
    short = load("screens.csv.gz")
    long = load("long.csv.gz")
    print("Key            fix    nodes   old CPU    20k 0126    1M 0126")
    for (key, row, col, mode), result in short.items():
        if mode != "0" or result["status"] != "limit":
            continue
        tag, fix = key.split(".")
        case = tags[tag]
        inst = case["instance"]
        prefix = case["parent"] + "," + fix.replace("-", ":")
        target = []
        for axis, local in enumerate((row, col)):
            used = {int(p.split(":")[axis]) for p in prefix.split(",")}
            free = sorted(set(range(int(inst[3:5]))) - used)
            target.append(str(free[int(local)]))
        pair = ":".join(target)
        child = prefix + "," + pair
        records = [r for p, r in past[inst].items() if p == child or p.startswith(child+",")]
        cpu = sum(float(r[11]) for r in records)
        def outcomes(data):
            return "".join({"closed":"C", "limit":"-", "solved":"S"}[
                data[key, row, col, k]["status"]] for k in "0126")
        print(f"{key:14} {pair:6} {len(records):5} {cpu:9.2f}        {outcomes(short)}       {outcomes(long)}")
    for key, r in long.items():
        prev = short[key]
        if prev["status"] != "limit" and any(prev[k] != r[k] for k in ("status", "value", "nodes", "leaves")):
            raise ValueError(key)


if __name__ == "__main__":
    main()
