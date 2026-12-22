"""Tables from results/tree_tai*b.jsonl (written by tree.py)."""
import json
import sys
from pathlib import Path
import numpy as np
from qaplib import read, sym

here = Path(__file__).parent
rows = []
print("| instance | depth | nodes | fathomed by the tree | branched (off the optimal path) | with a violated cut | "
      "fathomed priced, 310 its | fathomed priced, <= 810 its | mean gain / gap at 310 (all branched) | (those with a cut) |")
print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
detail = []
tot = np.zeros(6)
gains_all, gains_cut = [], []
for path in sorted(here.glob("results/tree_tai*b.jsonl")):
    name = path.stem[5:]
    D, F, opt = read(name)
    D = sym(D)
    R = np.abs(D[:, None, :] - D[None, :, :]).sum(2) / D.sum(1).mean()
    recs = [json.loads(s) for s in open(path)]
    for depth in (1, 2):
        rs = [r for r in recs if r["depth"] == depth]
        if not rs:
            continue
        br = [r for r in rs if not r["fathomed"] and not r["onpath"]]
        viol = f310 = f810 = 0
        ga, gc = [], []
        for r in br:
            gap = r["cutoff"] - r["best"]
            best, fath, long = r["best"], 0, 0
            cut = False
            for name_s, s in r["sides"].items():
                cut |= s["max"] > 0
                for e in s["evals"]:
                    best = max(best, e["best"])
                    fath |= e["fathomed"]
                long |= s.get("long", {}).get("fathomed", 0)
            gain = 1.0 if fath else min(1.0, (best - r["best"]) / gap)
            viol += cut
            f310 += fath
            f810 += fath or long
            ga.append(gain)
            if cut:
                gc.append(gain)
            top = max(r["sides"].items(), key=lambda kv: kv[1]["max"])
            c = top[1]["top"][0][0]
            detail.append((name, r["node"], gap, top[0], c, top[1]["max"], gain, fath, long,
                           R[c[0], c[1]] if top[0] == "L" else float("nan"), D[c[0], c[1]] if top[0] == "L" else float("nan"),
                           {k: (v["violated"], max([e["best"] for e in v["evals"]] + [r["best"]]) - r["best"]) for k, v in r["sides"].items()}))
        gains_all += ga
        gains_cut += gc
        tot += [len(rs), sum(r["fathomed"] for r in rs), len(br), viol, f310, f810]
        print(f"| {name} | {depth} | {len(rs)} | {sum(r['fathomed'] for r in rs)} | {len(br)} | {viol} | {f310} | {f810} | "
              f"{100*np.mean(ga) if ga else float('nan'):.0f}% | {100*np.mean(gc) if gc else float('nan'):.0f}% |")
        for r in rs:
            if r["onpath"] and not r["fathomed"]:
                worst = max((e["best"] for s in r["sides"].values() for e in s["evals"]), default=float("nan"))
                print(f"|   control {r['node']} | | | | | | | | priced bound - opt at most {worst - opt:.0f} | |")
print(f"| all | | {tot[0]:.0f} | {tot[1]:.0f} | {tot[2]:.0f} | {tot[3]:.0f} | {tot[4]:.0f} | {tot[5]:.0f} | "
      f"{100*np.mean(gains_all):.0f}% | {100*np.mean(gains_cut):.0f}% |")
print()
print("| instance | branched node | gap (M) | top cut | g (M) | twin distance, row difference | L violated / gain (M) | F violated / gain (M) | gain / gap at 310 | fathomed 310 / <= 810 |")
print("|---|---|---:|---|---:|---|---:|---:|---:|---|")
for name, node, gap, side, c, g, gain, fath, long, rd, dist, sides in detail:
    tw = f"{dist:.0f}, {100*rd:.1f}%" if side == "L" else "-"
    print(f"| {name} | {node} | {gap/1e6:.3f} | {side} ({c[0]} {c[1]}) | {g/1e6:+.3f} | {tw} | "
          f"{sides['L'][0]} / {sides['L'][1]/1e6:+.3f} | {sides['F'][0]} / {sides['F'][1]/1e6:+.3f} | {100*gain:.0f}% | "
          f"{'yes' if fath else 'no'} / {'yes' if fath or long else 'no'} |")
