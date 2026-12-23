#!/usr/bin/env python3
"""Check the count rows (cut.hyper) and the interchange rows (cut.swap) of the cut phase (latest/dnncut.C).

  python3 tests/rows_test.py [--solver PATH]

On nug18 with tests/par/rows.par (pool, grid regions, cut phases, strong branching, a gap-gated block):
 * unset, neither setting enters the settings hash (the hash is the one of a file that sets only
   cut.swap_eff, which acts only with cut.swap), and either one set changes it;
 * cut.hyper = K:S:T (T searches a region) separates rows at the root, and a malformed value is refused;
 * with both set and the pool check on (QAP_DNN_POOL_CHECK: every pool term against random
   permutations, every interchange row against its exchange's cost difference) the run ends on the
   optimum, and its DNN trace shows rows separated (hyper, swap A/N) and inherited (kept4, kept_swap);
 * a state written at depth 2 with both set resumes to the optimum, with both set and, under
   --allow-settings-change, with both unset: the count rows of the pool are then still priced
   (kept4) and the interchange rows dropped (no kept_swap, no swap A/N);
 * a state written with both unset resumes with both unset and no override.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAT = os.path.join(ROOT, "qaplib", "nug18.dat")
OPT = 1930
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
ROWS = {"cut.hyper": "300:6", "cut.swap": "50", "cut.swap_eff": "0"}   # every violated interchange row: nug18 has few strong ones


def recipe(tmp, name, keys):
    """tests/par/rows.par with `keys` added to its [settings]"""
    text = open(os.path.join(ROOT, "tests", "par", "rows.par")).read()
    add = "".join(f"{k} = {v}\n" for k, v in keys.items())
    path = os.path.join(tmp, name + ".par")
    with open(path, "w") as f:
        f.write(text.replace("[settings]\n", "[settings]\n" + add, 1))
    return path


def solve(solver, par, tmp, extra=(), trace=None, check=False):
    env = dict(ENV)
    if trace:
        env["QAP_DNN_TRACE"] = trace
    if check:
        env["QAP_DNN_POOL_CHECK"] = "100"
    r = subprocess.run([solver, "-p", par, "-u", str(OPT + 2)] + list(extra) + [DAT],
                       cwd=tmp, capture_output=True, text=True, env=env)
    return r.returncode, r.stdout + r.stderr


def settings_hash(text):
    m = re.search(r"^settings \d+ hash (\w+)", text, re.M)
    return m.group(1) if m else None


def best(text):
    v = re.findall(r"New objective value: (\d+)", text)
    return int(v[-1]) if v else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solver", default=os.path.join(ROOT, "latest", "bnbdrv"))
    solver = os.path.abspath(ap.parse_args().solver)
    bad = []

    def expect(ok, what):
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            bad.append(what)

    with tempfile.TemporaryDirectory() as tmp:
        off = recipe(tmp, "off", {})
        on = recipe(tmp, "on", ROWS)

        # the settings hash
        h = {}
        for name, keys in [("off", {}), ("eff", {"cut.swap_eff": "0.5"}), ("hyper", {"cut.hyper": ROWS["cut.hyper"]}),
                           ("swap", {"cut.swap": ROWS["cut.swap"]})]:
            code, text = solve(solver, recipe(tmp, "h_" + name, keys), tmp, ["-d", "0", "-o", os.path.join(tmp, "h.state")])
            h[name] = settings_hash(text)
            expect(code == 0 and h[name], f"{name}: a hash ({h[name]})")
        expect(h["off"] == h["eff"], "cut.swap_eff without cut.swap does not change the hash")
        expect(len({h["off"], h["hyper"], h["swap"]}) == 3, "cut.hyper and cut.swap each change the hash")

        # cut.hyper = K:S:T, the searches a region
        tr = os.path.join(tmp, "t.dnn")
        code, text = solve(solver, recipe(tmp, "t", {"cut.hyper": ROWS["cut.hyper"] + ":200"}), tmp,
                           ["-d", "0", "-o", os.path.join(tmp, "h.state")], trace=tr)
        lines = open(tr).read() if os.path.exists(tr) else ""
        expect(code == 0 and re.search(r" hyper [1-9]\d* hyper_active \d+", lines) is not None and settings_hash(text) != h["hyper"],
               "cut.hyper = K:S:T separates rows at the root, under its own hash")
        for text_ in ["300:6:", "300:6:0", "300:6x"]:
            code, text = solve(solver, recipe(tmp, "bad", {"cut.hyper": text_}), tmp, ["-d", "0"])
            expect(code != 0, f"cut.hyper = {text_} is refused")

        # both set, pool check on
        tr = os.path.join(tmp, "on.dnn")
        code, text = solve(solver, on, tmp, trace=tr, check=True)
        lines = open(tr).read() if os.path.exists(tr) else ""
        expect(code == 0 and best(text) == OPT, f"both set, pool check: ends on {OPT} (exit {code}, {best(text)})")
        for mark in [r" hyper \d+ hyper_active \d+", r" swap \d+/\d+", r" kept4 \d+", r" kept_swap \d+"]:
            expect(re.search(mark, lines) is not None, f"both set: the DNN trace has '{mark}'")

        # a depth-2 state with both set, resumed with both set and with both unset
        state = os.path.join(tmp, "on.state")
        code, text = solve(solver, on, tmp, ["-d", "2", "-o", state])
        expect(code == 0 and os.path.exists(state), "both set: a depth-2 state")
        code, text = solve(solver, on, tmp, ["-r", state], check=True)
        expect(code == 0 and best(text) == OPT, f"both set: the state resumes to {OPT} (exit {code}, {best(text)})")
        code, text = solve(solver, off, tmp, ["-r", state])
        expect(code != 0, "both unset: the state of a run with both set is refused without an override")
        tr = os.path.join(tmp, "mixed.dnn")
        code, text = solve(solver, off, tmp, ["-r", state, "--allow-settings-change"], trace=tr, check=True)
        lines = open(tr).read() if os.path.exists(tr) else ""
        expect(code == 0 and best(text) == OPT, f"both unset, override: the state resumes to {OPT} (exit {code}, {best(text)})")
        expect(" kept4 " in lines, "both unset, override: the pool's count rows are still priced")
        expect(" kept_swap " not in lines and re.search(r" swap \d+/\d+", lines) is None,
               "both unset, override: the pool's interchange rows are dropped")

        # both unset: a state resumes with no override
        state = os.path.join(tmp, "off.state")
        code, text = solve(solver, off, tmp, ["-d", "2", "-o", state])
        code, text = solve(solver, off, tmp, ["-r", state])
        expect(code == 0 and best(text) == OPT, f"both unset: a depth-2 state resumes to {OPT} (exit {code}, {best(text)})")

    print("rows_test:", "FAILED" if bad else "passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
