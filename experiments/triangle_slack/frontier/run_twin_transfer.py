#!/usr/bin/env python3
"""Build and run the RCBound::transfer twin-node certificate transfer benchmark.

1. Replays all 9 archived tai60b .pool.rc.gz handover certificates (m = 21, 25, 30, 40)
   transferred across the historical 44:45,43:58 <-> 44:58,43:45 twin root swap,
   cross-referenced against tai60b-live and tai60b-261205 node traces.
2. Runs live paired depth-2 twin grandchild solves (i:x,j:y <-> i:y,j:x) on
   tai25b (m = 23) and tai30b (m = 28), comparing <0.2 ms RCBound::transfer
   against an independent DNN + CP-ADMM solve on the target twin node.
"""

import csv
import gzip
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def read_dat(path):
    toks = list(map(int, path.read_text().split()))
    n = toks[0]
    assert len(toks) == 1 + 2 * n * n
    a = [toks[1 + i * n : 1 + (i + 1) * n] for i in range(n)]
    off = 1 + n * n
    b = [toks[off + i * n : off + (i + 1) * n] for i in range(n)]
    return n, a, b


def reduced_qap(n, dist, flow, pairs):
    fixed = dict(pairs)
    rows = [i for i in range(n) if i not in fixed]
    cols = [j for j in range(n) if j not in fixed.values()]
    shift = 0
    for i1, j1 in pairs:
        for i2, j2 in pairs:
            shift += dist[i1][i2] * flow[j1][j2]
    # C[r_local][c_local] in standard (A_row, B_col) convention
    m = len(rows)
    C = [[0] * m for _ in range(m)]
    for ri, r in enumerate(rows):
        for ci, c in enumerate(cols):
            s = 0
            for rf, cf in pairs:
                s += dist[r][rf] * flow[c][cf] + dist[rf][r] * flow[cf][c]
            C[ri][ci] = s
    A_sub = [[dist[r1][r2] for r2 in rows] for r1 in rows]
    B_sub = [[flow[c1][c2] for c2 in cols] for c1 in cols]
    return m, rows, cols, A_sub, B_sub, C, shift


def parse_kv(line):
    toks = line.split()
    return dict(zip(toks[::2], toks[1::2]))


def load_trace_by_set(run_dir):
    out = {}
    p = run_dir / "nodes.txt.gz"
    if not p.exists():
        return out
    with gzip.open(p, "rt") as f:
        for line in f:
            t = line.split()
            if not t or t[0] != "node" or t[2] == "-":
                continue
            key = frozenset(tuple(map(int, x.split(":"))) for x in t[2].split(","))
            out[key] = t
    return out


def build_binary(build_dir):
    header = (ROOT / "latest/rcbound.h").read_text()
    assert "private:" in header
    patched = header.replace(
        "private:",
        "public: // scratch access for archived .rc.gz loader\n",
        1,
    )
    (build_dir / "rcbound.h").write_text(patched)
    (build_dir / "rcbound.C").write_text((ROOT / "latest/rcbound.C").read_text())
    objs = [
        str(ROOT / "latest" / f"{name}.o")
        for name in (
            "qap",
            "assign",
            "mat",
            "linalg",
            "util",
            "settings",
            "dnn",
            "dnncut",
            "amx_gemm",
            "symeig",
        )
    ]
    bin_path = build_dir / "twin_transfer"
    cmd = [
        "g++",
        "-O3",
        "-march=native",
        "-ffp-contract=off",
        "-std=gnu++17",
        "-DHAVE_DNN",
        "-I",
        str(build_dir),
        "-I",
        str(ROOT / "latest"),
        str(HERE / "twin_transfer.C"),
        *objs,
        "-o",
        str(bin_path),
        "-lm",
        "-l:liblapack.so.3",
        "-l:libblas.so.3",
    ]
    subprocess.run(cmd, check=True)
    return bin_path


