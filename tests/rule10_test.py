#!/usr/bin/env python3
"""Rules 10 and 11 (the lookahead rules 4 and 9 with the size score, branch.la_exp).

  python3 tests/rule10_test.py [--jobs 4]

 * with every line a candidate the root of nug30 branches on row 23 and the root of tho30 on row 5
   (experiments/branching_lab/ucheap: the rows the score names), and rule 4 on the same candidates takes
   row 0 at nug30, so the nug30 check tells the two scores apart (tho30's does not: both take row 5);
 * a params file that uses rule 10 without branch.la_exp is refused (exit code 2);
 * nug18 under the DNN bound with rule 10 at every level closes at the optimum, serially and through
   bench/parallel.py with the same totals;
 * with "best _ rows" 1 the rule has one row and one column to choose from and still closes;
 * rule 11 (rule 9's marginal lines, the same score) does the same.
"""
import argparse, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAR = os.path.join(ROOT, "bench", "parallel.py")
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
def par(tmp, name, best, settings, rule=10, dnn=None):
    """a params file: `rule` on `best` candidates under QPB (qp-param), the DNN bound at depths `dnn` (A:B) if given,
    and `settings` in [settings]"""
    path = os.path.join(tmp, name)
    text = ("[settings]\n" + "".join(s + "\n" for s in settings) +
            "\n[qpb q]\nqpb.kind = qp-param\nqpb.fw = 150\nqpb.fw_giveup = 100\nqpb.param_step = 30\n"
            f"\n[branch b]\nrule = {rule}\nlookahead_fw = 25\ncandidates = {best}\n")
    if dnn:
        text += f"\n[block with-dnn]\nwhen = depth {dnn}\nbranch = b\nbounds = q, dnn\n"
    with open(path, "w") as f:
        f.write(text + "\n[block rest]\nbranch = b\nbounds = q\n")
    return path


def run(solver, args, env=()):
    r = subprocess.run([solver] + args, cwd=os.path.dirname(solver), capture_output=True, text=True, env=dict(ENV, **dict(env)))
    return r.returncode, r.stdout + r.stderr


