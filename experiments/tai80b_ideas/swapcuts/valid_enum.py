#!/usr/bin/env python3
"""Interchange rows (cut.swap) against full enumeration on small instances.

  python3 valid_enum.py --solver /path/to/patched/bnbdrv [--count 30] [--sizes 7-8] [--rc] [--eff E]

The rows are optimality cuts, so a priced bound may exceed a node's own minimum; what must hold:

  * the run ends on the true optimum (incumbent optimum + 1, and no incumbent at all);
  * every traced bound (first solve, cut phase) of a node that holds a global optimum is at most
    the optimum;
  * every branched node keeps the child of each global optimum it holds that is within its cutoff.

It also counts what shows the rows at work: phases with rows, rows with a multiplier, and nodes
whose traced bound is above the node's own minimum (impossible for a valid inequality).
Families: tests/brute_force.py's (grid, ties, asymB, linear), `cluster` (tai-b-like: clustered
points, asymmetric flows of mixed magnitude) and `diag` (asymmetric B, nonzero diagonals in both
matrices, a linear term). --rc adds the reduced-cost searches (tests/rcbound_integration.py's keys).
"""
import argparse
import os
import random
import re
import subprocess
import sys
import tempfile
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from brute_force import make_instance, write_dat  # noqa: E402

PARAMS = """[settings]
dnn.giveup = 10
dnn.gap_ratio = 0.00001
dnn.gu_zone = 0
dnn.warm = 1
cut.zone = 1
cut.side = {side}
cut.cp_iters = {cp}
cut.cp = 10:100
cut.warmy = 1
pool.on = 1
cut.swap = {swap}
{extra}
[qpb q]
qpb.kind = qp-param
qpb.fw = 10
qpb.fw_giveup = 5
qpb.param_step = 5

[branch b]
rule = 2

[block every]
branch = b
bounds = q, dnn
"""
RC = "cut.rc_nodes = 200\ncut.rc_child_nodes = 50\ncut.rc_probe_nodes = 50\ncut.rc_frozen_nodes = 50\n"


