#!/usr/bin/env python3
"""Check bench/parallel.py against the serial solver.

  python3 tests/parallel_test.py [--jobs 4]

 * With the optimum as upper bound, node / fathom / enumerate and FW
   iteration totals must equal a serial run exactly.
 * Without an upper bound, the run must finish on the known optimum.
 * A run with frequent checkpoints is interrupted (SIGTERM) and resumed with
   --resume; its totals must still equal the serial run.
 * With the DNN bound (state version 7: per-level DNN counts), the tree by
   level, the DNN table's nodes and fathom and give-up rates and the fathoms
   by cause, must equal a serial run's, and parallel.py must print those
   tables (the solver's own, from the summed statistics).
"""

import argparse
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOLVER = os.path.join(ROOT, "latest", "bnbdrv")
PAR = os.path.join(ROOT, "bench", "parallel.py")


def totals(text):
    m = re.search(r"Nodes:\s*(\d+\s*/\s*\d+\s*/\s*\d+)", text)
    f = re.search(r"fw iterations:\s*(\d+)", text)
    o = re.findall(r"New objective value:\s*(\S+)", text)
    return (m.group(1) if m else None, f.group(1) if f else None,
            float(o[-1]) if o else None)


def serial(name, ub):
    out = subprocess.run([SOLVER, "-p", "PARAM/default.par", "-u", str(ub),
                          os.path.join(ROOT, "qaplib", name + ".dat")],
                         cwd=os.path.dirname(SOLVER), capture_output=True, text=True).stdout
    return totals(out)


def parallel(name, jobs, *extra):
    out = subprocess.run([sys.executable, PAR, os.path.join(ROOT, "qaplib", name + ".dat"),
                          "--jobs", str(jobs)] + list(extra),
                         capture_output=True, text=True).stdout
    return totals(out)


def dnn_tree(text):
    """the totals, and the DNN and fathoms-by-cause tables without their
    iteration and CPU columns (the tree, not the work spent on it)"""
    d = re.search(r"DNN bound:\s*(\d+) nodes, (\d+) fathomed", text)
    tables = []
    for title, keep in (("DNN bound by level", 4), ("Fathoms by cause", 6)):
        m = re.search(title + r":\n[^\n]*\n((?: ?\d+ [^\n]*\n)*)", text)
        tables.append([l.split()[:keep] for l in m.group(1).splitlines()] if m else None)
    return totals(text)[:2], d.groups() if d else None, tables