def nodes(text):
    m = re.search(r"Nodes:\s*(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", text)
    return tuple(int(x) for x in m.groups()) if m else None


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solver", default=os.path.join(ROOT, "latest", "bnbdrv"))
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    solver = os.path.abspath(args.solver)
    tmp = tempfile.mkdtemp(prefix="qap-rule10-")
    fails = 0

    def check(ok, what):
        nonlocal fails
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")

    allp = par(tmp, "all.par", 99, ["branch.la_exp = 32"])
    rule4 = par(tmp, "rule4.par", 99, ["ship.bits = 64"], rule=4)
    for name, ub, row, pf, what in (("nug30", 6126, "r23", allp, "rule 10"), ("tho30", 149938, "r5", allp, "rule 10"),
                                    ("nug30", 6126, "r0", rule4, "rule 4 (the same candidates and child bounds, its own score)")):
        trace = os.path.join(tmp, name + what[:7].replace(" ", "") + ".root.txt")
        rc, out = run(solver, ["-p", pf, "-s", f"SYM/{name}.sym", "-u", str(ub), "-d", "0",
                               os.path.join(ROOT, "qaplib", name + ".dat")], {"QAP_NODE_TRACE": trace})
        f = open(trace).read().split() if os.path.exists(trace) else []
        check(rc == 0 and len(f) > 9 and f[9] == row, f"{name}'s root, every row, {what}: branches on {f[9] if len(f) > 9 else None} (expected {row})")

    for rule in (10, 11):
        rc, out = run(solver, ["-p", par(tmp, "noexp.par", 99, ["ship.bits = 64"], rule=rule), "-u", "1930", os.path.join(ROOT, "qaplib", "nug18.dat")])
        check(rc == 2 and "branch.la_exp" in out, f"rule {rule} without branch.la_exp: exit code {rc}")

    dnn = ["ship.bits = 64", "dnn.giveup = 20", "dnn.warm = 1", "branch.la_exp = 32"]
    for label, best, rule in (("rule 10, every line", 99, 10), ("rule 10, one row and one column", 1, 10),
                              ("rule 11 (rule 9's lines)", 5, 11)):
        pf = par(tmp, f"dnn{rule}_{best}.par", best, dnn, rule=rule, dnn="1:4")
        rc, out = run(solver, ["-p", pf, "-u", "1930", os.path.join(ROOT, "qaplib", "nug18.dat")])
        n1 = nodes(out)
        best_obj = re.findall(r"New objective value:\s*(\S+)", out)
        check(rc == 0 and n1 is not None and (not best_obj or float(best_obj[-1]) == 1930), f"nug18, {label}: nodes {n1}")
        r = subprocess.run([sys.executable, PAR, os.path.join(ROOT, "qaplib", "nug18.dat"), "--solver", solver, "--jobs", str(args.jobs),
                            "--ub", "1930", "--params", pf], capture_output=True, text=True, env=ENV)
        check(r.returncode == 0 and nodes(r.stdout) == n1, f"nug18, {label}, bench/parallel.py: nodes {nodes(r.stdout)}")

    # Rule 12 (BRANCH_HYBRID_LA): 2-stage hybrid (y_cov + U_dB) lookahead with
    # self-calibrating exponent (branch.la_exp = 0) and 28% loose-QPB fallback.
    p_root = par(tmp, "r12_root.par", 99, ["ship.bits = 64"], rule=12)
    trace = os.path.join(tmp, "nug30_r12.root.txt")
    rc, out = run(solver, ["-p", p_root, "-s", "SYM/nug30.sym", "-u", "6126", "-d", "0",
                           os.path.join(ROOT, "qaplib", "nug30.dat")], {"QAP_NODE_TRACE": trace})
    f = open(trace).read().split() if os.path.exists(trace) else []
    check(rc == 0 and len(f) > 9 and f[9] == "r23",
          f"nug30's root, rule 12 (auto la_exp): branches on {f[9] if len(f) > 9 else None} (expected r23)")

    dnn_auto = ["ship.bits = 64", "dnn.giveup = 20", "dnn.warm = 1", "branch.xbar_lines = 2"]
    pf = par(tmp, "dnn_r12.par", 2, dnn_auto, rule=12, dnn="1:4")
    rc, out = run(solver, ["-p", pf, "-u", "1930", os.path.join(ROOT, "qaplib", "nug18.dat")])
    n1 = nodes(out)
    best_obj = re.findall(r"New objective value:\s*(\S+)", out)
    check(rc == 0 and n1 is not None and (not best_obj or float(best_obj[-1]) == 1930),
          f"nug18, rule 12 (hybrid shortlist + auto LA): nodes {n1}")
    r = subprocess.run([sys.executable, PAR, os.path.join(ROOT, "qaplib", "nug18.dat"), "--solver", solver, "--jobs", str(args.jobs),
                        "--ub", "1930", "--params", pf], capture_output=True, text=True, env=ENV)
    check(r.returncode == 0 and nodes(r.stdout) == n1,
          f"nug18, rule 12 (hybrid shortlist + auto LA), bench/parallel.py: nodes {nodes(r.stdout)}")

    # Pure QPB-only (no DNN): rule 12 closes nug15 cleanly via U_dB shortlist
    pf_qpb = par(tmp, "qpb_r12.par", 2, ["ship.bits = 64"], rule=12)
    rc, out = run(solver, ["-p", pf_qpb, "-u", "1150", os.path.join(ROOT, "qaplib", "nug15.dat")])
    n1 = nodes(out)
    best_obj = re.findall(r"New objective value:\s*(\S+)", out)
    check(rc == 0 and n1 is not None and (not best_obj or float(best_obj[-1]) == 1150),
          f"nug15 QPB-only, rule 12: nodes {n1}")
    # rule 12 sets its own exponent whatever branch.la_exp (set for rule 10 in the same file, as sko42's): the same tree
    pf_qpb32 = par(tmp, "qpb_r12_la32.par", 2, ["ship.bits = 64", "branch.la_exp = 32"], rule=12)
    rc32, out32 = run(solver, ["-p", pf_qpb32, "-u", "1150", os.path.join(ROOT, "qaplib", "nug15.dat")])
    check(rc32 == 0 and n1 is not None and nodes(out32) == n1,
          f"nug15 QPB-only, rule 12 with branch.la_exp = 32: nodes {nodes(out32)}, as without it ({n1})")

    # Loose-QPB fallback: on tai15b (QPB gap > 28%) with DNN, rule 12 with xl=2
    # falls back to rule 9 (xbar xl=1 + 2-step lookahead) at loose nodes and
    # closes cleanly with serial == parallel.
    tai_dnn = ["ship.bits = 64", "dnn.giveup = 40", "dnn.warm = 1"]
    p_t9 = par(tmp, "tai15b_r9.par", 2, tai_dnn + ["branch.xbar_lines = 1"], rule=9, dnn="0:4")
    p_t12 = par(tmp, "tai15b_r12.par", 2, tai_dnn + ["branch.xbar_lines = 2"], rule=12, dnn="0:4")
    t9, t12 = os.path.join(tmp, "tai15b_r9.tr"), os.path.join(tmp, "tai15b_r12.tr")
    rc9, _ = run(solver, ["-p", p_t9, "-u", "51765268", "-d", "0", os.path.join(ROOT, "qaplib", "tai15b.dat")], {"QAP_NODE_TRACE": t9})
    rc12, _ = run(solver, ["-p", p_t12, "-u", "51765268", "-d", "0", os.path.join(ROOT, "qaplib", "tai15b.dat")], {"QAP_NODE_TRACE": t12})
    l9 = open(t9).read().split()[9] if os.path.exists(t9) and len(open(t9).read().split()) > 9 else None
    l12 = open(t12).read().split()[9] if os.path.exists(t12) and len(open(t12).read().split()) > 9 else None
    check(rc9 == 0 and rc12 == 0 and l9 is not None and l12 == l9,
          f"tai15b root (loose QPB): rule 12 xl=2 picks {l12} (matches rule 9 xl=1 {l9})")
    rc_s, out_s = run(solver, ["-p", p_t12, "-u", "51765268", os.path.join(ROOT, "qaplib", "tai15b.dat")])
    n_s = nodes(out_s)
    r_p = subprocess.run([sys.executable, PAR, os.path.join(ROOT, "qaplib", "tai15b.dat"), "--solver", solver,
                          "--jobs", str(args.jobs), "--ub", "51765268", "--params", p_t12],
                         capture_output=True, text=True, env=ENV)
    check(rc_s == 0 and r_p.returncode == 0 and n_s is not None and nodes(r_p.stdout) == n_s,
          f"tai15b, rule 12 loose-QPB fallback, serial == parallel: nodes {n_s} vs {nodes(r_p.stdout)}")

    # Unknown rule (> 12) is rejected at startup (exit code 2, latest/params.C)
    p_bad = par(tmp, "bad_r13.par", 2, ["ship.bits = 64"], rule=13)
    rc_bad, out_bad = run(solver, ["-p", p_bad, "-u", "1150", os.path.join(ROOT, "qaplib", "nug15.dat")])
    check(rc_bad == 2 and "does not exist" in out_bad, f"rule 13 rejected: exit code {rc_bad}")

    print(f"\n{'all rule 10 checks passed' if not fails else f'{fails} rule 10 check(s) FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
