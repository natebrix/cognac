#!/usr/bin/env python3
"""Paired CP-ADMM accelerator trajectory comparison for tai*b (informing tai80b).

Compares tai80b/pilot.par's plain CP-ADMM configuration:
  - plain_cp: cut.cp_sweeps = 1:1, no extrap, cut.cp_wc_gap = 0, cut.cp_lazycert = 0
against tai50b_cp.par's 4-line CP-ADMM accelerator stack:
  - accel_cp: cut.cp_sweeps = 2:1, cut.cp_extrap = 100:1:30:2,
              cut.cp_wc_gap = 0.0005*|cutoff|, cut.cp_lazycert = 1
across matched 1,000-step root and depth-1 CP trajectories on tai25b, tai30b, and tai35b
using cluster-region files (or prefix regions where none exists), recording certified LB
at steps 100, 250, 500, 750, 1000 and total solver CPU seconds.
"""

import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

TEMPLATE = """[settings]
dnn.gamma1 = 1.0
dnn.gamma = 1.0
dnn.cheb = 3
dnn.tight_lam = 2
dnn.beta = 0.21
dnn.refresh = 120
dnn.warm_y = 2
dnn.ext = 20
dnn.gu_zone = {gu_zone}
ship.bits = 32
dnn.cross = 2
dnn.lazycert = 1
dnn.beta_sched = w=0.36,wc=2.88
dnn.maxgap = 1
dnn.giveup = 100
dnn.giveup_warm = 100
dnn.warm = 1
pool.on = 1
{regions_line}
cut.side = 0
cut.zone = 1
cut.warmy = 1
cut.rounds = 12
cut.iters = 200
cut.freeze = 0
cut.cp = 100:1000
cut.cp_iters = {cp_iters}
cut.stall = 0
cut.giveup =
dnn.retry = 1
{accel_lines}

[qpb qpb150]
qpb.kind = qp-param
qpb.fw = 150
qpb.fw_giveup = 100
qpb.param_step = 30

[branch r9]
rule = 9
lookahead_fw = 25
candidates = 10

[block d0]
when = depth 0:5
branch = r9
bounds = qpb150, dnn

[block rest]
branch = r9
bounds = qpb150
"""


def find_regions(name):
    cands = list((ROOT / "experiments").rglob(f"{name}*.txt")) + list(
        (ROOT / "infra").rglob(f"{name}*.regions")
    )
    for p in sorted(cands):
        if "comb" in p.name or p.suffix == ".regions":
            return p
    return None


def parse_hist(dnn_line):
    parts = dnn_line.split(" | ")
    cut_fields = {}
    hist = {}
    for p in parts:
        if p.startswith("cut 1 "):
            toks = p.split()
            cut_fields = dict(zip(toks[::2], toks[1::2]))
        elif p.startswith("hist "):
            for item in p.split()[1:]:
                it, lb = item.split(":")
                hist[int(it)] = float(lb)
    return cut_fields, hist


def main():
    solver = ROOT / "latest/bnbdrv"
    env_base = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env_base.update(
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
        QAP_DNN_TRACE_HIST="1",
    )

    # Use ub slightly above optimum so root / depth-1 runs full 1000 CP iterations without early fathom
    targets = [
        ("tai25b_root", "tai25b", 344355646, "-", 0, 1000),
        ("tai30b_root", "tai30b", 637117113, "-", 0, 1000),
        ("tai35b_root", "tai35b", 283315445, "-", 0, 1000),
        ("tai35b_d1", "tai35b", 283315445, "19:26", 1, 1000),
    ]

    import sys
    only = set(sys.argv[1:])
    if not only:
        print("=== Paired CP-ADMM Trajectory Test: plain_cp (pilot.par) vs accel_cp (tai50b_cp stack) ===", flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        for label, inst, opt, fixes, depth, cp_iters in targets:
            reg = find_regions(inst)
            reg_line = f"cut.regions = {reg}" if reg else ""
            ub = int(opt * 1.05)  # +5% ceiling so both arms run full 1,000 CP steps unclipped
            for arm in ("plain_cp", "accel_cp"):
                if only and label not in only and f"{label}:{arm}" not in only:
                    continue
                accel = (
                    f"cut.cp_sweeps = 2:1\ncut.cp_extrap = 100:1:30:2\n"
                    f"cut.cp_wc_gap = {int(0.0005 * opt)}\ncut.cp_lazycert = 1"
                    if arm == "accel_cp"
                    else ""
                )
                par = tdir / f"{label}_{arm}.par"
                par.write_text(
                    TEMPLATE.format(
                        gu_zone="0.003" if arm == "accel_cp" else "0",
                        regions_line=reg_line,
                        cp_iters=cp_iters,
                        accel_lines=accel,
                    )
                )
                dnn_tr = tdir / f"{label}_{arm}.dnn"
                node_tr = tdir / f"{label}_{arm}.nodes"
                state_out = tdir / f"{label}_{arm}.state"
                env = dict(env_base, QAP_DNN_TRACE=str(dnn_tr), QAP_NODE_TRACE=str(node_tr))
                cmd = [
                    str(solver),
                    "-p",
                    str(par),
                    "-u",
                    str(ub),
                    "-d",
                    str(depth),
                    "-o",
                    str(state_out),
                ]
                if fixes != "-":
                    cmd.extend(["-F", fixes])
                cmd.append(str(ROOT / f"qaplib/{inst}.dat"))
                subprocess.run(cmd, cwd=ROOT / "latest", env=env, capture_output=True, text=True, check=True)
                dnn_line = dnn_tr.read_text().strip().splitlines()[-1]
                cut_f, hist = parse_hist(dnn_line)
                best_lb = float(cut_f["best"])
                cpu_s = float(cut_f["cpu"])
                pts = " ".join(
                    f"it{k}={hist.get(k, float('nan')):.0f}"
                    for k in (100, 250, 500, 750, 1000)
                    if k in hist
                )
                print(
                    f"{label:12s} | {arm:8s} | reg={'comb' if reg else 'pref'} | "
                    f"exit_lb={best_lb:12.1f} (gap_to_opt={opt - best_lb:10.1f}) | "
                    f"cp_cpu={cpu_s:6.2f}s | {pts}",
                    flush=True,
                )


if __name__ == "__main__":
    main()
