#!/usr/bin/env python3
"""Check DNN strong branching (sb.*, latest/bnb.C).

  python3 tests/sb_test.py [--solver PATH] [--jobs 4]

For each case (an instance, its optimum as the upper bound, a params file whose blocks at depths 0 to 2 or 1 to 3
have strong = an [sb] section):
 * the run ends on the optimum and its statistics have the strong-branching line and table;
 * QAP_SB_TRACE has one line per strong-branching node, and its solves and iterations add up
   to the statistics';
 * a second run over the first's QAP_SB_PROGRESS file solves no child again and has the same tree;
 * a version 11 state has nonzero strong-branching counts only once it chose a line;
 * with dnn.retry = 1 and no failed child solve (none ends below QPB's bound for the child) the
   tree and the child solves are the same;
 * bench/parallel.py's totals (state version 10: the strong-branching counts by level) equal
   the serial run's;
 * with sb.exp = 0 the tree and the lines are the power's; with sb.exp = 5 the run ends on the optimum
   and sb.early changes neither a line nor the tree;
 * with sb.gap out of reach the tree is the tree without strong branching;
 * at m > 20 (nug24 from a depth-2 node), sb.screen's stage 2 continues from stage-1 states kept in
   files, fp32 and fp64: fewer iterations than restarted, the same line, no file left behind; with
   sb.early = 2 stage 1 holds fewer states at once than it saves.
And a value the solver cannot use (strong branching on a block without the DNN bound or without
dnn.warm, a bad sb.gap, sb.power, sb.exp, sb.screen or sb.shortlist, version 1's lists by depth,
sb.reuse = 2) stops it with exit code 2.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAR = os.path.join(ROOT, "bench", "parallel.py")
CASES = [  # instance, optimum, params file
    ("tai15b", 51765268, "sb_root.par"),
    ("nug18", 1930, "sb.par"),
]
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")


def solve(solver, par, ub, name, env=(), extra=()):
    r = subprocess.run([solver, "-p", par, "-u", str(ub)] + list(extra) + [os.path.join(ROOT, "qaplib", name + ".dat")],
                       cwd=os.path.dirname(solver), capture_output=True, text=True, env=dict(ENV, **dict(env)))
    return r.returncode, r.stdout + r.stderr


def nodes(text):
    m = re.search(r"Nodes:\s*(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", text)
    return tuple(int(x) for x in m.groups()) if m else None


def sb_line(text):
    """(nodes, child solves, iterations) of the statistics' strong-branching line, or None"""
    m = re.search(r"strong branch: (\d+) nodes, (\d+) child solves, (\d+) iterations", text)
    return tuple(int(x) for x in m.groups()) if m else None


def sb_table(text):
    """the strong-branching table's rows as (level, nodes, solves, iterations)"""
    m = re.search(r"Strong branching by level:\n.*?\n((?:\s*\d+\s.*\n)+)", text)
    return [tuple(int(x) for x in l.split()[:4]) for l in m.group(1).splitlines()] if m else None