def run_tai60b_archived(bin_path):
    print("=== Part 1: Full Two-Level Certificate Transfer on All 9 Archived tai60b Certificates ===")
    n, dist, flow = read_dat(ROOT / "qaplib/tai60b.dat")
    live_nodes = load_trace_by_set(ROOT / "infra/phase1/runs/tai60b-live")
    old_nodes = load_trace_by_set(ROOT / "infra/phase1/runs/tai60b-261205")

    sol_toks = list(map(int, (ROOT / "QAPSOLN/tai60b.sln").read_text().split()))
    opt_perm = [x - 1 for x in sol_toks[2 : 2 + n]]

    rows_out = []
    for suite in ("warm", "heldout"):
        sdir = ROOT / "experiments/triangle_slack" / suite
        with (sdir / "cases.csv").open() as f:
            cases = list(csv.DictReader(f))
        for case in cases:
            if case["instance"] != "tai60b":
                continue
            tag = case["tag"]
            log_path = sdir / "data" / f"{tag}.log"
            if not log_path.exists():
                # warm/heldout logs live in sdir / "logs" or sdir / "data"
                alt = [p for p in sdir.rglob(f"{tag}.log")]
                if not alt:
                    continue
                log_path = alt[0]
            log_text = log_path.read_text()
            head = parse_kv(log_text.split("PARENT ")[1].splitlines()[0])
            cutoff = float(head["cutoff"])
            goal = math.floor(cutoff) + 1

            for child in case["children"].split(","):
                rc_gz = sdir / "data" / f"{tag}.{child.replace(':', '-')}.pool.rc.gz"
                if not rc_gz.exists():
                    continue
                block = log_text.split("CHILD-SPEC " + child + "\n")[1].split("CHILD-SPEC ")[0]
                frozen = parse_kv(block.split("FROZEN " + child + " ")[1].splitlines()[0])
                info = parse_kv(block.split("RESIDUAL ")[1].splitlines()[0])
                chk = parse_kv("CHECK " + block.split("CHECK ")[1].splitlines()[0])
                base_P = max(float(head["best"]), float(frozen["bound"]), float(chk["best"]))
                shift_c = float(info["shift"])
                margin = float(info["margin"])
                poly = float(info["poly"])
                offset_P = math.floor(shift_c - margin - 1.0)

                pairs_P = [
                    tuple(map(int, x.split(":")))
                    for x in (case["parent"] + "," + child).split(",")
                ]
                set_P = set(pairs_P)
                if {(44, 45), (43, 58)} <= set_P:
                    set_Q = (set_P - {(44, 45), (43, 58)}) | {(44, 58), (43, 45)}
                    direction = "44:45,43:58 -> 44:58,43:45"
                elif {(44, 58), (43, 45)} <= set_P:
                    set_Q = (set_P - {(44, 58), (43, 45)}) | {(44, 45), (43, 58)}
                    direction = "44:58,43:45 -> 44:45,43:58"
                else:
                    continue
                pairs_Q = sorted(set_Q)
                q_on_opt = all(opt_perm[r] == c for r, c in pairs_Q)

                m, free_r, free_c, A_sub, B_sub, CP, sP = reduced_qap(n, dist, flow, pairs_P)
                mQ, free_rQ, free_cQ, AQ, BQ, CQ, sQ = reduced_qap(n, dist, flow, pairs_Q)
                assert m == mQ and free_r == free_rQ and free_c == free_cQ
                assert A_sub == AQ and B_sub == BQ

                # Find historical branching line on Q (or P if Q closed before branching)
                fset_Q = frozenset(set_Q)
                fset_P = frozenset(set_P)
                hist_Q_live = live_nodes.get(fset_Q)
                hist_Q_old = old_nodes.get(fset_Q)
                line_str = "-"
                for cand in (hist_Q_live, hist_Q_old, live_nodes.get(fset_P), old_nodes.get(fset_P)):
                    if cand and cand[7] == "B" and cand[9] != "-":
                        line_str = cand[9]
                        break
                line_is_row, line_idx = -1, -1
                if line_str != "-":
                    orig_idx = int(line_str[1:])
                    if line_str[0] == "r" and orig_idx in free_r:
                        line_is_row = 1
                        line_idx = free_r.index(orig_idx)
                    elif line_str[0] == "c" and orig_idx in free_c:
                        line_is_row = 0
                        line_idx = free_c.index(orig_idx)

                with gzip.open(rc_gz, "rt") as gz:
                    rc_payload = gz.read()

                def mat_str(M):
                    return "\n".join(" ".join(map(str, row)) for row in M)

                inp = "\n".join(
                    [
                        f"{m} {offset_P} {goal} {poly:.17g} {base_P:.17g} {sP} {sQ} {line_is_row} {line_idx}",
                        mat_str(B_sub),
                        mat_str(A_sub),
                        mat_str(CP),
                        mat_str(CQ),
                        rc_payload.strip(),
                    ]
                ) + "\n"

                out = subprocess.check_output([str(bin_path), "cached"], input=inp.encode()).decode().strip()
                q_live_info = (
                    f"{hist_Q_live[7]}({hist_Q_live[11]}s,kids={hist_Q_live[10]})"
                    if hist_Q_live
                    else "absent"
                )
                q_old_info = (
                    f"{hist_Q_old[7]}({hist_Q_old[11]}s,kids={hist_Q_old[10]})"
                    if hist_Q_old
                    else "absent"
                )
                print(f"{tag}.{child} ({direction}, opt_on_Q={q_on_opt}) | Q_in_live={q_live_info} Q_in_261205={q_old_info}", flush=True)
                print(f"  {out}", flush=True)
                rows_out.append((f"{tag}.{child}", m, direction, q_on_opt, q_live_info, q_old_info, out))
    return rows_out


def run_live_twins(bin_path):
    print("\n=== Part 2: Live Depth-2 Twin Grandchild Transfer (tai25b & tai30b) ===")
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
    )
    trials = [
        # tai25b optimum = 344355646; test swapped depth-2 prefix 0:3,1:14 <-> 0:14,1:3
        (
            "tai25b (depth-2 swap 0:3,1:14 -> 0:14,1:3)",
            ROOT / "qaplib/tai25b.dat",
            "-",
            "344355646.05",
            "400",
            "0:3,1:14",
            "0:14,1:3",
        ),
        # tai25b depth-3 twin swap 0:3,1:14,2:9 <-> 0:3,1:9,2:14
        (
            "tai25b (depth-3 swap 0:3,1:14,2:9 -> 0:3,1:9,2:14)",
            ROOT / "qaplib/tai25b.dat",
            "-",
            "344355646.05",
            "400",
            "0:3,1:14,2:9",
            "0:3,1:9,2:14",
        ),
        # tai30b optimum = 637117113; test swapped prefix 18:27,20:11 <-> 18:11,20:27
        (
            "tai30b (depth-2 swap 18:27,20:11 -> 18:11,20:27)",
            ROOT / "qaplib/tai30b.dat",
            "-",
            "637117113.05",
            "400",
            "18:27,20:11",
            "18:11,20:27",
        ),
    ]
    for label, dat, reg, cutoff, iters, fp, fq in trials:
        out = subprocess.check_output(
            [str(bin_path), "live", str(dat), reg, cutoff, iters, fp, fq],
            env=env,
        ).decode()
        for ln in out.splitlines():
            if ln.startswith("LIVE "):
                print(f"{label}:\n  {ln}", flush=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        bin_path = build_binary(Path(tmp))
        run_tai60b_archived(bin_path)
        run_live_twins(bin_path)


if __name__ == "__main__":
    main()
