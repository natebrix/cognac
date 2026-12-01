#!/usr/bin/env python3
"""Strong-branching lab (char_root sb.exp = auto + 2-stage sb.screen).

Modular, chunk-safe benchmark driver for hard QAPLIB instances (tho30, tho40,
sko42, wil50). Always enforces OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1.
"""
import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOLVER = os.path.join(ROOT, "latest", "bnbdrv")
PAR_PY = os.path.join(ROOT, "bench", "parallel.py")
RES_DIR = os.path.join(ROOT, "experiments", "sb_lab", "results")
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")

DROP_SB = (
    "sb.depths", "sb.all", "sb.k", "sb.iters", "sb.power", "sb.exp",
    "sb.early", "sb.reuse", "sb.shortlist", "sb.screen", "sb.gap",
)


def make_par(base_par, tmp, name, replace_rule=None, drop_keys=(), add_lines=()):
    raw = open(base_par).read().splitlines()
    out = []
    in_settings = False
    for i, line in enumerate(raw):
        s = line.strip()
        if s == "[settings]":
            in_settings = True
            out.append(line)
            continue
        if not in_settings:
            if replace_rule is not None and re.match(r"^\s*(9|10)\b", line):
                prev = raw[i - 1].strip() if i > 0 else ""
                if "thru this depth" in prev or prev == "" or "branching rule" in line:
                    line = re.sub(r"^(\s*)(9|10)\b", rf"\g<1>{replace_rule}", line)
            out.append(line)
        else:
            key = s.split("=")[0].strip() if "=" in s and not s.startswith("#") else ""
            if key in drop_keys or (replace_rule == 15 and key == "branch.la_exp"):
                continue
            out.append(line)
    out.extend(add_lines)
    path = os.path.join(tmp, name)
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path


def parse_stats(text, trace_path=None):
    res = {}
    m = re.search(r"Nodes:\s*(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", text)
    if m:
        res["nodes"], res["fath"], res["leaves"] = map(int, m.groups())
    m = re.search(r"strong branch:\s*(\d+) nodes,\s*(\d+) child solves,\s*(\d+) iterations,\s*([0-9.]+) s", text)
    if m:
        res["sb_nodes"], res["sb_solves"], res["sb_iters"] = int(m.group(1)), int(m.group(2)), int(m.group(3))
        res["sb_cpu"] = float(m.group(4))
    else:
        res["sb_nodes"] = res["sb_solves"] = res["sb_iters"] = 0
        res["sb_cpu"] = 0.0
    m = re.search(r"DNN bound:\s*(\d+) calls.*?([0-9.]+) s", text)
    if m:
        res["dnn_calls"], res["dnn_cpu"] = int(m.group(1)), float(m.group(2))
    m = re.search(r"Total time:\s*([0-9.]+)\s*s", text)
    if m:
        res["total_cpu"] = float(m.group(1))
    else:
        m = re.search(r"CPU\s+([0-9.]+)\s*s", text)
        if m:
            res["total_cpu"] = float(m.group(1))
    if trace_path and os.path.exists(trace_path):
        chosen = []
        for ln in open(trace_path):
            cm = re.search(r"fixes (\S+) gap (\S+) \| chose (\S+) score (\S+) open (\d+)", ln)
            if cm:
                chosen.append(f"{cm.group(1)}->{cm.group(3)}({cm.group(4)},o={cm.group(5)})")
        res["chosen"] = chosen
    return res


def run_one(label, dat, ub, par, extra=(), trace_path=None):
    t0 = time.time()
    env = dict(ENV)
    if trace_path:
        env["QAP_SB_TRACE"] = trace_path
    cmd = [SOLVER, "-p", par, "-u", str(ub)] + list(extra) + [os.path.join(ROOT, dat)]
    r = subprocess.run(cmd, cwd=os.path.join(ROOT, "latest"), capture_output=True, text=True, env=env)
    wall = time.time() - t0
    out = r.stdout + r.stderr
    st = parse_stats(out, trace_path)
    st["rc"], st["wall"], st["label"], st["out"] = r.returncode, wall, label, out
    return st


