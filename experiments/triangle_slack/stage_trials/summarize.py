"""Tabulate the timed dense replays from run.py."""
import csv
from itertools import groupby
from pathlib import Path
import sys

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("schedules.csv")
with path.open() as f:
    data = list(csv.DictReader(f))

print("CPU seconds. Sum of one setup per input and median search time for each policy.")
print("      cap    policy  exclusions  exact  capped   total s   search s    visits  finished visits")
for cap, block in groupby(data, lambda r: r["cap"]):
    rows = list(block)
    for policy in ("legacy", "direct", "half", "reserve"):
        selected = [r for r in rows if r["mode"] == policy]
        assert len(selected) == len({(r["case"], r["fix"]) for r in selected}) == 17
        assert all(bool(r["setup_s"]) and (r["path"] == "on") == (r["outcome"] == "exact")
                   for r in selected)
        exclude, exact, limited = (sum(r["outcome"] == status for r in selected)
                                   for status in ("exclude", "exact", "limited"))
        search = sum(float(r["search_s"]) for r in selected)
        total = search + sum(float(r["setup_s"]) for r in selected)
        visits = sum(int(r["visits"]) for r in selected)
        complete = sum(int(r["visits"]) for r in selected if r["outcome"] != "limited")
        assert visits == complete + limited*int(cap)
        print(f"{cap:>9} {policy:>9} {exclude:11} {exact:6} {limited:7} {total:9.3f} {search:10.3f}"
              f" {visits:9} {complete:16}")
