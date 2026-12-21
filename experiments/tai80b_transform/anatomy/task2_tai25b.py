#!/usr/bin/env python3
"""Task 2A: Complete-solve branching benchmark on tai25b."""

import os
import re
import subprocess
import time
from pathlib import Path

REPO = Path("/home/antigravity/natebrix/cognac")
WORK = REPO / "experiments/tai80b_transform/anatomy"
BIN_STOCK = REPO / "latest/bnbdrv"
BIN_EXP = WORK / "bnbdrv_exp"


def make_par(regions: str, cp_root: int, cp_sub: int, rule: int,
             xbar_lines: int = 1, cut_xbar: int = 0, la_exp: float = 0.0,
             candidates: int = 5, la_fw: int = 25) -> str:
    extra_settings = []
    if xbar_lines != 1:
        extra_settings.append(f"branch.xbar_lines = {xbar_lines}")
    if cut_xbar != 0:
        extra_settings.append(f"cut.xbar = {cut_xbar}")
    if la_exp > 0:
        extra_settings.append(f"branch.la_exp = {la_exp}")
    extra_str = "\n".join(extra_settings)
    return f"""[settings]
dnn.packet_geo = 1
cut.rc_nodes = 500000
cut.rc_child_nodes = 20000
cut.rc_frozen_nodes = 100000
cut.rc_max_free = 80
dnn.gamma1 = 1.0
dnn.gamma = 1.0
dnn.cheb = 3
dnn.tight_lam = 2
dnn.beta = 0.21
dnn.refresh = 120
dnn.warm_y = 2
dnn.ext = 20
dnn.gu_zone = 0
ship.bits = 32
dnn.cross = 2
dnn.lazycert = 1
dnn.beta_sched = w=0.36,wc=2.88
dnn.maxgap = 1
dnn.giveup = 100
dnn.giveup_warm = 100
dnn.warm = 1
pool.on = 1
cut.regions = {regions}
cut.side = 0
cut.zone = 1
cut.warmy = 1
cut.rounds = 12
cut.iters = 200
cut.freeze = 0
cut.cp = 50:500
cut.cp_iters = {cp_root}
cut.stall = 0
cut.giveup = {cp_sub}:0
dnn.retry = 1
{extra_str}

[qpb qpb100]
qpb.kind = qp-param
qpb.fw = 100
qpb.fw_giveup = 50
qpb.param_step = 30

[branch b_root]
rule = {rule}
lookahead_fw = {la_fw}
candidates = 30

[branch b_sub]
rule = {rule}
lookahead_fw = {la_fw}
candidates = {candidates}

[dnn dnn-root]
cut.giveup =

[block d0]
when = depth 0
branch = b_root
bounds = qpb100, dnn-root

[block all]
branch = b_sub
bounds = qpb100, dnn
"""


def parse_trace(trace_path: Path):
    total = 0
    branched = 0
    d1_nodes = 0
    d2_nodes = 0
    max_depth = 0
    root_line = "-"
    root_kids = 0
    d1_lines = []
    cpu_sum = 0.0
    if not trace_path.exists():
        return {}
    for line in trace_path.read_text().splitlines():
        parts = line.split()
        if not parts or parts[0] != "node":
            continue
        total += 1
        d = int(parts[1])
        max_depth = max(max_depth, d)
        st = parts[7]
        bl = parts[9]
        kids = int(parts[10]) if parts[10] != "-" else 0
        cpu_sum += float(parts[11])
        if d == 0:
            root_line = bl
            root_kids = kids
        elif d == 1:
            d1_nodes += 1
            if st == "B":
                d1_lines.append(f"{bl}({kids})")
        elif d == 2:
            d2_nodes += 1
        if st == "B":
            branched += 1
    return {
        "nodes": total,
        "branched": branched,
        "d1": d1_nodes,
        "d2": d2_nodes,
        "max_d": max_depth,
        "root_line": root_line,
        "root_kids": root_kids,
        "d1_lines": ",".join(d1_lines[:4]),
        "trace_cpu": cpu_sum,
    }


