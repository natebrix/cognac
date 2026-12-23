#!/usr/bin/env python3
"""Validity of the rows of four or more members (cut.hyper) by enumeration.

  python3 -I validity.py SOLVER WORKDIR [--n 8] [--count 200] [--seed 1] [--hyper 100:6]

For each small instance (random, and clustered like the tai-b instances: locations in two or three
clumps, heavy-tailed asymmetric flows) every permutation is enumerated. The solver then runs with
short DNN solves, a cut phase at every node, the pool handed down and cut.hyper on, incumbent =
optimum + 1, and must
  * end on the optimum (a row that cut off an optimal permutation would lose it), and
  * at every node of its DNN trace report certified bounds (first solve with the inherited pool,
    cut phase) no greater than that node's own optimum, the minimum over the permutations that
    agree with its fixes. This is what tests the child rule: an inherited row with a wrong k is an
    invalid inequality at the child, and its frozen term can lift the child's bound above its optimum.
QAP_DNN_POOL_CHECK=50 also evaluates each assembled pool term on 50 random permutations (abort if positive).
"""
import argparse
import itertools
import os
import re
import subprocess
import sys
import numpy as np

PAR = """[settings]
dnn.gamma1 = 1.0
dnn.gamma = 1.0
dnn.cheb = 3
dnn.tight_lam = 2
dnn.beta = 0.21
dnn.refresh = 120
dnn.warm_y = 2
dnn.ext = 20
dnn.gu_zone = 0
ship.bits = 64
dnn.beta_sched = w=0.36,wc=2.88
dnn.maxgap = 1
dnn.giveup = {giveup}
dnn.giveup_warm = {giveup}
dnn.warm = 1
pool.on = 1
{regions}cut.side = 0
cut.zone = 1
cut.warmy = 1
cut.stall = 0
cut.cp = 5:100
cut.cp_iters = {cp_iters}
{hyper}
[qpb qpb1]
qpb.kind = qp-param
qpb.fw = 1
qpb.fw_giveup = 1
qpb.param_step = 30

[branch r2]
rule = 2

[block all]
branch = r2
bounds = qpb1, dnn
"""


