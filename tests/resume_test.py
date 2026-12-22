#!/usr/bin/env python3
"""Check that stopping and resuming the solver changes nothing.

  python3 tests/resume_test.py [--solver PATH] [--slice SECONDS]

Each case is solved once straight through and once in slices: run with
-t SLICE -o STATE, then -r STATE until the solver exits 0. The final node,
fathomed, enumerated and Frank-Wolfe counts, root bound, objective and
per-level node counts must be identical. One case runs without an upper
bound, so the incumbent has to survive the restarts.

Also check that failed writes and incompatible restarts preserve the
last good checkpoint, and that legacy files require explicit consent.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CASES = [  # instance, upper bound (None = solver default)
    ("nug15", 1150), ("had14", 2724), ("tai12b", 39464925),
    ("chr12a", 9552), ("nug14", None),
]


def summary(text):
    keys = {
        "nodes": r"Nodes:\s*(\d+\s*/\s*\d+\s*/\s*\d+)",
        "root bound": r"root bound:\s*(\S+)",
        "fw iterations": r"fw iterations:\s*(\d+)",
    }
    out = {k: (re.search(p, text).group(1) if re.search(p, text) else None)
           for k, p in keys.items()}
    found = re.findall(r"New objective value:\s*(\S+)", text)
    out["objective"] = found[-1] if found else None
    m = re.search(r"\nlevel .*?\n(.*?)\n\n", text, re.S)
    out["per-level nodes"] = (" ".join(l.split()[1] for l in m.group(1).splitlines())
                              if m else None)
    return out


def run(solver, args):
    r = subprocess.run([solver] + args, cwd=os.path.dirname(solver),
                       capture_output=True, text=True, timeout=1800)
    return r.returncode, r.stdout + r.stderr


def checkpoint_checks(solver, tmp):
    nug = Path(ROOT, "qaplib", "nug12.dat")
    had = nug.with_name("had12.dat")
    sym = Path(solver).parent / "SYM/nug12.sym"
    state = tmp / "frontier"
    base = ["-p", "PARAM/default.par"]

    def check(args, code=0, message=""):
        rc, output = run(solver, args)
        if rc != code or message not in output:
            raise AssertionError(f"{args} exited {rc}, expected {code} and {message!r}\n{output[-500:]}")
        return output

    check(base + ["-d", "0", "-o", state, nug])
    saved = state.read_bytes()
    lines = saved.decode().splitlines()
    assert lines[0] == "QAP-STATE 11" and "nodes 4" in lines
    identity = lines[1].split(" problem ")[1]
    assert re.fullmatch("[0-9a-f]{16}", identity)
    resume = base + ["-r", state, "-o", state]

    # The worker reuses its input path. A blocked temp file must fail
    # the job, even when stopping on a time limit or writing periodically.
    blocked = tmp / "frontier.tmp"
    blocked.mkdir()
    for flags in ([], ["-t", "1e-8"], ["-k", "1e-8"]):
        out = check(resume + flags + [nug], 1, "write_state: cannot write")
        assert out.count("write_state:") == 1 and state.read_bytes() == saved
    blocked.rmdir()
    if Path("/dev/full").exists():  # opens successfully, fails on write or flush
        blocked.symlink_to("/dev/full")
        check(resume + [nug], 1, "write_state: error writing")
        blocked.unlink()
        assert state.read_bytes() == saved
    target = tmp / "directory"
    target.mkdir()
    check(base + ["-d", "0", "-o", target, nug], 1, "write_state: cannot rename")

    # Vary data and restrictions separately, even with both overrides.
    overrides = ["--allow-settings-change", "--allow-legacy-state"]
    check(resume + ["-s", sym, had], 1, "different problem")
    check(resume + overrides + ["-s", sym, had], 1, "different problem")
    check(resume + overrides + ["-s", tmp / "absent.sym", nug], 1, "different problem")
    copy, restrictions = tmp / "copy.dat", tmp / "copy.sym"
    copy.write_text(" ".join(nug.read_text().split()))
    restrictions.write_text(" ".join(sym.read_text().split()))
    check(["--print-problem-id", "-s", restrictions, copy], 0, "problem " + identity)
    check(base + ["-r", state, "-s", restrictions, copy], 0, "resumed:")
    restrictions.write_text("4 1 2 5 6 0")  # unchanged J1, omitted J2/J3
    check(resume + overrides + ["-s", restrictions, copy], 1, "different problem")
    # With the same two files, changing just one entry in A, B or C
    # must suffice. The omitted linear matrix equals an all-zero one.
    terms = nug.read_text().split() + ["0"] * 144
    copy.write_text(" ".join(terms))
    check(["--print-problem-id", "-s", sym, copy], 0, "problem " + identity)
    for first in (1, 145, 289):
        changed = terms.copy()
        changed[first] = str(int(changed[first]) + 1)
        copy.write_text(" ".join(changed))
        check(resume + ["-s", sym, copy], 1, "different problem")
    assert state.read_bytes() == saved

    # A v10 file has the same arrays but no problem identity. Successful
    # migration binds subsequent saves to the verified instance.
    legacy = tmp / "legacy"
    lines[0] = "QAP-STATE 10"
    lines[1] = lines[1].split(" problem ")[0]
    legacy.write_text("\n".join(lines) + "\n")
    check(base + ["-r", legacy, "--allow-settings-change", nug], 1, "--allow-legacy-state")
    check(base + ["-r", legacy, "--allow-legacy-state", "-o", state, nug], 0, "identity unverified")
    upgraded = state.read_text().splitlines()
    assert upgraded[:2] == saved.decode().splitlines()[:2] and "nodes 0" in upgraded
    check(resume + overrides + ["-s", sym, had], 1, "different problem")
    print("ok   checkpoint writes, instance and symmetry identity, legacy migration")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--solver", default=os.path.join(ROOT, "latest", "bnbdrv"))
    p.add_argument("--slice", type=float, default=0.2, help="CPU seconds per slice")
    args = p.parse_args()
    solver = os.path.abspath(args.solver)
    with tempfile.TemporaryDirectory(prefix="qap-checkpoint-") as work:
        checkpoint_checks(solver, Path(work))
    tmp = tempfile.mkdtemp(prefix="qap-resume-")

    failures = 0
    for name, ub in CASES:
        dat = os.path.join(ROOT, "qaplib", name + ".dat")
        base = ["-p", "PARAM/default.par"] + (["-u", str(ub)] if ub is not None else [])
        rc, full = run(solver, base + [dat])
        if rc != 0:
            print(f"FAIL {name}: straight run exited {rc}")
            failures += 1
            continue

        state = os.path.join(tmp, name + ".state")
        rc, out = run(solver, base + ["-o", state, "-t", str(args.slice), dat])
        slices, objectives = 1, re.findall(r"New objective value:\s*(\S+)", out)
        while rc == 3:
            rc, out = run(solver, ["-p", "PARAM/default.par", "-o", state,
                                   "-t", str(args.slice), "-r", state, dat])
            objectives += re.findall(r"New objective value:\s*(\S+)", out)
            slices += 1
        if rc != 0:
            print(f"FAIL {name}: slice {slices} exited {rc}")
            failures += 1
            continue

        a, b = summary(full), summary(out)
        b["objective"] = objectives[-1] if objectives else None
        diffs = [k for k in a if a[k] != b[k]]
        if diffs:
            failures += 1
            print(f"FAIL {name}: differs after {slices} slices in "
                  + ", ".join(f"{k} ({a[k]} vs {b[k]})" for k in diffs))
        else:
            print(f"ok   {name}: {slices} slices, nodes {a['nodes']}, "
                  f"objective {a['objective'] or ub}")
        if slices == 1:
            print(f"     (note: {name} finished within one slice; lower --slice to test resuming)")

    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    print(f"\n{len(CASES) - failures}/{len(CASES)} resume cases identical")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
