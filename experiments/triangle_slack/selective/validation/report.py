"""Match all recorded calls and compare the four fixed-line policies."""
from collections import Counter
from pathlib import Path
import csv
import gzip
import sys

HERE = Path(__file__).resolve().parent
JOINT = HERE.parents[1] / "joint"


def load(name, mode):
    opener = gzip.open if name.endswith(".gz") else open
    with opener(JOINT / name, "rt") as f:
        return {(r["key"], r["row"], r["col"]): r for r in csv.DictReader(f)
                if r["mode"] == str(mode) and r["rep"] == "0"}


def report(path):
    old = {"staged": load("mixed.csv", 0), "split": load("mixed.csv", 16),
           "screen": load("screens.csv.gz", 0), "retry": load("deeper.csv.gz", 2)}
    screened = Counter(k for (k, r, c), rec in old["screen"].items() if rec["status"] == "limit")
    old["retry"] = {cell: rec for cell, rec in old["retry"].items()
                    if old["screen"][cell]["status"] == "limit"
                    and screened[cell[0]] <= min(10, int(rec["m"])//4)}
    with path.open() as f:
        calls = list(csv.DictReader(f))
    for rec in calls:
        kind = rec["kind"]
        ref = old[kind].pop((rec["key"], rec["row"], rec["col"]))
        for field in ("m", "goal", "status", "nodes", "leaves"):
            if rec[field] != ref[field]:
                raise ValueError((field, rec, ref))
        if float(rec["value"]) != float(ref.get("bound", ref["value"])):
            raise ValueError((rec, ref))
        if bool(rec["perm"]) != (rec["status"] == "solved"):
            raise ValueError(rec)
    if any(old.values()):
        raise ValueError("incomplete input")
    print("Matched joint search status, bound or value, visits and leaves")
    for kind in old:
        group = [r for r in calls if r["kind"] == kind]
        outcomes = Counter(r["status"] for r in group)
        print(f"{kind:7} {len(group):3} calls   {outcomes['closed']:3} closed"
              f"   {outcomes['solved']} solved   {outcomes['limit']:2} limited")
    print()
    setup = sum(float(r["setup"] or 0.) for r in calls)
    print(f"Common RCBound::init CPU {setup:.3f} seconds")
    print("parent retry  open parents   screens  retries   open children"
          "       visits    search s   with init s")
    expected = (JOINT/"retry.txt").read_text().splitlines()[-4:]
    for row in expected:
        mode, enabled, n, m, _ = row.split()
        kind = {"0":"staged", "16":"split"}[mode]
        parents = [r for r in calls if r["kind"] == kind]
        opened = {r["key"] for r in parents if r["status"] == "limit"}
        screens = [r for r in calls if r["kind"] == "screen" and r["key"] in opened]
        retries = [r for r in calls if enabled == "1" and r["kind"] == "retry" and r["key"] in opened]
        decisions = {(r["key"], r["row"], r["col"]): r["status"] for r in screens + retries}
        if "solved" in decisions.values():
            raise ValueError("Need a witness policy on open parents")
        limited = sum(s == "limit" for s in decisions.values())
        if (len(opened), limited) != (int(n), int(m)):
            raise ValueError("aggregate disagreement")
        visits = sum(int(r["nodes"]) for r in parents + screens + retries)
        seconds = sum(float(r["cpu"]) for r in parents + screens + retries)
        print(f"{kind:6} {enabled:>5} {len(opened):13} {len(screens):9} {len(retries):8}"
              f" {limited:15} {visits:12} {seconds:11.3f} {seconds+setup:13.3f}")


if __name__ == "__main__":
    report(Path(sys.argv[1]) if len(sys.argv)>1 else HERE/"calls.csv")
