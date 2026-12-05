#!/usr/bin/env python3
"""fig_results_cpu.pdf: share of the CPU time by level for wil50 and tho40, split by kind of work.

Data: infra/phase1/runs/RUN/results.txt, read by relative path: the first per-level table (time of a
level), "DNN bound by level" (first DNN solve), "Cut phase by level" (cutting-plane phase) and
"Strong branching by level". "Other" is the level's time less the three: QPB, branching, enumeration.
Run: python3 fig_results_cpu.py
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = os.path.join(HERE, "..", "..", "..", "infra", "phase1", "runs")
PANELS = [("wil50", "wil50-261126"), ("tho40", "tho40-261122")]
LMAX = 12  # levels above LMAX are summed into the last bar


def tables(run):
    """{section: {level: last column}} for the per-level tables with a time column."""
    out, sec = {}, None
    heads = {"DNN bound by level:": "dnn", "Cut phase by level:": "cut",
             "Strong branching by level:": "sb"}
    with open(os.path.join(RUNS, run, "results.txt")) as f:
        for line in f:
            s, p = line.strip(), line.split()
            if p[:2] == ["level", "nodes"] and "%c.elim" in p:
                sec = "all"
            elif s in heads:
                sec = heads[s]
            elif s.endswith(":") and not p[0].isdigit():
                sec = None
            elif sec and p and p[0].isdigit() and len(p) >= 4:
                out.setdefault(sec, {})[int(p[0])] = float(p[-1])
    return out


plt.rcParams.update({"font.family": "serif", "font.size": 9, "mathtext.fontset": "cm",
                     "pdf.fonttype": 42, "hatch.linewidth": 0.5})
fig, axes = plt.subplots(1, 2, figsize=(6.0, 2.8), sharey=True)
# kind, face gray, hatch
KINDS = [("dnn", "0.25", None), ("cut", "0.68", None), ("rest", "1.0", "////")]
for ax, (name, run) in zip(axes, PANELS):
    t = tables(run)
    total = sum(t["all"].values())
    part = {k: [0.0] * (LMAX + 1) for k, _, _ in KINDS}
    for lev, sec in t["all"].items():
        d, c = t.get("dnn", {}).get(lev, 0.0), t.get("cut", {}).get(lev, 0.0)
        i = min(lev, LMAX)
        part["dnn"][i] += d
        part["cut"][i] += c
        part["rest"][i] += sec - d - c
    bottom = [0.0] * (LMAX + 1)
    for k, face, hatch in KINDS:
        h = [100 * v / total for v in part[k]]
        ax.bar(range(LMAX + 1), h, bottom=bottom, width=0.72, color=face, edgecolor="0.0",
               linewidth=0.5, hatch=hatch)
        bottom = [b + v for b, v in zip(bottom, h)]
    sb = sum(t.get("sb", {}).values())
    print(name, run, "total %.0f s;" % total,
          "; ".join("%s %.1f%%" % (k, 100 * sum(part[k]) / total) for k, _, _ in KINDS),
          "; strong branching (inside rest) %.2f%%" % (100 * sb / total),
          "; levels above %d: %.2f%%" % (LMAX, 100 * sum(v for l, v in t["all"].items() if l > LMAX) / total))
    ax.set_xticks(range(0, LMAX + 1, 2))
    ax.set_xticklabels([str(i) for i in range(0, LMAX, 2)] + [r"$\geq$%d" % LMAX])
    ax.set_xlabel("Level")
    ax.text(0.03, 0.95, name, transform=ax.transAxes, ha="left", va="top")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", color="0.88", lw=0.5)
    ax.set_axisbelow(True)
axes[0].set_ylabel("Share of CPU time (%)")
# direct labels, on the wil50 panel (the two panels use the same three fills)
a = axes[0]
kw = dict(arrowprops=dict(arrowstyle="-", lw=0.5, color="0.0"), ha="left", va="center")
a.annotate("cutting-plane phase", xy=(8.2, 10.5), xytext=(8.6, 19.5), **kw)
a.annotate("first DNN solve", xy=(8.2, 4.0), xytext=(9.3, 14.0), **kw)
a.annotate("QPB,\nstrong\nbranching", xy=(1.0, 0.25), xytext=(-0.45, 8.0), **kw)
fig.tight_layout(pad=0.4, w_pad=1.2)
fig.savefig(os.path.join(HERE, "fig_results_cpu.pdf"))
