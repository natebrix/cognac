#!/usr/bin/env python3
"""Check params files, version 2 (latest/params.C; docs/params_v2_design.md).

  python3 tests/params_test.py [--solver PATH] [--quick]

 * Every error the reader reports, a file each: the solver (--print-settings) stops with exit code 2
   and the message, and tools/params_v1_to_v2.py's model (V2Model) refuses the same file, but for the
   values only the solver parses (an [sb] or [dnn] section's text values);
 * the settings hash: a comment, the names of blocks and sections, and the order of the sections other
   than the blocks leave it as it is; a value a block uses changes it, and a [settings] DNN key in a
   file without the DNN bound does not;
 * the solver's reader against the model on every tracked params file (a version-1 file translated
   first): each block's condition and the values that act, as the hash covers them (--print-blocks);
   a file that sets a retired key fails in both;
 * per-node keys take effect (not with --quick): on nug17 a depth-1 node's cut phase gives up at
   iteration 30 when its block's [dnn] section sets cut.giveup = 30:0, and runs on with [settings]' values.
"""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import params_v1_to_v2 as pv  # noqa: E402

ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")

BASE = """\
[settings]
ship.bits = 64
dnn.warm = 1

[qpb q]
qpb.kind = qp-param
qpb.fw = 100
qpb.fw_giveup = 50
qpb.param_step = 30

[branch b]
rule = 4
lookahead_fw = 25
candidates = 5

[block top]
when = depth 0:2
branch = b
bounds = q, dnn

[block rest]
branch = b
bounds = q
"""


def sub(text, old, new):
    assert old in text, old
    return text.replace(old, new, 1)