def run_case(inst: str, ub: int, regions: str, cp_root: int, cp_sub: int,
             name: str, rule: int, xl: int = 1, cx: int = 0, la: float = 0.0,
             forced: str = "", timeout_cpu: int = 45, max_depth: int = -1):
    pfile = WORK / f"t2_{inst}_{name}.par"
    tfile = WORK / f"t2_{inst}_{name}.nodes"
    sfile = WORK / f"t2_{inst}_{name}.st"
    if tfile.exists():
        tfile.unlink()
    if sfile.exists():
        sfile.unlink()
    pfile.write_text(make_par(regions, cp_root, cp_sub, rule, xl, cx, la))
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
    # Extract total CPU time and nodes
    m_time = re.search(r"^\s*time\s+([0-9.]+)", out, re.M)
    m_dnn = re.search(r"DNN bound:\s+(\d+)\s+nodes,\s+(\d+)\s+fathomed,\s+([0-9.]+)\s+s", out)
    m_cut = re.search(r"cut phase:\s+(\d+)\s+nodes,\s+(\d+)\s+fathomed,\s+([0-9.]+)\s+s", out)
    tr = parse_trace(tfile)
    status = "SOLVED" if res.returncode == 0 else ("LIMIT" if res.returncode == 3 else f"RC={res.returncode}")
    cpu = float(m_time.group(1)) if m_time else tr.get("trace_cpu", 0.0)
    dnn_n = int(m_dnn.group(1)) if m_dnn else tr.get("nodes", 0)
    cut_n = int(m_cut.group(1)) if m_cut else 0
    print(f"{inst:6s} {name:18s} | {status:6s} | nodes={tr.get('nodes',0):4d} br={tr.get('branched',0):3d} "
          f"d1={tr.get('d1',0):3d} d2={tr.get('d2',0):3d} maxD={tr.get('max_d',0):2d} | "
          f"root={tr.get('root_line','-'):4s}({tr.get('root_kids',0):2d}) d1_br=[{tr.get('d1_lines','')}] | "
          f"cpu={cpu:6.2f}s wall={wall:6.1f}s (dnn={dnn_n}, cut={cut_n})", flush=True)
    if sfile.exists():
        sfile.unlink()
    return status, tr, cpu


def main():
    print("=" * 115, flush=True)
    print("TASK 2A: tai25b COMPLETE SOLVES (cp_root=200, cp_sub=150, rc_nodes=500k, cap=45s CPU)", flush=True)
    print("  tai25b clusters: C1={18,15,17,16} (sz 4), C2={24,23,22,20,19,21} (sz 6), C0={4,8,14,11,3,9,...} (sz 15)", flush=True)
    print("=" * 115, flush=True)
    reg25 = "experiments/bound_lab/regions/regions/tai25b.comb.txt"
    cases_25 = [
        ("stock_r9_xl1",    9, 1, 0,  0.0, ""),
        ("r9_xl3",          9, 3, 0,  0.0, ""),
        ("r9_xl5",          9, 5, 0,  0.0, ""),
        ("r9_cx1_xl1",      9, 1, 1,  0.0, ""),
        ("r9_cx1_xl3",      9, 3, 1,  0.0, ""),
        ("r11_la32_xl1",   11, 1, 0, 32.0, ""),
        ("r11_la32_xl3",   11, 3, 0, 32.0, ""),
        ("r12_xl1",        12, 1, 0,  0.0, ""),
        ("r12_xl3",        12, 3, 0,  0.0, ""),
        ("forced_small_C1", 9, 1, 0,  0.0, "18,15,17,16"),
        ("forced_med_C2",   9, 1, 0,  0.0, "24,23,22,20,19,21"),
        ("forced_large_C0", 9, 1, 0,  0.0, "4,8,14,11,3,9,0,1,2,5,6,7,10,12,13"),
    ]
    for name, rule, xl, cx, la, forced in cases_25:
        run_case("tai25b", 344355647, reg25, 200, 150, name, rule, xl, cx, la, forced, timeout_cpu=45)


if __name__ == "__main__":
    main()