def instance(rng, n, kind):
    if kind == "clustered":
        k = int(rng.integers(2, 4))
        centres = rng.uniform(0, 1000, size=(k, 2))
        lab = np.sort(rng.integers(0, k, size=n))
        xy = centres[lab] + rng.normal(0, 25, size=(n, 2))
        A = np.rint(np.sqrt(((xy[:, None, :] - xy[None, :, :])**2).sum(-1))).astype(np.int64)
        B = np.rint(np.exp(rng.uniform(0, 9, size=(n, n)))).astype(np.int64) * (rng.random((n, n)) < 0.7)
        regions = [list(np.where(lab == c)[0]) for c in range(k)]
        regions += [list(range(t)) for t in range(2, n - 1)]
    else:
        A = rng.integers(0, 30, size=(n, n)); A = A + A.T
        B = rng.integers(0, 30, size=(n, n)) * (rng.random((n, n)) < 0.8)
        regions = []
    np.fill_diagonal(A, 0); np.fill_diagonal(B, 0)
    return A.astype(np.int64), B.astype(np.int64), regions


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("solver"); ap.add_argument("work")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--count", type=int, default=200)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hyper", default="100:6")
    ap.add_argument("--giveup", type=int, default=10)
    ap.add_argument("--cp_iters", type=int, default=30)
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    n = a.n
    perms = np.array(list(itertools.permutations(range(n))), dtype=np.int64)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", QAP_DNN_POOL_CHECK="50")
    tot = dict(instances=0, nodes=0, pooled=0, phases=0, rows=0, active=0, kept_rows=0, fail=0)
    worst = -np.inf
    for t in range(a.count):
        kind = "clustered" if t % 2 == 0 else "random"
        A, B, regions = instance(rng, n, kind)
        # cost(p) = sum_ij A[i][j] B[p[i]][p[j]], the solver's (checked below: it must end on the optimum)
        cost = np.zeros(len(perms), dtype=np.int64)
        for i in range(n):
            for j in range(n):
                if A[i, j]:
                    cost += A[i, j] * B[perms[:, i], perms[:, j]]
        opt = int(cost.min())
        stem = os.path.join(a.work, f"v{n}_{t}")
        with open(stem + ".dat", "w") as f:
            f.write(f"{n}\n\n" + "\n".join(" ".join(map(str, r)) for r in A) + "\n\n" + "\n".join(" ".join(map(str, r)) for r in B) + "\n")
        reg = ""
        if regions:
            with open(stem + ".regions", "w") as f:
                f.write("\n".join(" ".join(map(str, r)) for r in regions) + "\n")
            reg = f"cut.regions = {stem}.regions\n"
        with open(stem + ".par", "w") as f:
            f.write(PAR.format(giveup=a.giveup, cp_iters=a.cp_iters, regions=reg,
                               hyper=f"cut.hyper = {a.hyper}\n" if a.hyper else ""))
        for x in (".dnn", ".log"):
            if os.path.exists(stem + x):
                os.remove(stem + x)
        r = subprocess.run([a.solver, "-p", stem + ".par", "-u", str(opt + 1), stem + ".dat"], cwd=os.path.dirname(a.solver),
                           env=dict(env, QAP_DNN_TRACE=stem + ".dnn"), capture_output=True, text=True)
        open(stem + ".log", "w").write(r.stdout + r.stderr)
        found = re.findall(r"New objective value: *(-?\d+)", r.stdout)
        bad = []
        if r.returncode != 0:
            bad.append(f"exit {r.returncode}")
        if not found or int(found[-1]) != opt:
            bad.append(f"ended on {found[-1] if found else 'no solution'}, optimum {opt}")
        tot["instances"] += 1
        if os.path.exists(stem + ".dnn"):
            for line in open(stem + ".dnn"):
                m = re.search(r"fixes((?: \d+:\d+)*) \| first lb (\S+) .* pool (\d) kept (\d+)", line)
                if not m:
                    continue
                mask = np.ones(len(perms), dtype=bool)
                for fx in m.group(1).split():
                    i, v = map(int, fx.split(":"))
                    mask &= perms[:, i] == v
                node_opt = int(cost[mask].min())
                vals = [float(m.group(2))]
                c = re.search(r"\| cut 1 best (\S+)", line)
                if c:
                    vals.append(float(c.group(1))); tot["phases"] += 1
                h = re.search(r" hyper (\d+) (?:hyper_)?active (\d+)", line)
                if h:
                    tot["rows"] += int(h.group(1)); tot["active"] += int(h.group(2))
                k = re.search(r" kept4 (\d+)", line)
                if k:
                    tot["kept_rows"] += int(k.group(1))
                tot["nodes"] += 1; tot["pooled"] += int(m.group(3))
                for v in vals:
                    if np.isfinite(v):
                        worst = max(worst, (v - node_opt)/max(1, abs(opt)))
                        if v > node_opt + 1e-6*max(1, abs(opt)):
                            bad.append(f"node [{m.group(1).strip()}] bound {v} above its optimum {node_opt}")
        if bad:
            tot["fail"] += 1
            print(f"FAIL {stem} ({kind}): " + "; ".join(bad[:3]), flush=True)
    print(f"n {n} hyper '{a.hyper}': {tot['instances']} instances, {tot['fail']} failures; DNN nodes {tot['nodes']} "
          f"(with an inherited pool {tot['pooled']}), cut phases {tot['phases']}, rows of 4+ members separated {tot['rows']}, "
          f"active at a phase's end {tot['active']}, inherited by a node {tot['kept_rows']}; "
          f"largest (bound - node optimum)/optimum {worst:.3e}")
    return 1 if tot["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