SB = "\n[sb s]\nsb.k = 3\n"
# (name, file text, a piece of the solver's message, whether the model must refuse it too)
ERRORS = [
    ("geographic screen needs cuts", sub(BASE, "dnn.warm = 1", "dnn.warm = 1\ndnn.packet_geo = 1"), "pool.on", True),
    ("geographic screen needs warm state", sub(BASE, "dnn.warm = 1", "dnn.packet_geo = 1"), "dnn.warm", True),
    ("version 1", "0\n-1\n1\n 4\n 100\n 50\n 25\n 1\n 30\n 5\n", "params-v1", True),
    ("outside a section", "dnn.warm = 1\n" + BASE, "outside one", True),
    ("bad header", sub(BASE, "[block rest]", "[block]"), "needs a name", True),
    ("unknown section", BASE + "\n[foo x]\nk = 1\n", "unknown section type foo", True),
    ("duplicate name", sub(BASE, "[branch b]", "[branch q]").replace("branch = b", "branch = q"), "is taken", True),
    ("the name dnn", BASE + "\n[dnn dnn]\ncut.zone = 0\n", "is taken", True),
    ("a key twice", sub(BASE, "rule = 4\n", "rule = 4\nrule = 4\n"), "set twice", True),
    ("unknown key", sub(BASE, "dnn.warm = 1\n", "dnn.warm = 1\nfoo.bar = 1\n"), "unknown key foo.bar", True),
    ("retired key", sub(BASE, "dnn.warm = 1\n", "dnn.warm = 1\ncut.damp1 = 1\n"), "was retired", True),
    ("version-1 key", sub(BASE, "dnn.warm = 1\n", "dnn.warm = 1\ndnn.depths = 1:2\n"), "params version 2", True),
    ("run-wide key in [dnn]", sub(BASE, "bounds = q, dnn", "bounds = q, d") + "\n[dnn d]\ndnn.warm = 0\n",
     "run-wide key", True),
    ("dnn key in [branch]", sub(BASE, "candidates = 5\n", "candidates = 5\ncut.zone = 0.1\n"), "a [dnn] key", True),
    ("branch key in [dnn]", sub(BASE, "bounds = q, dnn", "bounds = q, d") + "\n[dnn d]\nbranch.weight = 1\n",
     "a [branch] key", True),
    ("bad value", sub(BASE, "bounds = q, dnn", "bounds = q, d") + "\n[dnn d]\ndnn.cheb = x\n", "not an integer", True),
    ("unknown block key", sub(BASE, "bounds = q\n", "bounds = q\nrule = 4\n"), "unknown key rule", True),
    ("no bounds", sub(BASE, "bounds = q\n", ""), "needs bounds", True),
    ("no branch", sub(BASE, "branch = b\nbounds = q\n", "bounds = q\n"), "needs branch", True),
    ("bad when", sub(BASE, "when = depth 0:2", "when = gap > 0.1"), "when needs depth", True),
    ("empty when", sub(BASE, "when = depth 0:2", "when = depth 3:2"), "is empty", True),
    ("empty gap range", sub(BASE, "when = depth 0:2", "when = depth 0:2, gap > 0.5, gap <= 0.2"), "no gap", True),
    ("bad bounds", sub(BASE, "bounds = q, dnn", "bounds = q, dnn, dnn"), "bounds = QPBNAME", True),
    ("unknown reference", sub(BASE, "bounds = q, dnn", "bounds = q, d"), "does not define", True),
    ("wrongly typed reference", sub(BASE, "branch = b\nbounds = q\n", "branch = q\nbounds = q\n"), "names branch q", True),
    ("unused section", BASE + "\n[qpb unused]\nqpb.kind = glb\n", "not used by any block", True),
    ("no catch-all", sub(BASE, "[block rest]\n", "[block rest]\nwhen = depth 3:\n"), "exactly one block", True),
    ("catch-all not last", BASE + "\n[block more]\nwhen = depth 3:\nbranch = b\nbounds = q\n", "exactly one block", True),
    ("unreachable block", sub(BASE, "[block rest]", "[block one]\nwhen = depth 1\nbranch = b\nbounds = q\n\n[block rest]"),
     "unreachable", True),
    ("no blocks", "[settings]\nship.bits = 64\n", "no [block]", True),
    ("bad kind", sub(BASE, "qpb.kind = qp-param", "qpb.kind = evb3"), "qpb.kind is one of", True),
    ("missing budget", sub(BASE, "qpb.fw = 100\n", ""), "needs qpb.fw", True),
    ("glb with a budget", sub(BASE, "qpb.kind = qp-param", "qpb.kind = glb"), "does not use qpb.fw", True),
    ("pb with a budget", sub(sub(BASE, "qpb.kind = qp-param", "qpb.kind = pb"), "qpb.param_step = 30\n", ""),
     "no budgets", True),
    ("param_step 0", sub(BASE, "qpb.param_step = 30", "qpb.param_step = 0"), "out of range", True),
    ("rule 5", sub(BASE, "rule = 4", "rule = 5"), "does not exist", True),
    ("rule 13", sub(BASE, "rule = 4", "rule = 13"), "does not exist", True),
    ("rule 2 with candidates", sub(sub(BASE, "rule = 4", "rule = 2"), "lookahead_fw = 25\n", ""),
     "does not read candidates", True),
    ("lookahead without lookahead_fw", sub(BASE, "lookahead_fw = 25\n", ""), "needs lookahead_fw", True),
    ("lookahead without candidates", sub(BASE, "candidates = 5\n", ""), "needs candidates", True),
    ("rule 10 without branch.la_exp", sub(BASE, "rule = 4", "rule = 10"), "needs branch.la_exp", True),
    ("strong without a DNN", sub(BASE, "bounds = q\n", "bounds = q\nstrong = s\n") + SB, "needs a DNN state", True),
    ("strong without dnn.warm", sub(sub(BASE, "dnn.warm = 1\n", ""), "bounds = q, dnn\n", "bounds = q, dnn\nstrong = s\n")
     + SB, "needs dnn.warm", True),
    ("sb key in [settings], list form", sub(BASE, "dnn.warm = 1\n", "dnn.warm = 1\nsb.power = 0:8,1:1\n"),
     "not a number", True),
    ("bad sb.exp", sub(BASE, "bounds = q, dnn\n", "bounds = q, dnn\nstrong = s\n") + SB + "sb.exp = 0:5\n", "sb.exp needs",
     False),
    ("bad sb.screen", sub(BASE, "bounds = q, dnn\n", "bounds = q, dnn\nstrong = s\n") + SB + "sb.screen = 200:2\n",
     "sb.screen needs", False),
    ("bad cut.giveup", sub(BASE, "bounds = q, dnn", "bounds = q, d")
     + "\n[dnn d]\ncut.giveup = 50\n", "[dnn d] cut.giveup", False),
    ("bad dnn.beta_sched", sub(BASE, "dnn.warm = 1\n", "dnn.warm = 1\ndnn.beta_sched = rb\n"), "dnn.beta_sched", False),
]

