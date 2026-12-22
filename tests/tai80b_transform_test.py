"""Integration and soundness tests for the tai80b_transform features:
- cut.clusters validation (file disjointness, auto:K, cut.clusters.hash)
- Extended cuts (cross-cluster triangles + 5-point hypermetrics + reg 5-point)
  verified against brute-force enumeration on both cut.side=0 and cut.side=1
  with pool inheritance (QAP_DNN_POOL_CHECK), cp_extrap + cp_lazycert,
  dnn.cheb_adapt=2, cut.warm_basis=1, and cut.rc_compact=1
- QAP_BLAS_THREADS setting
- Exact tai25b full solve with all transform features enabled
- Slimmed Work peak RSS check on tai40b
"""
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile

from brute_force import DEFAULT_SOLVER, make_instance, write_dat
from rcbound_integration import check_tree, enumerate_all

REPO = Path(__file__).resolve().parent.parent
SOLVER = str(REPO / "latest" / "bnbdrv")
BASE_ENV = dict(
    os.environ,
    OMP_NUM_THREADS="1",
    OPENBLAS_NUM_THREADS="1",
    VECLIB_MAXIMUM_THREADS="1",
)

EXT_PAR = """\
[settings]
dnn.gamma1 = 1.0
dnn.gamma = 1.0
dnn.cheb = 3
dnn.cheb_adapt = 2
dnn.tight_lam = 2
dnn.beta = 0.21
dnn.refresh = 240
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
cut.clusters = {clusters}
cut.cc = {cc}
cut.pent = {pent}
cut.side = {side}
cut.zone = 1
cut.warmy = 1
cut.xbar = 1
cut.warm_basis = 1
cut.rounds = 12
cut.iters = 200
cut.freeze = 0
cut.cp = {cp}
cut.cp_iters = {cp_iters}
cut.cp_sweeps = 2:1
cut.cp_extrap = {cp_extrap}
cut.cp_lazycert = 1
cut.cp_wc_deficit = 0.003
cut.rc_compact = 1
cut.stall = 0
dnn.retry = 1

[qpb qpb100]
qpb.kind = qp-param
qpb.fw = 100
qpb.fw_giveup = 50
qpb.param_step = 30

[branch r9]
rule = 9
lookahead_fw = 25
candidates = 5

[block d0]
when = depth 0
branch = r9
bounds = qpb100, dnn

[block rest]
branch = r9
bounds = qpb100, dnn
"""


