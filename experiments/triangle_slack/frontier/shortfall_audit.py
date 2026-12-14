#!/usr/bin/env python3
"""Deterministic relative-shortfall (cut.rc_max_gap) audit across archived frontier runs.

Evaluates (cutoff - cp_lb) / max(1, |cutoff|) across:
  1. sko42-rc-scale-base vs sko42-rc-scale-auto (1,303 matched CP parents + all 1,427 auto CP B-nodes)
  2. sko49-est-261204 (all CP B-nodes in the 2026-12-04 sko49 estimator archive)
  3. tai60b-live (all 173 CP B-nodes + 272 CP C-nodes, plus live probe hits by CP step)
  4. tai80b (root + 7 depth-1 children from experiments/triangle_slack/tai80b/peak.txt)
"""

import gzip
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNS = ROOT / "infra/phase1/runs"


def load_nodes(folder):
    rows, kids = {}, defaultdict(set)
    with gzip.open(folder / "nodes.txt.gz", "rt") as stream:
        for t in map(str.split, stream):
            if not t or t[0] != "node":
                continue
            key = t[2] if t[2] != "-" else ""
            rows[key] = t
            if t[7] == "B":
                kids[key]  # include 0-survivor branching parents
            if key:
                kids[key.rpartition(",")[0]].add(key)
    return rows, kids


def audit_sko42():
    base_rows, base_kids = load_nodes(RUNS / "sko42-rc-scale-base")
    auto_rows, auto_kids = load_nodes(RUNS / "sko42-rc-scale-auto")
    parents = {
        k
        for k in base_kids.keys() & auto_kids.keys()
        if base_rows[k][6] == auto_rows[k][6] and base_rows[k][9] == auto_rows[k][9]
    }
    gone = {k for p in parents for k in base_kids[p] - auto_kids[p] if base_rows[k][7] != "P"}
    rel_gap = {
        k: (float(auto_rows[k][6]) - float(auto_rows[k][5])) / max(1.0, abs(float(auto_rows[k][6])))
        for k in parents
        if auto_rows[k][5] != "-"
    }
    all_cp_b = [
        (float(t[6]) - float(t[5])) / max(1.0, abs(float(t[6])))
        for t in auto_rows.values()
        if t[7] == "B" and t[5] != "-"
    ]
    total_cpu_h = sum(float(base_rows[k][11]) for k in gone if k.rpartition(",")[0] in rel_gap) / 3600.0

    print("=== 1. sko42-rc-scale-auto vs base: cut.rc_max_gap Retention & Skip Audit ===")
    print(f"Matched CP parents: {len(rel_gap)} | All auto CP B-nodes: {len(all_cp_b)} | Absent children: {len(gone)} ({total_cpu_h:.4f} base CPU h)")
    print("  rc_max_gap   sko42_units  sko49_units   all_B_skipped   matched_kept   absent_kept   base_CPU_h   share")
    for g in (0.0015, 0.0020, 0.0025, 0.0030, 0.0035, 1.0):
        sel = {k for k, rg in rel_gap.items() if rg <= g}
        kept_gone = {k for k in gone if k.rpartition(",")[0] in sel}
        cpu_h = sum(float(base_rows[k][11]) for k in kept_gone) / 3600.0
        skipped_all = sum(1 for rg in all_cp_b if rg > g)
        print(
            f"  {g:10.4f}   {g * 15810.05:11.2f}  {g * 23384.05:11.2f}   "
            f"{skipped_all:4d}/{len(all_cp_b)} ({skipped_all / len(all_cp_b):5.1%})   "
            f"{len(sel):4d}/{len(rel_gap):4d}      {len(kept_gone):5d}/{len(gone):5d}   "
            f"{cpu_h:10.4f}  {cpu_h / total_cpu_h:6.2%}"
        )


def audit_sko49_est():
    rows, _ = load_nodes(RUNS / "sko49-est-261204")
    cp_b = [
        (int(t[1]), (float(t[6]) - float(t[5])) / max(1.0, abs(float(t[6]))))
        for t in rows.values()
        if t[7] == "B" and t[5] != "-"
    ]
    print("\n=== 2. sko49-est-261204: Relative Shortfall Distribution Across Real CP B-Nodes ===")
    print(f"Total CP B-nodes in sko49-est-261204: {len(cp_b)}")
    for g in (0.0020, 0.0025, 0.0030, 0.0035):
        sk = sum(1 for _, rg in cp_b if rg > g)
        print(f"  rc_max_gap = {g:.4f} (~{g * 23384.05:5.1f} units): skips {sk:4d}/{len(cp_b)} ({sk / len(cp_b):5.1%}) CP B-nodes")


def audit_tai60b_and_tai80b():
    rows, _ = load_nodes(RUNS / "tai60b-live")
    cp_b = [
        (float(t[6]) - float(t[5])) / max(1.0, abs(float(t[6])))
        for t in rows.values()
        if t[7] == "B" and t[5] != "-"
    ]
    print("\n=== 3. tai60b-live & tai80b Pilot: Relative Shortfall Gate (cut.rc_max_gap = 0.01) ===")
    print(f"tai60b-live CP B-nodes: {len(cp_b)} | max rel_gap = {max(cp_b):.6f} ({max(cp_b):.3%})")
    for g in (0.003, 0.005, 0.010):
        kept = sum(1 for rg in cp_b if rg <= g)
        print(f"  tai60b-live B-nodes within rc_max_gap = {g:.3f}: {kept:3d}/{len(cp_b)} ({kept / len(cp_b):6.2%})")

    live_txt = RUNS / "tai60b-live/live.txt"
    if live_txt.exists():
        print("  tai60b-live live-CP probe summary (from tai60b-live/live.txt):")
        for ln in live_txt.read_text().splitlines()[2:]:
            if ln.strip():
                print("   ", ln)

    # tai80b pilot peak.txt + root
    tai80_cutoff = 818415043.05
    tai80_nodes = [
        ("root", 801860630.31, 94.74),
        ("6:0", 806012956.41, 109.90),
        ("6:1 (CP closed)", 818415215.25, 22.66),
        ("6:37", 805972182.0, 117.09),
        ("6:51", 807516547.0, 101.17),
        ("6:33", 806263878.0, 113.28),
        ("6:19", 805651010.0, 110.13),
        ("6:49", 804739796.0, 113.38),
    ]
    open_nodes = [(n, lb, rc_s) for n, lb, rc_s in tai80_nodes if lb <= tai80_cutoff]
    skipped = [(n, (tai80_cutoff - lb) / tai80_cutoff, rc_s) for n, lb, rc_s in open_nodes if (tai80_cutoff - lb) / tai80_cutoff > 0.01]
    print(
        f"  tai80b pilot open nodes: {len(open_nodes)} | skipped at rc_max_gap = 0.01: "
        f"{len(skipped)}/{len(open_nodes)} (rel_gap range {min(x[1] for x in skipped):.2%}..{max(x[1] for x in skipped):.2%}, "
        f"saving {sum(x[2] for x in skipped):.2f} RC CPU s)"
    )


if __name__ == "__main__":
    audit_sko42()
    audit_sko49_est()
    audit_tai60b_and_tai80b()