# A valid prefix must not mask a missing, malformed or extra field.
for key, values in {
    "cut.cp": ["0:1", "1:", "1:1x", "1:1:2", "4294967297:1"],
    "cut.cc": ["1", "0:-1", "2:3:", "0:4294967296"],
    "cut.cp_sweeps": ["", "0", "1:", "1:0", "1:2x", "1:2:3"],
    "cut.cp_extrap": ["2", "1:1", "2:nan", "2:-1", "2:1:", "2:1:-1", "2:1:0:4", "2:1:0:1x"],
    "cut.giveup": ["1:", "1:0,", "1:0,2:", "-1:0", "1:-1", "1:inf", "1:1e999", "2147483648:0"],
    "cut.handover": ["0:0", "0:0:0:", "0:nan:0", "0:0:0:0", "0:0:0:1:10.5", "0:0:0:1:10:1:0:9"],
    "cut.hyper": ["0:3", "0:4:", "0:4:100001", "0:4:4294967297"],
    "cut.grid": ["4", "4:0", "-1:4", "4:5x"],
}.items():
    for value in values:
        text = sub(BASE, "[settings]\n", f"[settings]\n{key} = {value}\n")
        ERRORS.append((f"{key} = {value}", text, f"[settings] {key}:", False))


def solver_run(solver, text, tmp, flag="--print-settings", name="t.par"):
    path = os.path.join(tmp, name)
    with open(path, "w") as f:
        f.write(text)
    r = subprocess.run([solver, flag, "-p", path], capture_output=True, text=True, cwd=os.path.join(ROOT, "latest"),
                       env=ENV)
    return r.returncode, r.stdout + r.stderr


def settings_hash(solver, text, tmp):
    rc, out = solver_run(solver, text, tmp)
    m = re.search(r"^settings \d+ hash (\w+)", out, re.M)
    if rc != 0 or not m:
        raise SystemExit(f"--print-settings failed:\n{out[-2000:]}")
    return m.group(1)


def check_errors(solver, tmp):
    bad = []
    for name, text, msg, model_too in ERRORS:
        rc, out = solver_run(solver, text, tmp)
        if rc != 2 or msg not in out:
            bad.append(f"{name}: exit {rc}, expected 2 and '{msg}':\n    " + "\n    ".join(out.strip().splitlines()[-3:]))
        if model_too:
            try:
                pv.V2Model(text, is_text=True, strict=True)
                bad.append(f"{name}: the model accepts it")
            except pv.V2Error:
                pass
    rc, out = solver_run(solver, BASE, tmp)
    if rc != 0:
        bad.append(f"the base file fails:\n{out[-1000:]}")
    print(f"{'ok  ' if not bad else 'FAIL'} {len(ERRORS)} files with an error each: exit code 2 and the message")
    return bad