def checkpoint_guards():
    """Reject a stale successful worker and validate resumes even when there are no tasks."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        state = work / "result.state"
        instance = Path(ROOT, "qaplib/nug12.dat")
        sym = Path(ROOT, "latest/SYM/nug12.sym")

        def run(*args, error="", data=instance):
            p = subprocess.run([sys.executable, "-I", PAR, data, "--jobs", "1", *args],
                               cwd=work, text=True, capture_output=True, timeout=180)
            if bool(p.returncode) != bool(error) or error not in p.stderr:
                raise AssertionError(f"{args}: {p.returncode} {p.stdout[-500:]} {p.stderr[-500:]}")
            return p.stdout

        # Simulate an old driver returning success without touching the task.
        fake = work / "fake"
        fake.write_text(f'#!{sys.executable}\nimport os, sys\n'
                        f'if "-r" not in sys.argv:\n    os.execv({SOLVER!r}, [{SOLVER!r}] + sys.argv[1:])\n')
        fake.chmod(0o700)
        run("--solver", fake, "--workdir", work / "tasks", "--params", Path(ROOT, "latest/PARAM/default.par"),
            "--extra", f"-s {sym}", "--checkpoint", state, error="successfully with open nodes")
        assert not state.exists() and (work / "tasks/task1.state").is_file()

        # A real -d pass may leave open nodes. Keep them for a later resume.
        copy = work / "moved.dat"
        copy.write_bytes(instance.read_bytes())
        run("--extra", f"-d 0 -s {sym}", "--checkpoint", state, data=copy)
        open_state = state.read_text()
        assert "nodes 4\n" in open_state
        resume = ["--resume", state, "--checkpoint", state]
        run(*resume, data=copy, error="different problem or symmetry")
        assert state.read_text() == open_state
        out = run(*resume, "--extra", f"-s {sym}", data=copy)
        closed = state.read_text()
        assert "nodes 0\n" in closed and "\nlevel " in out
        assert closed.splitlines()[:2] == open_state.splitlines()[:2]
        run(*resume, "--extra", f"-s {sym} --allow-settings-change", "--allow-legacy-state",
            data=instance.with_name("had12.dat"), error="different problem or symmetry")
        assert state.read_text() == closed

        # The same file in the previous non-strong-branching format.
        old = closed.replace("QAP-STATE 11", "QAP-STATE 9").splitlines()
        old[1] = old[1].split(" problem ")[0]
        state.write_text("".join(l + "\n" for l in old if not l.startswith("sb_")))
        run(*resume, error="no problem identity")
        run(*resume, "--allow-legacy-state", data=instance.with_name("nug14.dat"),
            error="different instance size")
        run(*resume, "--allow-legacy-state")
        assert state.read_text().splitlines()[:2] == closed.splitlines()[:2]

        # A depth-limited task's warm payload must outlive its temporary store.
        options = ["--params", Path(ROOT, "tests/par/default_ship64_d2-4.par"), "--extra", "-d 2"]
        run(*options, "--ub", "586", "--checkpoint", state)
        refs = re.findall(r"@(warm/\S+)", state.read_text())
        assert refs and all((work / ref).is_file() for ref in refs)
        run(*options, *resume, "--checkpoint-inline")
        assert " dnn64:" in state.read_text() and "@warm/" not in state.read_text()
    print("ok   parallel checkpoint guards, depth limits and explicit migration")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    fails = 0
    checkpoint_guards()

    for name, ub in (("nug15", 1150), ("tai12b", 39464925), ("had14", 2724)):
        s, q = serial(name, ub), parallel(name, args.jobs, "--ub", str(ub))
        ok = s[:2] == q[:2]
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name} --ub opt: serial {s[0]}, fw {s[1]}; "
              f"parallel {q[0]}, fw {q[1]}")

    for name, opt in (("nug14", 1014), ("tai12b", 39464925)):
        q = parallel(name, args.jobs)
        ok = q[2] == opt
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name} no upper bound: found {q[2]}, optimum {opt}")

    # interrupt a checkpointed run, then resume it
    name, ub = "nug16a", 1610
    s = serial(name, ub)
    tmp = tempfile.mkdtemp(prefix="qap-ptest-")
    ck = os.path.join(tmp, "ck.state")
    proc = subprocess.Popen([sys.executable, PAR, os.path.join(ROOT, "qaplib", name + ".dat"),
                             "--jobs", str(args.jobs), "--ub", str(ub), "--checkpoint", ck,
                             "--checkpoint-every", "0.5"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 30
    while not os.path.exists(ck) and time.time() < deadline:
        time.sleep(0.1)
    time.sleep(0.6)
    proc.send_signal(signal.SIGTERM)
    proc.wait()
    if not os.path.exists(ck):
        print(f"FAIL {name}: no checkpoint written")
        fails += 1
    else:
        q = parallel(name, args.jobs, "--ub", str(ub), "--resume", ck)
        ok = s[:2] == q[:2]
        fails += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name} interrupted and resumed: serial {s[0]}, "
              f"fw {s[1]}; resumed {q[0]}, fw {q[1]}")
        os.remove(ck)
    os.rmdir(tmp)
    # the DNN bound, its per-level counts through state version 7
    name, ub = "nug16a", 1610
    par = os.path.join(ROOT, "tests", "par", "default_ship64_d2-4.par")   # default.par, ship.bits = 64, DNN at depths 2-4
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    s_out = subprocess.run([SOLVER, "-p", par, "-u", str(ub),
                            os.path.join(ROOT, "qaplib", name + ".dat")],
                           cwd=os.path.dirname(SOLVER), capture_output=True, text=True, env=env).stdout
    q_out = subprocess.run([sys.executable, PAR, os.path.join(ROOT, "qaplib", name + ".dat"),
                            "--jobs", str(args.jobs), "--ub", str(ub), "--params", par],
                           capture_output=True, text=True, env=env).stdout
    s, q = dnn_tree(s_out), dnn_tree(q_out)
    ok = s == q and None not in s[2] and s[1] is not None
    fails += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name} with the DNN bound at depths 2-4, --ub opt: serial {s[0][0]}, DNN {s[1]}; "
          f"parallel {q[0][0]}, DNN {q[1]}; per-level DNN and cause tables "
          + ("equal" if s[2] == q[2] else f"differ:\n  serial   {s[2]}\n  parallel {q[2]}"))

    print(f"\n{'all parallel checks passed' if not fails else f'{fails} parallel check(s) FAILED'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
