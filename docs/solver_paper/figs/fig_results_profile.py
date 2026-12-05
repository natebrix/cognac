#!/usr/bin/env python3
"""fig_results_profile.pdf: nodes by level of the four trees of Table tab:stats (log scale).

Data: the first per-level table ("level nodes %fathom %c.elim time") of
infra/phase1/runs/RUN/results.txt, read by relative path. Run: python3 fig_results_profile.py
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "..", "..", "..", "infra", "phase1", "runs")
# problem, run, gray, line style, marker, (level, factor) where the direct label is put
SERIES = [
    ("wil50", "wil50-261126", "0.00", "-", "o", (9.3, 3.0)),
    ("tho40", "tho40-261122", "0.00", "--", "s", None),
    ("tai60b", "tai60b-261117", "0.50", "-", "^", (27, 2.3)),
    ("tai50b", "tai50b-261116", "0.50", "--", "D", (9, 0.28)),
]


def level_table(run):
    """[(level, nodes, seconds)] from the first table of the run's results.txt."""
    rows, on = [], False
    with open(os.path.join(RUNS, run, "results.txt")) as f:
        for line in f:
            p = line.split()
            if p[:2] == ["level", "nodes"] and "%c.elim" in p:
                on = True
            elif on:
                if len(p) != 5 or not p[0].isdigit():
                    break
                rows.append((int(p[0]), int(p[1]), float(p[4])))
    return rows


plt.rcParams.update({"font.family": "serif", "font.size": 9, "mathtext.fontset": "cm",
                     "pdf.fonttype": 42})
fig, ax = plt.subplots(figsize=(6.0, 2.8))
for name, run, gray, ls, mk, lab in SERIES:
    rows = level_table(run)
    x = [r[0] for r in rows]
    y = [r[1] for r in rows]
    ax.plot(x, y, color=gray, ls=ls, lw=1.1, marker=mk, ms=2.6, mfc="white", mew=0.7)
    if lab:
        ynear = min(rows, key=lambda r: abs(r[0] - lab[0]))[1]
        ax.text(lab[0], ynear * lab[1], name, color="0.0", ha="left", va="center")
    else:  # tho40 follows wil50 down to level 15: label it where the two part, with a leader
        ax.annotate(name, xy=(16, y[16] * 1.25), xytext=(10.2, 4.5), ha="left", va="center",
                    arrowprops=dict(arrowstyle="-", lw=0.5, color="0.0", shrinkA=1, shrinkB=2))
    print(name, run, "levels 0-%d" % x[-1], "nodes", sum(y), "largest level", max(rows, key=lambda r: r[1])[:2])
ax.set_yscale("log")
ax.set_xlim(-1, 61)
ax.set_ylim(0.6, 3e6)
ax.set_xlabel("Level")
ax.set_ylabel("Nodes")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.grid(axis="y", color="0.88", lw=0.5)
ax.set_axisbelow(True)
fig.tight_layout(pad=0.4)
fig.savefig(os.path.join(HERE, "fig_results_profile.pdf"))