def check_hash(solver, tmp):
    bad = []
    full = sub(BASE, "bounds = q, dnn", "bounds = q, d") + "\n[dnn d]\ncut.zone = 0.01\n"
    h0 = settings_hash(solver, full, tmp)
    same = {
        "geo explicitly off": full.replace("dnn.warm = 1", "dnn.warm = 1\ndnn.packet_geo = 0"),
        "a comment": "# a comment\n" + full.replace("[block rest]", "# another\n[block rest]"),
        "block names": full.replace("[block top]", "[block upper]").replace("[block rest]", "[block other]"),
        "section names": full.replace("[qpb q]", "[qpb qq]").replace("bounds = q", "bounds = qq")
                             .replace("[dnn d]", "[dnn dd]").replace(", d\n", ", dd\n"),
        "section order": full.replace("[branch b]\nrule = 4\nlookahead_fw = 25\ncandidates = 5\n\n", "")
                         + "\n[branch b]\nrule = 4\nlookahead_fw = 25\ncandidates = 5\n",
        "a key written another way": full.replace("cut.zone = 0.01", "cut.zone = 1e-2"),
    }
    for what, text in same.items():
        if settings_hash(solver, text, tmp) != h0:
            bad.append(f"the hash changes with {what}")
    differ = {
        "qpb.fw": full.replace("qpb.fw = 100", "qpb.fw = 101"),
        "a [dnn] key": full.replace("cut.zone = 0.01", "cut.zone = 0.02"),
        "a [settings] DNN key a block uses": full.replace("dnn.warm = 1\n", "dnn.warm = 1\ndnn.gamma = 0.9\n"),
        "a condition": full.replace("when = depth 0:2", "when = depth 0:3"),
    }
    for key in ("cut.warm_basis", "dnn.cheb_adapt", "cut.pent"):
        differ[key] = full.replace("cut.zone = 0.01", f"cut.zone = 0.01\n{key} = 1")
    differ["cluster geometry"] = full.replace("dnn.warm = 1", "dnn.warm = 1\ncut.clusters = auto:3")
    differ["mixed rows"] = differ["cluster geometry"].replace("auto:3", "auto:3\ncut.cc = 5:5")
    for option in ("cut.cp_sweeps = 2", "cut.cp_extrap = 0:0", "cut.cp_extrap = 2:0.5:0",
                   "cut.giveup = 0:1e3,30:0", "cut.handover = 0:0:0", "cut.handover = 0:0:0:1:10:1:0",
                   "cut.hyper = 0:4", "cut.cc = 0:0"):
        differ[option] = full + option + "\n"
    if settings_hash(solver, differ["cluster geometry"], tmp) == settings_hash(solver, differ["mixed rows"], tmp):
        bad.append("mixed row budgets left the hash unchanged")
    for what, text in differ.items():
        if settings_hash(solver, text, tmp) == h0:
            bad.append(f"the hash stays the same when {what} changes")
    pooled = sub(BASE, "dnn.warm = 1", "dnn.warm = 1\npool.on = 1")
    geo = sub(pooled, "pool.on = 1", "pool.on = 1\ndnn.packet_geo = 1")
    if settings_hash(solver, pooled, tmp) == settings_hash(solver, geo, tmp):
        bad.append("geo screening left the hash unchanged")
    qpb_only = BASE.replace("bounds = q, dnn", "bounds = q")
    if settings_hash(solver, qpb_only, tmp) != settings_hash(solver, qpb_only.replace("dnn.warm = 1\n", "dnn.warm = 1\ndnn.gamma = 0.9\n"), tmp):
        bad.append("a [settings] DNN key changes the hash of a file without the DNN bound")
    print(f"{'ok  ' if not bad else 'FAIL'} the hash: {len(same)} edits that leave it, {len(differ)} that change it")
    return bad


def num(x):
    """C++ params.C's num(): the shortest %g text that reads back as x"""
    for p in range(1, 18):
        t = "%.*g" % (p, x)
        if float(t) == x:
            return t
    return t


def canon_value(v):
    return str(v) if isinstance(v, int) else num(v) if isinstance(v, float) else v


def model_canonical(m):
    """params.C's params_canonical() from the model"""
    KIND = {v: k for k, v in pv.KINDS.items()}
    out = []

    def values(d):
        # off, these are not in the text (params.C, values_text): old checkpoints keep their hash
        swap_on = bool(d.get("cut.swap"))
        unset = {"cut.cc": lambda v: v == "", "cut.pent": lambda v: not v,
                 "cut.warm_basis": lambda v: not v, "dnn.cheb_adapt": lambda v: not v,
                 "dnn.packet_geo": lambda v: not v, "cut.hyper": lambda v: v == "",
                 "cut.swap": lambda v: not swap_on, "cut.swap_eff": lambda v: not swap_on}
        return " ".join(f"{k}={canon_value(v) if canon_value(v) != '' else chr(34) * 2}" for k, v in sorted(d.items())
                        if not (k in unset and unset[k](v)))
    for _, c, v in m.blocks:
        cond = "*" if c is None else f"{c[0]}:{2147483647 if c[1] == pv.INF else c[1]} {num(c[2])}:{num(c[3])}"
        rule = f"rule {v['rule']}"
        if v["rule"] in pv.LA_RULES:
            rule += " candidates " + ("all" if v["candidates"] >= 1 << 30 else str(v["candidates"]))
            if v["qpb.kind"] in pv.FW_KINDS:
                rule += f" lookahead_fw {v['lookahead_fw']}"
        q = v["qpb.kind"]
        if q in pv.FW_KINDS:
            q += f" fw {v['qpb.fw']} fw_giveup {v['qpb.fw_giveup']}"
        if q.split()[0] in pv.STEP_KINDS:
            q += f" param_step {v['qpb.param_step']}"
        assert KIND[v["qpb.kind"]] is not None
        b = v["branch"]
        br = (f"weighted={1 if b['branch.weighted'] else 0} weight={num(float(b['branch.weight']))} "
              f"xbar_lines={b['branch.xbar_lines']} la_exp={num(float(b['branch.la_exp']))}")
        dnn = values(v["dnn"]) if v["dnn"] is not None else "-"
        if v["sb"] is None:
            sb = "-"
        else:
            s = v["sb"]
            e = s["sb.exp"]
            exp = "0" if e is None else num(e[1]) if e[0] == "L" else "auto:" + num(e[1])
            sb = (f"k={s['sb.k']} all={s['sb.all']} iters={s['sb.iters']} early={s['sb.early']} reuse={s['sb.reuse']} "
                  f"shortlist={s['sb.shortlist']} screen={s['sb.screen'] or '0:0'} power={num(float(s['sb.power']))} "
                  f"gap={num(float(s['sb.gap']))} exp={exp}")
        out.append(f"block {cond} | {rule} | {q} | {br} | dnn {dnn} | sb {sb}")
    a = m.dnn_anchor()
    if a is not None and a != pv.INF:
        out.append("ext " + values(m.ext_dnn))
    return out


