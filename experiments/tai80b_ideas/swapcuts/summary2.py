"""Tables from results/tree2_tai*b.jsonl (tree2.py: disaggregated interchange rows)."""
import json
from pathlib import Path
import numpy as np

here = Path(__file__).parent
print("| instance | depth | nodes run | fathomed by the tree's bound | open, off the optimal path | with a violated row | "
      "fathomed priced at <= 310 its | fathomed priced at <= 810 its | mean gain / gap at 310 |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
tot = np.zeros(6)
gains, detail, controls = [], [], []
for path in sorted(here.glob("results/tree2_tai*b.jsonl")):
    name = path.stem[6:]
    recs = [json.loads(s) for s in open(path)]
    for depth in (1, 2):
        rs = [r for r in recs if r["depth"] == depth]
        if not rs:
            continue
        br = [r for r in rs if not r["fathomed"] and not r["onpath"]]
        row = [len(rs), sum(r["fathomed"] for r in rs), len(br), 0, 0, 0]
        ga = []
        for r in br:
            gap = r["cutoff"] - r["best"]
            best = max([r["best"]] + [e["best"] for e in r["evals"]])
            f310 = any(e["fathomed"] for e in r["evals"])
            f810 = f310 or r.get("long", {}).get("fathomed", 0)
            row[3] += r["rows"]["violated"] > 0
            row[4] += f310
            row[5] += f810
            ga.append(1.0 if f310 else min(1.0, (best - r["best"]) / gap))
            its = min((e["iters"] for e in r["evals"] if e["fathomed"]), default=r.get("long", {}).get("iters") if f810 else None)
            detail.append((name, r["node"], gap, r["gL"]["max"], r["gF"]["max"], r["rows"]["violated"], r["rows"]["n"],
                           ga[-1], len(r["evals"]), its, (r["long"]["best"] - r["cutoff"]) if "long" in r and not f810 else None))
        gains += ga
        tot += row
        print(f"| {name} | {depth} | " + " | ".join(str(x) for x in row) + f" | {100*np.mean(ga) if ga else float('nan'):.0f}% |")
        for r in rs:
            if r["onpath"] and not r["fathomed"]:
                controls.append((name, r["node"], max((e["best"] for e in r["evals"]), default=float("nan")) - (r["cutoff"] - 0.05)))
print("| all | | " + " | ".join(f"{x:.0f}" for x in tot) + f" | {100*np.mean(gains):.0f}% |")
print()
print("| instance | open node | gap (M) | best location swap g (M) | best facility swap g (M) | rows violated | "
      "gain / gap at 310 | priced solves | fathomed at (its) | else below cutoff at 810 (M) |")
print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for name, node, gap, gl, gf, nv, nr, gain, k, its, left in detail:
    print(f"| {name} | {node} | {gap/1e6:.3f} | {gl/1e6:+.3f} | {gf/1e6:+.3f} | {nv}/{nr} | {100*gain:.0f}% | {k} | "
          f"{its if its else '-'} | {format(-left/1e6, '.3f') if left is not None else '-'} |")
print()
for name, node, worst in controls:
    print(f"control {name} {node}: largest priced bound - opt = {worst:.0f}")
