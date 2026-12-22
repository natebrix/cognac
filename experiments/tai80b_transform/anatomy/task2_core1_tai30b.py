#!/usr/bin/env python3
"""Task 2 Core-1: tai30b (complete solves, cp_root=300) comparing stock vs cut.xbar vs r12_xl3 vs forced_small_C2."""

import os
import re
import subprocess
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from task2_tai25b import make_par

REPO = Path("/home/antigravity/natebrix/cognac")
WORK = REPO / "experiments/tai80b_transform/anatomy"
BIN_STOCK = REPO / "latest/bnbdrv"
BIN_EXP = WORK / "bnbdrv_exp"


def run_clean(inst, ub, regions, cp_root, cp_sub, rc_nodes, name, rule,
              xl=1, cx=0, la=0.0, forced="", timeout_cpu=75, max_depth=-1):
    tag = f"v2_{inst}_{name}"
    pfile = WORK / f"{tag}.par"
    tfile = WORK / f"{tag}.nodes"
    sfile = WORK / f"{tag}.st"
    for f in (tfile, sfile):
        if f.exists():
            f.unlink()
    par_txt = make_par(regions, cp_root, cp_sub, rule, xl, cx, la)
    if rc_nodes != 500000:
        par_txt = par_txt.replace("cut.rc_nodes = 500000", f"cut.rc_nodes = {rc_nodes}")
        if rc_nodes == 0:
            par_txt = par_txt.replace("cut.rc_child_nodes = 20000", "cut.rc_child_nodes = 0")
            par_txt = par_txt.replace("cut.rc_frozen_nodes = 100000", "cut.rc_frozen_nodes = 0")
    pfile.write_text(par_txt)

    binary = str(BIN_EXP if forced else BIN_STOCK)
    cmd = [binary, "-p", str(pfile), "-u", str(ub), "-t", str(timeout_cpu), "-o", str(sfile)]
    if max_depth >= 0:
        cmd += ["-d", str(max_depth)]
    cmd.append(str(REPO / "qaplib" / f"{inst}.dat"))
    env = dict(os.environ)
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["QAP_NODE_TRACE"] = str(tfile)
    if forced:
        env["QAP_FORCED_ROWS"] = forced
    else:
        env.pop("QAP_FORCED_ROWS", None)

    t0 = time.time()
    res = subprocess.run(cmd, env=env, capture_output=True, text=True)
    wall = time.time() - t0
    out = res.stdout + "\n" + res.stderr

    # Parse node trace accurately
    nodes = 0
    br = 0
    by_d = {}
    root_line = "-"
    root_kids = 0
    root_lb = 0.0
    d1_lines = []
    d2_br = 0
    d3_kids = 0
    tot_cpu = 0.0
    if tfile.exists():
        for line in tfile.read_text().splitlines():
            ps = line.split()
            if not ps or ps[0] != "node":
                continue
            nodes += 1
            d = int(ps[1])
            st = ps[7]
            bl = ps[9]
            kids = int(ps[10]) if ps[10] != "-" else 0
            cpu = float(ps[11])
            tot_cpu += cpu
            by_d[d] = by_d.get(d, 0) + 1
            if st == "B":
                br += 1
            if d == 0:
                root_line = bl
                root_kids = kids
                root_lb = float(ps[5]) if ps[5] != "-" else (float(ps[4]) if ps[4] != "-" else 0.0)
            elif d == 1 and st == "B":
                d1_lines.append(f"{bl}({kids})")
            elif d == 2 and st == "B":
                d2_br += 1
                d3_kids += kids
    status = "SOLVED" if res.returncode == 0 else ("LIMIT" if res.returncode == 3 else f"RC={res.returncode}")
    m_dnn = re.search(r"DNN bound:\s+(\d+)\s+nodes,\s+(\d+)\s+fathomed,\s+([0-9.]+)\s+s", out)
    m_cut = re.search(r"cut phase:\s+(\d+)\s+nodes,\s+(\d+)\s+fathomed,\s+([0-9.]+)\s+s", out)
    dnn_s = f"{m_dnn.group(1)}/{m_dnn.group(2)}f" if m_dnn else "-"
    cut_s = f"{m_cut.group(1)}/{m_cut.group(2)}f" if m_cut else "-"
    print(f"{inst:6s} {name:16s} | {status:6s} | N={nodes:4d} B={br:3d} d1={by_d.get(1,0):3d} d2={by_d.get(2,0):3d} "
          f"d2B={d2_br:2d}(d3k={d3_kids:3d}) | root={root_line:4s}(k={root_kids:2d},lb={root_lb/1e6:6.2f}M) "
          f"d1B=[{','.join(d1_lines[:4])}] | cpu={tot_cpu:6.2f}s wall={wall:5.1f}s (dnn={dnn_s} cut={cut_s})", flush=True)
    if sfile.exists():
        sfile.unlink()


def main():
    print("=" * 125, flush=True)
    print("TASK 2B: tai30b COMPLETE SOLVES (cp_root=300, cp_sub=120, rc_nodes=500k, cap=85s CPU)", flush=True)
    print("  tai30b clusters: C2={26,29,27,28} (sz 4), C0={7,8,2,1,4,5,0,3,6,9} (sz 10), C1={22,11,24,20,...} (sz 16)", flush=True)
    print("=" * 125, flush=True)
    reg30 = "experiments/bound_lab/regions/regions/tai30b.comb.txt"
    for name, rule, xl, cx, la, forced in [
        ("stock_r9_xl1",    9, 1, 0,  0.0, ""),
        ("r9_cx1_xl1",      9, 1, 1,  0.0, ""),
        ("r12_xl3",        12, 3, 0,  0.0, ""),
        ("forced_small_C2", 9, 1, 0,  0.0, "26,29,27,28"),
        ("forced_med_C0",   9, 1, 0,  0.0, "7,8,2,1,4,5,0,3,6,9"),
    ]:
        run_clean("tai30b", 637117114, reg30, 300, 120, 500000, name, rule, xl, cx, la, forced, timeout_cpu=85)


if __name__ == "__main__":
    main()