def tracked():
    files = subprocess.run(["git", "ls-files", "*.par"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    out = []
    for f in files:
        first = next((l.strip() for l in open(os.path.join(ROOT, f)) if l.strip() and not l.strip().startswith("#")), "")
        if first.startswith("["):
            if "\n[block " in "\n" + open(os.path.join(ROOT, f)).read():   # [settings] alone: dnntest's (settings_read_par)
                out.append((f, None))
        elif first.split()[:1] in (["0"], ["1"]) and f in V1:
            out.append((f, "v1"))
    return out


V1 = set(pv.tracked_v1())


# values only the solver reads: a schedule's tokens, a regions file, a give-up rule
SOLVER_ONLY = re.compile(r"(params: \S+: )?(\[\w+ \S+\] )?(dnn\.beta_sched|cut\.regions|cut\.giveup|sb\.exp|sb\.screen"
                         r"|sb\.shortlist)\b")


def check_files(solver, tmp):
    bad, n_same, n_refused, n_solver = [], 0, 0, 0
    files = tracked()
    for f, kind in files:
        text = pv.translate(os.path.join(ROOT, f)) if kind == "v1" else open(os.path.join(ROOT, f)).read()
        try:
            want = model_canonical(pv.V2Model(text, is_text=True, strict=True))
        except pv.V2Error as e:
            want = None
            why = str(e)
        rc, out = solver_run(solver, text, tmp, flag="--print-blocks", name=os.path.basename(f))
        got = out.split("hashed blocks\n", 1)[1].splitlines() if rc == 0 and "hashed blocks\n" in out else None
        if want is None and got is None:
            n_refused += 1
        elif got is None and SOLVER_ONLY.match(out.strip().splitlines()[-1]):
            n_solver += 1
        elif want is None or got is None:
            bad.append(f"{f}: " + (f"the model refuses it ({why}), the solver reads it" if want is None else
                                   f"the solver refuses it (exit {rc}): {out.strip().splitlines()[-1:]}"))
        elif want != got:
            k = next(i for i in range(max(len(want), len(got))) if i >= len(want) or i >= len(got) or want[i] != got[i])
            bad.append(f"{f}: line {k + 1}\n    model  {want[k] if k < len(want) else '-'}\n    solver {got[k] if k < len(got) else '-'}")
        else:
            n_same += 1
    print(f"{'ok  ' if not bad else 'FAIL'} {len(files)} tracked params files: {n_same} read alike by the solver and "
          f"the model, {n_refused} refused by both (a retired key), {n_solver} by the solver for a value only it reads")
    return bad


PER_NODE = """\
[settings]
ship.bits = 64
dnn.warm = 1
dnn.giveup = 300
dnn.ext = 20
pool.on = 1
cut.zone = 0.005
cut.grid = 4:5
cut.side = 0
cut.freeze = 1500
dnn.refresh = 40

[qpb q]
qpb.kind = qp-param
qpb.fw = 150
qpb.fw_giveup = 100
qpb.param_step = 30

[branch b]
rule = 9
lookahead_fw = 25
candidates = 5

[dnn quick]
cut.giveup = 30:0

[block d1]
when = depth 1
branch = b
bounds = q, quick

[block d2-3]
when = depth 2:3
branch = b
bounds = q, dnn

[block rest]
branch = b
bounds = q
"""


def cut_phases(solver, text, tmp, tag):
    """nug17 at its optimum: {(depth, fixes): (iterations, gave up)} of the cut phases that ran"""
    path, trace = os.path.join(tmp, tag + ".par"), os.path.join(tmp, tag + ".dnn")
    with open(path, "w") as f:
        f.write(text)
    r = subprocess.run([solver, os.path.join(ROOT, "qaplib", "nug17.dat"), "-p", path, "-u", "1732"],
                       capture_output=True, text=True, cwd=os.path.join(ROOT, "latest"),
                       env=dict(ENV, QAP_DNN_TRACE=trace))
    if r.returncode != 0:
        raise SystemExit(f"nug17 ({tag}): exit {r.returncode}:\n{(r.stdout + r.stderr)[-1500:]}")
    out = {}
    for line in open(trace):
        m = re.search(r"depth (\d+) fixes([ 0-9:]*)\|.*\| cut 1 best \S+ rounds \d+ iters (\d+) .* gaveup (\d)", line)
        if m:
            out[(int(m.group(1)), m.group(2).strip())] = (int(m.group(3)), int(m.group(4)))
    return out


def check_geometry(solver, tmp):
    # Plain regions may overlap. Clusters on the same side must be disjoint.
    regions = Path(tmp, "regions")
    clusters = Path(tmp, "clusters")
    regions.write_bytes(b"0 1 # near\r\n\r\n1 2\n")
    clusters.write_text("0 1\n2 3\n")
    text = sub(BASE, "[settings]\n", f"[settings]\ncut.regions = {regions}\ncut.clusters = {clusters}\n")
    par = Path(tmp, "geometry.par")
    par.write_text(text)

    def run():
        return subprocess.run([solver, "-p", par, "-d", "0", os.path.join(ROOT, "qaplib/nug12.dat")],
                              cwd=tmp, env=ENV, capture_output=True, text=True)

    for path in (regions, clusters):
        before = settings_hash(solver, text, tmp)
        # Even a long comment is one line. Hash its full bytes but never parse its tail.
        with path.open("a") as f:
            f.write("#" + " " * 17000 + "12345\n")
        if settings_hash(solver, text, tmp) == before:
            return [f"{path.name}: comment did not change the file hash"]
    result = run()
    if result.returncode or f"hash {settings_hash(solver, text, tmp)}" not in result.stdout:
        return ["geometry: inconsistent startup and --print-settings: " + result.stderr[-400:]]
    for path, contents, message in [(clusters, "0 1\n1 2\n", "duplicate index 1"),
                                    (regions, "0\n12\n", "index 12 is outside"),
                                    (regions, "0 # a\n1 bad\n", "not an index")]:
        path.write_text(contents)
        result = run()
        if result.returncode != 2 or f"cut.{path.name}:" not in result.stderr or message not in result.stderr:
            return [f"{path.name}: expected {message}, got {result.stderr[-400:]}"]
    print("ok   cut geometry hashes, overlapping regions and invalid indices")
    return []


def check_per_node(solver, tmp):
    """the depth-1 block's [dnn quick] gives up its cut phase at iteration 30; with [settings]' DNN values the
    same node's phase runs on"""
    quick = cut_phases(solver, PER_NODE, tmp, "quick")
    plain = cut_phases(solver, PER_NODE.replace("bounds = q, quick", "bounds = q, dnn")
                       .replace("[dnn quick]\ncut.giveup = 30:0\n\n", ""), tmp, "plain")
    d1 = [k for k in quick if k[0] == 1 and k in plain]
    bad = []
    if not d1:
        bad.append(f"per-node: no depth-1 node runs a cut phase in both runs ({sorted(quick)}, {sorted(plain)})")
    for k in d1:
        if quick[k] != (30, 1) or plain[k][0] <= 30 or plain[k][1]:
            bad.append(f"per-node: the node {k}: [dnn quick] {quick[k]}, [settings] {plain[k]} (iterations, gave up); "
                       "expected (30, 1), then more than 30 and 0")
    for k, v in quick.items():
        if k[0] != 1 and v[1]:
            bad.append(f"per-node: the node {k} below the [dnn quick] block gave up")
    print(f"{'ok  ' if not bad else 'FAIL'} per-node keys: {len(d1)} of nug17's depth-1 cut phases give up at iteration 30 "
          "under [dnn quick] and run on under [settings]' values")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solver", default=os.path.join(ROOT, "latest", "bnbdrv"))
    ap.add_argument("--quick", action="store_true", help="no solver runs on an instance")
    a = ap.parse_args()
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        bad += check_errors(a.solver, tmp)
        bad += check_hash(a.solver, tmp)
        bad += check_files(a.solver, tmp)
        if not a.quick:
            bad += check_geometry(os.path.abspath(a.solver), tmp)
            bad += check_per_node(a.solver, tmp)
    for b in bad:
        print("  " + b)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