def instance(family, n, rng):
    if family == "cluster":
        k = rng.randint(2, 3)
        centres = [(rng.randint(0, 300), rng.randint(0, 300)) for _ in range(k)]
        pts = [(c[0] + rng.randint(-12, 12), c[1] + rng.randint(-12, 12)) for c in (rng.choice(centres) for _ in range(n))]
        A = [[round(((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5) for q in pts] for p in pts]
        B = [[0 if i == j or rng.random() < 0.4 else int(10 ** rng.uniform(0, 3)) for j in range(n)] for i in range(n)]
        return A, B, None
    if family == "diag":
        A = [[rng.randint(0, 9) for _ in range(n)] for _ in range(n)]
        A = [[A[min(i, j)][max(i, j)] for j in range(n)] for i in range(n)]
        B = [[rng.randint(0, 9) for _ in range(n)] for _ in range(n)]
        C = [[rng.randint(0, 20) for _ in range(n)] for _ in range(n)]
        return A, B, C
    return make_instance(family, n, rng)


def enumerate_all(a, b, c):
    def score(p):
        q = sum(a[i][j] * b[x][y] for i, x in enumerate(p) for j, y in enumerate(p))
        return q + (sum(c[i][x] for i, x in enumerate(p)) if c else 0)
    return {p: score(p) for p in permutations(range(len(a)))}


def pairs(key):
    return () if key == "-" else tuple(tuple(map(int, x.split(":"))) for x in key.split(","))


def run(solver, folder, costs, ub, side, cp, swap, rc, eff=None, hyper=None):
    opt = min(costs.values())
    par = folder / "run.par"
    extra = (RC if rc else "") + (f"cut.swap_eff = {eff}\n" if eff is not None else "")
    extra += f"cut.hyper = {hyper}\n" if hyper else ""
    par.write_text(PARAMS.format(side=side, cp=cp, swap=swap, extra=extra))
    trace, dnn, rct = folder / "nodes", folder / "dnn", folder / "rc"
    for f in (trace, dnn, rct):
        f.write_text("")
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", QAP_NODE_TRACE=str(trace),
               QAP_DNN_TRACE=str(dnn), QAP_DNN_POOL_CHECK="20", QAP_RC_TRACE=str(rct))
    cmd = [str(solver), "-p", str(par), "-s", str(folder / "none.sym")]
    if ub is not None:
        cmd += ["-u", str(ub)]
    r = subprocess.run(cmd + [str(folder / "x.dat")], cwd=solver.parent, env=env, timeout=120, capture_output=True, text=True)
    if r.returncode != 0 or "---- RESULTS ----" not in r.stdout:
        return f"crashed (rc {r.returncode}): {r.stderr[-300:]}", {}
    found = re.findall(r"New objective value:\s*([-0-9.eE+]+)", r.stdout)
    final = float(found[-1]) if found else ub
    stats = dict(nodes=0, phases=0, rows=0, active=0, above_min=0, holds_opt=0, rc_searches=0, rc_with_rows=0, hyper_rows=0)
    if final != opt:
        return f"ended on {final}, optimum {opt}", stats
    rows = [x.split() for x in trace.read_text().splitlines()]
    paths = {pairs(x[2]) for x in rows}
    for x in rows:
        fixed = pairs(x[2])
        inside = [q for p, q in costs.items() if all(p[i] == a for i, a in fixed)]
        low = min(inside)
        stats["nodes"] += 1
        bounds = [float(v) for v in x[4:6] if v != "-"]
        if low == opt:
            stats["holds_opt"] += 1
            if any(v > opt + 1e-4 for v in bounds):
                return f"node {x[2]} holds an optimum ({opt}) and is bounded at {max(bounds)}", stats
        elif any(v > low + 1e-4 for v in bounds):
            stats["above_min"] += 1
        if x[7] != "B" or x[6] == "-":   # (no cutoff: no incumbent yet, nothing was pruned by a bound)
            continue
        k = int(x[9][1:])
        for p, q in costs.items():
            if q == opt and q <= float(x[6]) and all(p[i] == a for i, a in fixed):
                fix = (k, p[k]) if x[9][0] == "r" else (p.index(k), k)
                if (*fixed, fix) not in paths:
                    return f"node {x[2]} lost the child {fix} of an optimum", stats
    priced = set()   # the nodes whose phase ended with a row at a positive multiplier
    for line in dnn.read_text().splitlines():
        m = re.search(r" swap (\d+)/(\d+)", line)
        if m:
            stats["phases"] += 1
            stats["active"] += int(m.group(1))
            stats["rows"] += int(m.group(2))
        m = re.search(r" hyper (\d+) (?:hyper_)?active (\d+)", line)
        if m:
            stats["hyper_rows"] += int(m.group(1))
            if int(m.group(1)):
                priced.add(frozenset(line.split(" | ")[0].split()[5:]))
    for line in rct.read_text().splitlines():   # the reduced-cost searches (QAP_RC_TRACE), and those on a priced certificate
        t = line.split()
        if "fixes" in t:
            stats["rc_searches"] += 1
            stats["rc_with_rows"] += frozenset(t[t.index("fixes") + 1].split(",")) - {"-"} in priced
    return None, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solver", required=True)
    ap.add_argument("--sizes", default="7-8")
    ap.add_argument("--count", type=int, default=30, help="instances per family and size")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--swap", type=int, default=50)
    ap.add_argument("--cp", type=int, default=40)
    ap.add_argument("--rc", action="store_true")
    ap.add_argument("--eff", type=float, help="cut.swap_eff (default: the solver's, 0.01)")
    ap.add_argument("--hyper", help="cut.hyper = K:S as well (the rows of four or more members, in the same phase)")
    ap.add_argument("--families", nargs="+", default=["grid", "ties", "asymB", "linear", "cluster", "diag"])
    args = ap.parse_args()
    solver = Path(args.solver).resolve()
    lo, _, hi = args.sizes.partition("-")
    rng = random.Random(args.seed)
    total = dict(runs=0, nodes=0, phases=0, rows=0, active=0, above_min=0, holds_opt=0, rc_searches=0, rc_with_rows=0, hyper_rows=0)
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for family in args.families:
            fam = dict(total, **{k: 0 for k in total})
            for n in range(int(lo), int(hi or lo) + 1):
                for k in range(args.count):
                    A, B, C = instance(family, n, rng)
                    write_dat(folder / "x.dat", A, B, C)
                    costs = enumerate_all(A, B, C)
                    opt = min(costs.values())
                    for ub in (opt + 1, None):
                        side = (k + (ub is None)) % 2
                        err, stats = run(solver, folder, costs, ub, side, args.cp, args.swap, args.rc, args.eff, args.hyper)
                        fam["runs"] += 1
                        for key, v in stats.items():
                            fam[key] += v
                        if err:
                            failures.append(f"{family} n={n} #{k} ub={ub} side={side}: {err}")
                            (Path.cwd() / f"fail_{family}_{n}_{k}.dat").write_text((folder / "x.dat").read_text())
            print(family, " ".join(f"{k} {v}" for k, v in fam.items()), flush=True)
            for key in total:
                total[key] += fam[key]
    print("total", " ".join(f"{k} {v}" for k, v in total.items()))
    for f in failures[:30]:
        print("FAIL", f)
    print(f"{len(failures)} failures")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
