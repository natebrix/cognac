#!/usr/bin/env python3
"""Where sko49-est-261204's estimate comes from, stratum by stratum (docs/next_runs.md, "Reading the
estimate", Dec 7). Reads the collected dives export only:

    python3 -I experiments/estimates/sko49/est_strata.py [infra/phase1/runs/sko49-est-261204]

A stratum's estimate is coord/dives.py's: its exact part plus its dives' mean, weighted 1/pi. Prints the
strata by depth, the largest strata with their dives, what one stratum's two dives do to the total, the
mass at each depth that one dive carries, and how a depth-2 dive's cost tracks its size (the units that
never merged are the slowest)."""
import collections
import csv
import gzip
import json
import math
import os
import statistics
import sys

run = sys.argv[1] if len(sys.argv) > 1 else "infra/phase1/runs/sko49-est-261204"
lines = [l for l in gzip.open(os.path.join(run, "dives", "dives.jsonl.gz"), "rt") if l.strip()]
units = list(csv.DictReader(open(os.path.join(run, "dives", "units.tsv")), delimiter="\t"))
strata, dives = {}, collections.defaultdict(list)
for u in units:
    if u["status"] != "merged":
        continue
    for l in lines[int(u["line_from"]):int(u["line_to"])]:
        x = json.loads(l)
        if x["type"] == "stratum":
            strata[x["key"]] = x
        elif x["type"] == "dive":
            dives[x["key"]].append(x)
H = 3600.0


def pi(k):
    return float(strata[k].get("pi", 1.0)) or 1.0


def est(k):
    """the stratum's subtree, CPU h, weighted 1/pi"""
    ds = dives.get(k, [])
    return (strata[k]["exact_cpu"] + (statistics.fmean(d["cpu"] for d in ds) if ds else 0.0)) / pi(k) / H


by = collections.defaultdict(list)
for k in strata:
    by[strata[k]["depth"]].append(k)
total = sum(est(k) for k in strata)
print(f"merged strata: {len(strata)}, {total:,.0f} CPU h (the readout's rest adds the unmerged units' imputation)")
for d in sorted(by):
    c = sorted(est(k) for k in by[d])
    print(f"  depth {d}: {len(c)} strata, {sum(c):,.0f} CPU h; the largest {c[-1]:,.0f}, the 5 largest {sum(c[-5:]):,.0f}")

print("the largest strata:")
for k in sorted(strata, key=est, reverse=True)[:6]:
    s = strata[k]
    print(f"  {est(k):9,.0f} CPU h  depth {s['depth']} pi {pi(k):g} survivors {s.get('survivors', 0)}"
          f"  dives {[round(d['cpu'] / H) for d in dives[k]]} CPU h, deepest {[d['deepest'] for d in dives[k]]}  {k}")

top = max(strata, key=est)
ds = dives[top]
print(f"{top}: its dives one at a time, the merged strata's total would be")
for d in ds:
    alt = total - est(top) + (strata[top]["exact_cpu"] + d["cpu"]) / pi(top) / H
    print(f"  {alt:,.0f} CPU h with the dive of {d['cpu'] / H:,.0f} CPU h alone")
p = pi(top)
print(f"  Horvitz-Thompson standard error of this one stratum at pi {p:g}: "
      f"{math.sqrt(1 - p) / p * est(top) * p:,.0f} CPU h (the readout's jackknife over all units: 17,735)")

print("mass by depth from the dives, and the share of it in the single largest dive's contribution:")
mass, big = collections.Counter(), collections.Counter()
for k, dl in dives.items():
    for d in dl:
        for dep, c in d["cpu_by_depth"].items():
            v = c / len(dl) / pi(k) / H
            mass[int(dep)] += v
            big[int(dep)] = max(big[int(dep)], v)
for dep in sorted(mass):
    if mass[dep] >= 100:
        print(f"  depth {dep}: {mass[dep]:,.0f} CPU h, of it one dive {big[dep]:,.0f} ({big[dep] / mass[dep]:.0%})")

xs, ys = [], []
for k in by[2]:
    for d in dives.get(k, []):
        if d["cpu"] > 0 and d["cost"] > 0:
            xs.append(math.log(d["cost"]))
            ys.append(math.log(d["cpu"]))
mx, my = statistics.fmean(xs), statistics.fmean(ys)
r = sum((a - mx) * (b - my) for a, b in zip(xs, ys)) / math.sqrt(
    sum((a - mx) ** 2 for a in xs) * sum((b - my) ** 2 for b in ys))
print(f"depth-2 dives: log cost against log size, r = {r:.2f} over {len(xs)} dives")
left = [u for u in units if u["status"] != "merged"]
print(f"units not merged: {len(left)}, {sum(int(u['nodes']) for u in left)} open nodes, "
      f"{sum(1 for u in left if u['depth_min'] == '2')} holding depth-2 nodes")
