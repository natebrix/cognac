#!/usr/bin/env python3
"""Estimated and actual number of nodes on each level of the wil50 tree (Section 3).

Counterpart of Figure 1 of the 2000 paper. Reads, relative to this file:
  infra/phase1/runs/wil50-est-261124/results_estimate.txt  the estimate (work done plus estimated rest), by level
  infra/phase1/runs/wil50-261126/results.txt               the finished run, by level
Writes fig_wil50_estimate.pdf beside this file. Run: python3 fig_wil50_estimate.py
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "..", "..", "..", "infra", "phase1", "runs")
LAST_LEVEL = 16  # the run goes on to level 47 with at most 34 nodes a level


def level_table(path):
    """The 'level nodes %fathom %c.elim time' table of a results file: {level: nodes}."""
    nodes, inside = {}, False
    with open(path) as f:
        for line in f:
            p = line.split()
            if not inside:
                inside = p[:2] == ["level", "nodes"] and "%c.elim" in p
                continue
            if len(p) < 5 or not p[0].isdigit():
                break
            nodes[int(p[0])] = int(p[1])
    if not nodes:
        raise SystemExit("no level table in " + path)
    return nodes


est = level_table(os.path.join(RUNS, "wil50-est-261124", "results_estimate.txt"))
act = level_table(os.path.join(RUNS, "wil50-261126", "results.txt"))
# the estimate's levels are rounded one by one: they sum to the header's 1,023,113 within a few nodes
assert abs(sum(est.values()) - 1023113) <= len(est) and sum(act.values()) == 3269588, "the records changed"

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["DejaVu Serif"],
    "font.size": 8,
    "axes.linewidth": 0.6,
    "pdf.fonttype": 42,
})
fig, ax = plt.subplots(figsize=(5.0, 2.8))

xa = [k for k in sorted(act) if k <= LAST_LEVEL]
xe = sorted(est)
ax.plot(xa, [act[k] for k in xa], color="black", lw=1.2, marker="o", ms=3.5, zorder=3)
ax.plot(xe, [est[k] for k in xe], color="0.45", lw=1.2, ls="--", marker="s", ms=3.5,
        mfc="white", mew=0.9, zorder=4)

# direct labels in place of a legend
ax.text(10.35, act[10] * 1.5, "actual", ha="left", va="bottom", color="black")
ax.text(6.75, est[7] / 1.6, "estimated", ha="right", va="top", color="black")

ax.set_yscale("log")
ax.set_ylim(0.6, 3e6)
ax.set_xlim(-0.5, LAST_LEVEL + 0.5)
ax.set_xticks(range(0, LAST_LEVEL + 1, 2))
ax.set_xlabel("Level")
ax.set_ylabel("Nodes")
ax.grid(axis="y", which="major", color="0.88", lw=0.5)
ax.set_axisbelow(True)
ax.minorticks_off()
for side in ("top", "right"):
    ax.spines[side].set_visible(False)
ax.tick_params(width=0.6, length=3)

fig.tight_layout(pad=0.4)
out = os.path.join(HERE, "fig_wil50_estimate.pdf")
fig.savefig(out)
print("wrote", out)
for k in xe:
    print(k, est[k], act[k], "%.2f" % (est[k] / act[k]))