def variant(par, tmp, name, drop=(), add=(), into=None, nostrong=False, sub=()):
    """a copy of a params file without the keys in drop, with the lines in add in [settings] (or in the section
    into names, as "sb sb-root"), the text replacements in sub, and without strong branching if nostrong (its
    blocks' strong lines and the [sb] sections)"""
    text = open(par).read()
    for a, b in sub:
        assert a in text, a
        text = text.replace(a, b)
    out, skip, where = [], False, f"[{into}]" if into else "[settings]"
    for l in text.splitlines():
        t = l.strip()
        if t.startswith("["):
            skip = nostrong and t.startswith("[sb ")
        if skip or (nostrong and t.split("=")[0].strip() == "strong") or t.split("=")[0].strip() in drop:
            continue
        out.append(l)
        if t == where:
            out += list(add)
    assert where in text, where
    path = os.path.join(tmp, name)
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solver", default=os.path.join(ROOT, "latest", "bnbdrv"))
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    solver = os.path.abspath(args.solver)
    tmp = tempfile.mkdtemp(prefix="qap-sb-")
    fails = 0

    def check(ok, what):
        nonlocal fails
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")

    for name, opt, parname in CASES:
        par = os.path.join(ROOT, "tests", "par", parname)
        trace, prog = os.path.join(tmp, name + ".sb.txt"), os.path.join(tmp, name + ".progress.txt")
        rc, out = solve(solver, par, opt, name, {"QAP_SB_TRACE": trace, "QAP_SB_PROGRESS": prog})
        n1, s1, t1 = nodes(out), sb_line(out), sb_table(out)
        best = re.findall(r"New objective value:\s*(\S+)", out)
        check(rc == 0 and n1 is not None and s1 is not None and s1[0] > 0 and s1[1] > 0 and (not best or float(best[-1]) == opt),
              f"{name} {parname}: nodes {n1}, strong branching {s1}")
        check(t1 is not None and tuple(sum(r[k] for r in t1) for k in (1, 2, 3)) == s1,
              f"{name}: the table by level adds up to the line: {t1}")
        tl = [l for l in open(trace)] if os.path.exists(trace) else []
        got = (len(tl), sum(int(re.search(r"\| (\d+) solves", l).group(1)) for l in tl),
               sum(int(re.search(r"(\d+) iterations", l).group(1)) for l in tl))
        check(got == s1, f"{name}: QAP_SB_TRACE has a line per node, {got[1]} solves and {got[2]} iterations")
        nprog = sum(1 for l in open(prog)) if os.path.exists(prog) else 0
        check(nprog == s1[1], f"{name}: QAP_SB_PROGRESS has a line per child solve ({nprog})")

        # again over the progress file: nothing solved twice, the same tree
        trace2 = os.path.join(tmp, name + ".sb2.txt")
        rc, out = solve(solver, par, opt, name, {"QAP_SB_TRACE": trace2, "QAP_SB_PROGRESS": prog})
        n2, s2 = nodes(out), sb_line(out)
        reused = sum(int(re.search(r"(\d+) reused", l).group(1)) for l in open(trace2)) if os.path.exists(trace2) else -1
        lines = lambda path: [re.search(r"chose (\S+)", l).group(1) for l in open(path)]
        check(rc == 0 and n2 == n1 and s2 is not None and s2[0] == s1[0] and s2[1] == 0 and reused == s1[1]
              and lines(trace) == lines(trace2),
              f"{name} over its progress file: nodes {n2}, strong branching {s2}, {reused} children reused, the same lines")

        # bench/parallel.py: the summed statistics equal the serial run's
        r = subprocess.run([sys.executable, PAR, os.path.join(ROOT, "qaplib", name + ".dat"), "--solver", solver,
                            "--jobs", str(args.jobs), "--ub", str(opt), "--params", par],
                           capture_output=True, text=True, env=ENV)
        q = r.stdout
        check(r.returncode == 0 and nodes(q) == n1 and sb_line(q) == s1 and sb_table(q) == t1,
              f"{name} bench/parallel.py: nodes {nodes(q)}, strong branching {sb_line(q)}, table {'equal' if sb_table(q) == t1 else sb_table(q)}")

        # a gap no node has: the tree without strong branching
        off = variant(par, tmp, name + ".off.par", nostrong=True)
        gated = variant(par, tmp, name + ".gated.par", add=("sb.gap = 1e9",))
        (rc0, o0), (rc1, o1) = solve(solver, off, opt, name), solve(solver, gated, opt, name)
        check(rc0 == 0 and rc1 == 0 and nodes(o0) == nodes(o1) and sb_line(o1) is None and sb_line(o0) is None,
              f"{name} with sb.gap out of reach: nodes {nodes(o1)}, without strong branching {nodes(o0)}")

        # All states carry the arrays. Only a line chosen by strong branching counts.
        heads = []
        for label, pf in (("on", par), ("gated", gated), ("off", off)):
            st = os.path.join(tmp, f"{name}.{label}.state")
            solve(solver, pf, opt, name, extra=("-d", "1", "-o", st))
            text = open(st).read() if os.path.exists(st) else ""
            counts = next((l.split()[1:] for l in text.splitlines() if l.startswith("sb_n_level ")), [])
            heads.append((text.split("\n")[0], any(map(int, counts)) if counts else None))
        check(heads == [("QAP-STATE 11", True), ("QAP-STATE 11", False), ("QAP-STATE 11", False)],
              f"{name} state files with strong branching, gated off, without: {heads}")

        # dnn.retry = 1: a child solve that ends below QPB's bound for it is solved again, and the count says
        # so; none does in these cases (a child short of converged is not a failure), so the same tree
        failed1 = sum(int(re.search(r"(\d+) failed", l).group(1)) for l in tl)
        rc3, o3 = solve(solver, variant(par, tmp, name + ".retry.par", add=("dnn.retry = 1",)), opt, name,
                        {"QAP_SB_TRACE": os.path.join(tmp, name + ".sb3.txt")})
        t3 = open(os.path.join(tmp, name + ".sb3.txt")).read().splitlines() if rc3 == 0 else []
        retried = sum(int(re.search(r"(\d+) retried", l).group(1)) for l in t3)
        s3 = sb_line(o3)
        check(rc3 == 0 and s3 is not None and retried >= failed1 * (len(t3) > 0) and (retried > 0 or nodes(o3) == n1)
              and (retried > 0 or s3 == s1) and s3[1] - retried == sum(int(re.search(r"\| (\d+) solves", l).group(1)) for l in t3) - retried
              and all(" 0 retried," in l for l in tl),
              f"{name} with dnn.retry = 1: nodes {nodes(o3)}, strong branching {s3}, {failed1} children failed without it, {retried} retried with it")

        # sb.early: a losing line is left early; the same lines, the same tree, no more child solves
        for mode in (1, 2):
            tre = os.path.join(tmp, f"{name}.early{mode}.txt")
            rce, oe = solve(solver, variant(par, tmp, f"{name}.early{mode}.par", add=(f"sb.early = {mode}",)), opt, name,
                            {"QAP_SB_TRACE": tre})
            se = sb_line(oe)
            cut = sum(l.count(":>") for l in open(tre)) if os.path.exists(tre) else -1
            check(rce == 0 and nodes(oe) == n1 and se is not None and se[0] == s1[0] and se[1] <= s1[1]
                  and (cut == 0) == (se[1] == s1[1]) and lines(tre) == lines(trace),
                  f"{name} with sb.early = {mode}: nodes {nodes(oe)}, strong branching {se} ({s1[1]} child solves without it), "
                  f"{cut} lines left early, the same lines")

        # sb.exp: the exponential score. 0 is the power (the same tree and lines); with L = 5 the run ends on the
        # optimum, and sb.early leaves lines early without changing a line or the tree
        trx0 = os.path.join(tmp, name + ".exp0.txt")
        rcx0, ox0 = solve(solver, variant(par, tmp, name + ".exp0.par", add=("sb.exp = 0",)), opt, name, {"QAP_SB_TRACE": trx0})
        check(rcx0 == 0 and nodes(ox0) == n1 and sb_line(ox0) == s1 and lines(trx0) == lines(trace),
              f"{name} with sb.exp = 0: nodes {nodes(ox0)}, the power's lines")
        trx = os.path.join(tmp, name + ".exp.txt")
        rcx, ox = solve(solver, variant(par, tmp, name + ".exp.par", add=("sb.exp = 5",)), opt, name, {"QAP_SB_TRACE": trx})
        trxe = os.path.join(tmp, name + ".expe.txt")
        rcxe, oxe = solve(solver, variant(par, tmp, name + ".expe.par", add=("sb.exp = 5", "sb.early = 1")), opt, name,
                          {"QAP_SB_TRACE": trxe})
        sx, sxe = sb_line(ox), sb_line(oxe)
        check(rcx == 0 and rcxe == 0 and sx is not None and sxe is not None and nodes(oxe) == nodes(ox) and sxe[0] == sx[0]
              and sxe[1] <= sx[1] and lines(trxe) == lines(trx),
              f"{name} with sb.exp = 5: nodes {nodes(ox)}, strong branching {sx}; with sb.early = 1 {sxe}, the same lines"
              f" ({sum(a != b for a, b in zip(lines(trx), lines(trace)))} of {len(lines(trace))} nodes take another line than the power's)")

        # sb.reuse: a child strong branching fathomed is not created; the optimum is proven on no more nodes
        trr = os.path.join(tmp, name + ".reuse.txt")
        rcr, orr = solve(solver, variant(par, tmp, name + ".reuse.par", add=("sb.reuse = 1", "sb.early = 1")), opt, name,
                         {"QAP_SB_TRACE": trr})
        nr = nodes(orr)
        handed = [re.search(r"reuse (\d+) children, (\d+) fathomed", l) for l in open(trr)] if os.path.exists(trr) else [None]
        bestr = re.findall(r"New objective value:\s*(\S+)", orr)
        check(rcr == 0 and nr is not None and all(handed) and nr[0] <= n1[0] and (not bestr or float(bestr[-1]) == opt)
              and (sum(int(h.group(2)) for h in handed) == 0 or nr[0] < n1[0]),
              f"{name} with sb.reuse = 1 and sb.early = 1: nodes {nr} ({n1} without), "
              f"{sum(int(h.group(1)) for h in handed if h)} children handed on, {sum(int(h.group(2)) for h in handed if h)} of them fathomed")

        # sb.exp = auto (Bellman characteristic root) & sb.screen = 15:2 (2-stage screening):
        # full equivalence matrix on tai15b, plus core auto + screen + early=2 on nug18
        if name == "tai15b":
            ta = os.path.join(tmp, f"{name}.exp_auto.txt")
            rca, oa = solve(solver, variant(par, tmp, f"{name}.exp_auto.par", add=("sb.exp = auto",)), opt, name,
                            {"QAP_SB_TRACE": ta})
            sa = sb_line(oa)
            ba = re.findall(r"New objective value:\s*(\S+)", oa)
            for em in (1, 2):
                tae = os.path.join(tmp, f"{name}.exp_auto_e{em}.txt")
                rcae, oae = solve(solver, variant(par, tmp, f"{name}.exp_auto_e{em}.par",
                                                  add=("sb.exp = auto", f"sb.early = {em}")), opt, name,
                                  {"QAP_SB_TRACE": tae})
                sae = sb_line(oae)
                check(rca == 0 and rcae == 0 and sa is not None and sae is not None and nodes(oae) == nodes(oa)
                      and sae[0] == sa[0] and sae[1] <= sa[1] and lines(tae) == lines(ta)
                      and (not ba or float(ba[-1]) == opt),
                      f"{name} with sb.exp = auto: nodes {nodes(oa)}, sb {sa}; sb.early = {em} {sae}, the same lines")
            ta8 = os.path.join(tmp, f"{name}.exp_auto08.txt")
            v8 = variant(par, tmp, f"{name}.exp_auto08a.par", add=("sb.exp = auto",), into="sb sb-root")
            v8 = variant(v8, tmp, f"{name}.exp_auto08b.par", add=("sb.exp = auto:0.08",), into="sb sb-d1-2")
            rca8, oa8 = solve(solver, variant(v8, tmp, f"{name}.exp_auto08.par", add=("sb.early = 2",)),
                              opt, name, {"QAP_SB_TRACE": ta8})
            ba8 = re.findall(r"New objective value:\s*(\S+)", oa8)
            check(rca8 == 0 and sb_line(oa8) is not None and (not ba8 or float(ba8[-1]) == opt),
                  f"{name} with sb.exp = auto at the root and auto:0.08 below, sb.early = 2: nodes {nodes(oa8)}, "
                  f"sb {sb_line(oa8)}")

            ts0 = os.path.join(tmp, f"{name}.scr0.txt")
            ps0 = os.path.join(tmp, f"{name}.scr0.prog")
            rcs0, os0 = solve(solver, variant(par, tmp, f"{name}.scr0.par", add=("sb.exp = auto", "sb.screen = 15:2")),
                              opt, name, {"QAP_SB_TRACE": ts0, "QAP_SB_PROGRESS": ps0})
            ss0 = sb_line(os0)
            bs0 = re.findall(r"New objective value:\s*(\S+)", os0)
            check(rcs0 == 0 and ss0 is not None and ss0[0] > 0 and (not bs0 or float(bs0[-1]) == opt),
                  f"{name} with sb.exp = auto, sb.screen = 15:2: nodes {nodes(os0)}, sb {ss0}")
            tse = os.path.join(tmp, f"{name}.scre2.txt")
            rcse, ose = solve(solver, variant(par, tmp, f"{name}.scre2.par",
                                              add=("sb.exp = auto", "sb.screen = 15:2", "sb.early = 2")),
                              opt, name, {"QAP_SB_TRACE": tse})
            sse = sb_line(ose)
            check(rcse == 0 and sse is not None and nodes(ose) == nodes(os0) and sse[0] == ss0[0]
                  and sse[1] <= ss0[1] and lines(tse) == lines(ts0),
                  f"{name} with sb.screen = 15:2, sb.early = 2: nodes {nodes(ose)}, sb {sse} ({ss0[1]} without), the same lines")
            tsr = os.path.join(tmp, f"{name}.scr_rep.txt")
            rcsr, osr = solve(solver, variant(par, tmp, f"{name}.scr0.par", add=("sb.exp = auto", "sb.screen = 15:2")),
                              opt, name, {"QAP_SB_TRACE": tsr, "QAP_SB_PROGRESS": ps0})
            ssr = sb_line(osr)
            check(rcsr == 0 and nodes(osr) == nodes(os0) and ssr is not None and ssr[0] == ss0[0] and ssr[1] == 0
                  and lines(tsr) == lines(ts0),
                  f"{name} sb.screen progress replay: nodes {nodes(osr)}, sb {ssr}, the same lines")
            rcsu, osu = solve(solver, variant(par, tmp, f"{name}.scr_reuse.par",
                                              add=("sb.exp = auto", "sb.screen = 15:2", "sb.early = 2",
                                                   "sb.reuse = 1", "sb.shortlist = hybrid")), opt, name)
            bsu = re.findall(r"New objective value:\s*(\S+)", osu)
            check(rcsu == 0 and nodes(osu) is not None and (not bsu or float(bsu[-1]) == opt),
                  f"{name} with sb.exp = auto, sb.screen = 15:2, sb.early = 2, sb.reuse = 1, hybrid: nodes {nodes(osu)}, sb {sb_line(osu)}")
        else:
            ts0 = os.path.join(tmp, f"{name}.scr0.txt")
            ts2 = os.path.join(tmp, f"{name}.scr2.txt")
            rcs0, os0 = solve(solver, variant(par, tmp, f"{name}.scr0.par", add=("sb.exp = auto", "sb.screen = 15:2")),
                              opt, name, {"QAP_SB_TRACE": ts0})
            rcs2, os2 = solve(solver, variant(par, tmp, f"{name}.scr2.par",
                                              add=("sb.exp = auto", "sb.screen = 15:2", "sb.early = 2")),
                              opt, name, {"QAP_SB_TRACE": ts2})
            ss0, ss2 = sb_line(os0), sb_line(os2)
            bs0 = re.findall(r"New objective value:\s*(\S+)", os0)
            check(rcs0 == 0 and rcs2 == 0 and ss0 is not None and ss2 is not None and nodes(os2) == nodes(os0)
                  and ss2[0] == ss0[0] and ss2[1] <= ss0[1] and lines(ts2) == lines(ts0)
                  and (not bs0 or float(bs0[-1]) == opt),
                  f"{name} with sb.exp = auto, sb.screen = 15:2: nodes {nodes(os0)}, sb {ss0}; sb.early = 2 {ss2}, the same lines")

        # sb.shortlist: udb, ycov, hybrid close at the optimum and sb.early = 1 chooses the same lines
        for sl in (("udb", "ycov", "hybrid") if name == "tai15b" else ()):
            tsl = os.path.join(tmp, f"{name}.sl_{sl}.txt")
            tsle = os.path.join(tmp, f"{name}.sl_{sl}_e.txt")
            rsl, osl = solve(solver, variant(par, tmp, f"{name}.sl_{sl}.par", add=(f"sb.shortlist = {sl}",)), opt, name, {"QAP_SB_TRACE": tsl})
            rsle, osle = solve(solver, variant(par, tmp, f"{name}.sl_{sl}_e.par", add=(f"sb.shortlist = {sl}", "sb.early = 1")), opt, name, {"QAP_SB_TRACE": tsle})
            ssl, ssle = sb_line(osl), sb_line(osle)
            bsl = re.findall(r"New objective value:\s*(\S+)", osl)
            check(rsl == 0 and rsle == 0 and ssl is not None and ssle is not None and nodes(osle) == nodes(osl)
                  and ssle[0] == ssl[0] and ssle[1] <= ssl[1] and lines(tsle) == lines(tsl) and (not bsl or float(bsl[-1]) == opt),
                  f"{name} with sb.shortlist = {sl}: nodes {nodes(osl)}, sb {ssl}; sb.early = 1 {ssle}, the same lines")

    # sb.screen's stage-1 states through files (m > 20, latest/bnb.C SBStateStore): nug24 from the depth-2 node
    # 0:0,1:5, m = 22, one strong-branching node (75 to 114 child solves, a minute or two each run). Stage 2
    # continues its children from the files, so it takes fewer iterations than with no TMPDIR to write them in
    # (each child restarted from the node's state), chooses the same line, and leaves no file behind: fp32
    # files (ship.bits = 32), and fp64 ones (ship.bits = 64) with sb.early = 2, sb.k = 4, where stage 1 holds
    # only the states of lines still in contention (fewer at once than it saves; the trace's "screen states").
    base24 = os.path.join(ROOT, "tests", "par", "sb.par")
    for tag, add in (("fp32", ("ship.bits = 32", "sb.exp = auto", "sb.screen = 15:2", "sb.k = 2")),
                     ("fp64", ("ship.bits = 64", "sb.exp = auto", "sb.screen = 15:2", "sb.early = 2", "sb.k = 4"))):
        s24 = variant(base24, tmp, f"nug24.{tag}.par", drop=("ship.bits", "sb.k"), add=add)
        spill, nowhere = os.path.join(tmp, f"spill.{tag}"), os.path.join(tmp, f"nowhere.{tag}")
        os.makedirs(spill)
        got = {}
        for what, td in (("files", spill), ("none", nowhere)):
            tt = os.path.join(tmp, f"nug24.{tag}.{what}.txt")
            rc, out = solve(solver, s24, 3540, "nug24", {"TMPDIR": td, "QAP_SB_TRACE": tt}, ("-F", "0:0,1:5", "-d", "2"))
            tl = open(tt).read() if os.path.exists(tt) else ""
            st = re.search(r"screen states (\d+), peak (\d+)", tl)
            got[what] = (rc, sb_line(out), re.findall(r"chose (\S+)", tl), tuple(int(x) for x in st.groups()) if st else None)
        (rcf, sf, lf, stf), (rcn, sn, ln, stn) = got["files"], got["none"]
        left = [f for f in os.listdir(spill) if f.startswith("qap-sb-")]
        held = stf is not None and stf[0] > 0 and (stf[1] < stf[0] if tag == "fp64" else stf[1] <= stf[0])
        check(rcf == 0 and rcn == 0 and sf is not None and sn is not None and sf[0] == sn[0] == 1 and sf[1] == sn[1]
              and sf[2] < sn[2] and lf == ln and lf and not left and held and stn == (0, 0),
              f"nug24 m = 22, sb.screen through {tag} files: {sf[2] if sf else None} iterations against "
              f"{sn[2] if sn else None} restarted, lines {lf} and {ln}, states (saved, most held) {stf}, {len(left)} files left")

    # values the solver refuses
    par = os.path.join(ROOT, "tests", "par", "sb.par")
    no_dnn = "[block d0]\nwhen = depth 0\nbranch = r4\nbounds = qpb150\n"
    for what, kw, msg in (
            ("strong branching where the block has no DNN bound",
             dict(sub=((no_dnn, no_dnn + "strong = sb-d1-3\n"),)), "needs a DNN state"),
            ("strong branching without dnn.warm", dict(drop=("dnn.warm",)), "needs dnn.warm"),
            ("a bad sb.gap", dict(add=("sb.gap = x",)), "sb.gap"),
            ("sb.gap as a list by depth (version 1)", dict(add=("sb.gap = 1:0.1",)), "sb.gap"),
            ("a bad sb.power", dict(add=("sb.power = x",)), "sb.power"),
            ("sb.power as a list by depth (version 1)", dict(add=("sb.power = 0:8,1:1",)), "sb.power"),
            ("a bad sb.exp", dict(add=("sb.exp = -2",)), "sb.exp"),
            ("sb.exp auto with eps=0", dict(add=("sb.exp = auto:0",)), "sb.exp"),
            ("sb.exp as a list by depth (version 1)", dict(add=("sb.exp = 0:auto,1:auto",)), "sb.exp"),
            ("sb.depths (version 1)", dict(add=("sb.depths = 1:3",)), "sb.depths"),
            ("sb.screen with I >= sb.iters", dict(add=("sb.screen = 40:2",)), "sb.screen"),
            ("sb.screen with K = 0", dict(add=("sb.screen = 10:0",)), "sb.screen"),
            ("a bad sb.screen", dict(add=("sb.screen = bogus",)), "sb.screen"),
            ("a bad sb.shortlist", dict(add=("sb.shortlist = bogus",)), "sb.shortlist"),
            ("sb.reuse = 2 (removed Dec 3)", dict(add=("sb.reuse = 2",)), "sb.reuse"),
            ("an sb key in a [dnn] section",
             dict(sub=(("[block d4]\nwhen = depth 4\nbranch = r2\nbounds = qpb100, dnn\n",
                        "[block d4]\nwhen = depth 4\nbranch = r2\nbounds = qpb100, dnn4\n\n[dnn dnn4]\nsb.k = 3\n"),)),
             "sb.k")):
        rc, out = solve(solver, variant(par, tmp, "bad.par", **kw), 1930, "nug18")
        check(rc == 2 and msg in out, f"{what}: exit code {rc}" + ("" if msg in out else f", no '{msg}' in the message"))

    print(f"\n{'all strong-branching checks passed' if not fails else f'{fails} strong-branching check(s) FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