def test_clusters_validation(tmp: Path):
    # 1. tai80b_transform.par prints non-empty cut.clusters.hash
    out = subprocess.check_output(
        [SOLVER, "-p", str(REPO / "infra/phase1/recipes/tai80b_transform.par"), "--print-settings"],
        cwd=REPO / "latest",
        env=BASE_ENV,
        text=True,
    )
    m = re.search(r"setting cut\.clusters\.hash (\S+)", out)
    assert m and m.group(1) != '""' and len(m.group(1)) == 16, f"bad cut.clusters.hash: {m}"

    # 2. Overlapping cluster file must fail with exit code 2
    bad_cl = tmp / "overlap.cl"
    bad_cl.write_text("0 1 2\n2 3 4\n")
    reg = tmp / "r.txt"
    reg.write_text("0 1\n2 3\n")
    par = tmp / "overlap.par"
    par.write_text(
        EXT_PAR.format(
            regions=reg, clusters=bad_cl, cc="100:50", pent=50, side=0,
            cp="50:200", cp_iters=100, cp_extrap="50:1:20:2",
        )
    )
    p = subprocess.run(
        [SOLVER, "-p", str(par), "-d", "0", str(REPO / "qaplib/nug12.dat")],
        cwd=tmp, env=BASE_ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    assert p.returncode == 2 and "overlap" in p.stdout.lower(), p.stdout

    # 3. auto:1 must fail with exit code 2
    par2 = tmp / "badauto.par"
    par2.write_text(
        EXT_PAR.format(
            regions=reg, clusters="auto:1", cc="100:50", pent=50, side=0,
            cp="50:200", cp_iters=100, cp_extrap="50:1:20:2",
        )
    )
    p2 = subprocess.run(
        [SOLVER, "-p", str(par2), "--print-settings"],
        cwd=tmp, env=BASE_ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    assert p2.returncode == 2 and "auto:K" in p2.stdout, p2.stdout
    print("PASS test_clusters_validation")


def test_bruteforce_both_sides(tmp: Path):
    # Verify exact bound soundness on all nodes for both cut.side=0 and cut.side=1
    coords = (0, 2, 4, 15, 17, 19, 35, 38)  # 3 natural clusters on n=8
    a = [[abs(i - j) for j in coords] for i in coords]
    _, b, _ = make_instance("asymB", 8, random.Random(42))
    costs = enumerate_all(a, b, None)
    opt = min(costs.values())
    dat = tmp / "clustered8.dat"
    write_dat(dat, a, b, None)
    reg = tmp / "regions8.txt"
    reg.write_text("0 1 2\n3 4 5\n6 7\n0 1 2 3 4 5\n")
    for side in (0, 1):
        sub = tmp / f"side{side}"
        sub.mkdir()
        par = sub / "test.par"
        par.write_text(
            EXT_PAR.format(
                regions=reg, clusters="auto:3", cc="200:100", pent=100, side=side,
                cp="25:200", cp_iters=100, cp_extrap="40:1:20:2",
            )
        )
        env = dict(
            BASE_ENV,
            QAP_NODE_TRACE=str(sub / "nodes"),
            QAP_DNN_POOL_CHECK="200",
        )
        out = subprocess.check_output(
            [SOLVER, "-p", str(par), "-u", str(opt + 10000), "-s", "none.sym", str(dat)],
            cwd=sub, env=env, text=True,
        )
        found = re.findall(r"New objective value:\s*([-0-9.eE+]+)", out)
        assert "---- RESULTS ----" in out and found and float(found[-1]) == opt, (
            f"side={side} got {found} != {opt}\n{out[-1200:]}"
        )
        check_tree((sub / "nodes").read_text(), costs)
    print("PASS test_bruteforce_both_sides (n=8, side=0 and side=1, QAP_DNN_POOL_CHECK=200)")


def test_blas_threads_setting(tmp: Path):
    env = dict(BASE_ENV, QAP_BLAS_THREADS="2")
    out = subprocess.check_output(
        [SOLVER, "-p", str(REPO / "infra/phase1/recipes/tai80b_transform.par"), "--print-settings"],
        cwd=REPO / "latest", env=env, text=True,
    )
    assert "setting QAP_BLAS_THREADS 2 env run" in out, out
    print("PASS test_blas_threads_setting")


def test_tai25b_exact_solve(tmp: Path):
    par = tmp / "t25_transform.par"
    par.write_text(
        EXT_PAR.format(
            regions=REPO / "experiments/bound_lab/regions/regions/tai25b.comb.txt",
            clusters="auto:3", cc="1000:500", pent=500, side=0,
            cp="100:1000", cp_iters=400, cp_extrap="100:1:30:2",
        )
    )
    env = dict(BASE_ENV, QAP_DNN_POOL_CHECK="500")
    out = subprocess.check_output(
        [SOLVER, "-p", str(par), "-u", "344355647", str(REPO / "qaplib/tai25b.dat")],
        cwd=tmp, env=env, text=True,
    )
    found = re.findall(r"New objective value:\s*([-0-9.eE+]+)", out)
    assert "---- RESULTS ----" in out and found and float(found[-1]) == 344355646.0, out[-1200:]
    nodes_m = re.search(r"Nodes:\s*([^\n]+)", out)
    time_m = re.search(r"Total Time:\s*([^\n]+)", out)
    print(f"PASS test_tai25b_exact_solve (opt=344355646, QAP_DNN_POOL_CHECK=500, Nodes: {nodes_m.group(1) if nodes_m else '?'}, Time: {time_m.group(1) if time_m else '?'})")


def test_tai40b_slim_rss(tmp: Path):
    # 1. Core slimmed Work + bnb.C RSS without cp_extrap/cp_lazycert extra buffers
    par_base = tmp / "t40_rss_base.par"
    par_base.write_text(
        EXT_PAR.format(
            regions=REPO / "experiments/bound_lab/regions/regions/tai40b.comb.txt",
            clusters="auto:4", cc="1000:500", pent=500, side=0,
            cp="50:1000", cp_iters=20, cp_extrap="",
        ).replace("cut.cp_lazycert = 1", "cut.cp_lazycert = 0")
    )
    p0 = subprocess.Popen(
        [SOLVER, "-p", str(par_base), "-d", "0", "-u", "637250949", str(REPO / "qaplib/tai40b.dat")],
        cwd=tmp, env=BASE_ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    out0 = p0.stdout.read()
    _, status0, rusage0 = os.wait4(p0.pid, 0)
    assert os.waitstatus_to_exitcode(status0) == 0, out0[-1000:]
    rss0 = rusage0.ru_maxrss / 1024.0
    assert rss0 < 260.0, f"tai40b base slim RSS {rss0:.1f} MiB exceeded 260 MiB (unslimmed ~460 MiB)"

    # 2. Full transform (adds lz_Z + 3 cp_extrap mode-2 buffers = +78 MiB at m=40)
    par = tmp / "t40_rss.par"
    par.write_text(
        EXT_PAR.format(
            regions=REPO / "experiments/bound_lab/regions/regions/tai40b.comb.txt",
            clusters="auto:4", cc="1000:500", pent=500, side=0,
            cp="50:1000", cp_iters=100, cp_extrap="50:1:20:2",
        )
    )
    p = subprocess.Popen(
        [SOLVER, "-p", str(par), "-d", "0", "-u", "637250949", str(REPO / "qaplib/tai40b.dat")],
        cwd=tmp, env=BASE_ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    out = p.stdout.read()
    _, status, rusage = os.wait4(p.pid, 0)
    rc = os.waitstatus_to_exitcode(status)
    rss_mb = rusage.ru_maxrss / 1024.0
    assert rc == 0, out[-1000:]
    assert rss_mb < 350.0, f"tai40b full-transform RSS {rss_mb:.1f} MiB exceeded 350 MiB budget"
    print(f"PASS test_tai40b_slim_rss (base slim {rss0:.1f} MiB < 260, full transform {rss_mb:.1f} MiB < 350)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        test_clusters_validation(tmp)
        test_bruteforce_both_sides(tmp)
        test_blas_threads_setting(tmp)
        test_tai25b_exact_solve(tmp)
        test_tai40b_slim_rss(tmp)
    print("ALL tai80b_transform tests PASSED")