THO30_ARMS = {
    "p1_xbar_150":   ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = xbar",   "sb.exp = 0",    "sb.early = 0", "sb.iters = 150"),
    "p1_xbar_e2":    ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = xbar",   "sb.exp = 0",    "sb.early = 2", "sb.iters = 150"),
    "exp5_hyb_150":  ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = hybrid", "sb.exp = 5",    "sb.early = 2", "sb.iters = 150"),
    "auto_hyb_150":  ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150"),
    "auto_scr30_2":  ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150", "sb.screen = 30:2"),
    "auto_scr40_2":  ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150", "sb.screen = 40:2"),
    "auto_scr50_2":  ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150", "sb.screen = 50:2"),
    "auto_it50":     ("sb.depths = 1:1", "sb.k = 3", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 50"),
}


def run_tho30_d1_firings(arm_names, jobs=2):
    """Fire depth-1 SB across all 10 tho30 depth-1 nodes (-d 1) for fast cost/agreement sweep."""
    os.makedirs(RES_DIR, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="sblab-tho30f-")
    base = os.path.join(ROOT, "experiments", "cheap_branch", "par", "tho30_r15_sb.par")
    print(f"=== tho30 depth-1 firing sweep (all 10 depth-1 nodes, arms={arm_names}, jobs={jobs}) ===", flush=True)
    res_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {}
        for arm in arm_names:
            par = make_par(base, tmp, f"{arm}.par", drop_keys=DROP_SB, add_lines=THO30_ARMS[arm])
            tr = os.path.join(tmp, f"{arm}.trace")
            futs[ex.submit(run_one, arm, "qaplib/tho30.dat", 149936, par, ("-s", "SYM/tho30.sym", "-d", "1"), tr)] = arm
        for fut in concurrent.futures.as_completed(futs):
            arm = futs[fut]
            st = fut.result()
            res_map[arm] = st
            print(f"  {arm:14s} | rc={st['rc']} | nodes={st['sb_nodes']:2d} | solves={st['sb_solves']:4d} | "
                  f"iters={st['sb_iters']:6d} | sb_cpu={st['sb_cpu']:6.1f}s | wall={st['wall']:5.1f}s", flush=True)

    out_path = os.path.join(RES_DIR, "tho30_d1_firings.txt")
    with open(out_path, "a") as outf:
        for arm in arm_names:
            st = res_map[arm]
            outf.write(f"{arm:14s} | solves={st['sb_solves']:4d} | iters={st['sb_iters']:6d} | sb_cpu={st['sb_cpu']:6.1f}s | {'  '.join(st.get('chosen', []))}\n")


FRONTIER_CASES = {
    "tho40_d2": ("qaplib/tho40t.dat", 240516, "infra/phase1/recipes/tho40c.par", "26:10,8:0", 2),
    "tho40_d1": ("qaplib/tho40t.dat", 240516, "infra/phase1/recipes/tho40c.par", "26:10", 1),
    "sko42_36_0": ("qaplib/sko42t.dat", 15812, "infra/phase1/recipes/sko42_d2r10_sb_early.par", "36:0", 1),
    "sko42_36_2": ("qaplib/sko42t.dat", 15812, "infra/phase1/recipes/sko42_d2r10_sb_early.par", "36:2", 1),
    "wil50_d2_0": ("qaplib/wil50t.dat", 48816, "infra/phase1/recipes/wil50_d2r10_g150xl2_sb.par", "21:1,45:0", 2),
    "wil50_d2_2": ("qaplib/wil50t.dat", 48816, "infra/phase1/recipes/wil50_d2r10_g150xl2_sb.par", "21:1,45:2", 2),
}

FIRE_ARMS = {
    "p1_xbar_e2":   ("sb.k = 4", "sb.shortlist = xbar",   "sb.exp = 0",    "sb.early = 2", "sb.iters = 150"),
    "exp5_hyb_150": ("sb.k = 4", "sb.shortlist = hybrid", "sb.exp = 5",    "sb.early = 2", "sb.iters = 150"),
    "auto_hyb_150": ("sb.k = 4", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150"),
    "auto_scr40_2": ("sb.k = 4", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150", "sb.screen = 40:2"),
    "auto_scr50_2": ("sb.k = 4", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150", "sb.screen = 50:2"),
    "auto_scr50_3": ("sb.k = 4", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 150", "sb.screen = 50:3"),
    "auto_it50":    ("sb.k = 4", "sb.shortlist = hybrid", "sb.exp = auto", "sb.early = 2", "sb.iters = 50"),
}


def run_frontier_firing(case_name, arm_names, jobs=2):
    os.makedirs(RES_DIR, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=f"sblab-{case_name}-")
    dat, ub, base_rel, fix, depth = FRONTIER_CASES[case_name]
    base = os.path.join(ROOT, base_rel)
    print(f"=== Frontier firing: {case_name} (-F {fix} -d {depth}, arms={arm_names}, jobs={jobs}) ===", flush=True)
    res_map = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        futs = {}
        for arm in arm_names:
            par = make_par(base, tmp, f"{case_name}_{arm}.par", drop_keys=DROP_SB,
                           add_lines=(f"sb.depths = {depth}:{depth}",) + FIRE_ARMS[arm])
            tr = os.path.join(tmp, f"{case_name}_{arm}.trace")
            futs[ex.submit(run_one, f"{case_name}:{arm}", dat, ub, par, ("-F", fix, "-d", str(depth)), tr)] = arm
        for fut in concurrent.futures.as_completed(futs):
            arm = futs[fut]
            st = fut.result()
            res_map[arm] = st
            ch = ",".join(st.get("chosen", []))
            print(f"  {arm:14s} | rc={st['rc']} | solves={st['sb_solves']:3d} | iters={st['sb_iters']:5d} | "
                  f"sb_cpu={st['sb_cpu']:7.1f}s | tot={st.get('total_cpu',st['wall']):7.1f}s | {ch}", flush=True)

    out_path = os.path.join(RES_DIR, f"fire_{case_name}.txt")
    with open(out_path, "a") as outf:
        for arm in arm_names:
            st = res_map[arm]
            ch = ",".join(st.get("chosen", []))
            outf.write(f"{arm:14s} | solves={st['sb_solves']:3d} | iters={st['sb_iters']:5d} | "
                       f"sb_cpu={st['sb_cpu']:7.1f}s | tot={st.get('total_cpu',st['wall']):7.1f}s | {ch}\n")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p0 = sub.add_parser("tho30-d1")
    p0.add_argument("--arms", nargs="+", default=["auto_hyb_150", "auto_scr40_2"])
    p0.add_argument("--jobs", type=int, default=2)
    pf = sub.add_parser("fire")
    pf.add_argument("case", choices=list(FRONTIER_CASES.keys()))
    pf.add_argument("--arms", nargs="+", default=["auto_hyb_150", "auto_scr40_2"])
    pf.add_argument("--jobs", type=int, default=2)
    args = ap.parse_args()
    if args.cmd == "tho30-d1":
        run_tho30_d1_firings(args.arms, args.jobs)
    elif args.cmd == "fire":
        run_frontier_firing(args.case, args.arms, args.jobs)


if __name__ == "__main__":
    main()
