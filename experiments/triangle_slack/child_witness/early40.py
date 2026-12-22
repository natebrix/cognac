"""At tai40b 23:31, test a 1,000-step CP exit on the replay40 warm input."""
import argparse
import csv
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from replay40 import ROOT, FIELDS, OPT, State, check, collect, run


def main(out, solver, summarize):
    start = out / "c31-w1-in.state"
    warm = State(str(start))
    check(not warm.found and warm.obj == OPT + 1 and len(warm.nodes) == 1, "wrong starting state")
    text = (out / "witness.par").read_text()
    check("cut.rc_child_witness = 1" in text and "cut.cp_iters = 6000" in text
          and "cut.rc_nodes = 0" in text and "cut.rc_child_nodes = 20000" in text, "unexpected replay policy")
    text = text.replace("cut.cp_iters = 6000", "cut.cp_iters = 1000")
    destination = out / ("early40-check.csv" if summarize else "early40.csv")
    with destination.open("x", newline="") as f:
        fields = ["parent_limit", "child_limit", "cp_iters", *FIELDS]
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for parent, child in [(0, 20000), (5000000, 20000), (0, 1000000)]:
            name = f"early-p{parent}" if child == 20000 else f"early-c{child}"
            policy = out / (name + ".par")
            par = text.replace("cut.rc_nodes = 0", f"cut.rc_nodes = {parent}")
            par = par.replace("cut.rc_child_nodes = 20000", f"cut.rc_child_nodes = {child}")
            if summarize:
                check(policy.read_text() == par, "wrong CP or RC limits")
                state = State(str(out / (name + ".state")))
            else:
                with policy.open("x") as stream:
                    stream.write(par)
                state = run(solver, out, name, policy, 1, ["--allow-settings-change", "-r", start])
            dnn = (out / (name + ".dnn")).read_text().split("|")
            cp = dnn[2].split()
            iters = int(cp[cp.index("iters") + 1])
            check(iters <= 1000, "CP limit ignored")
            row = collect(out, name, 1, "23:31", 1, state, parent)
            writer.writerow({"parent_limit": parent, "child_limit": child, "cp_iters": iters, **row})
            print(name, row, flush=True)
            f.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="directory produced by replay40.py")
    parser.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    parser.add_argument("--summarize", action="store_true", help="recheck existing trial files only")
    args = parser.parse_args()
    main(args.out.resolve(), args.solver.resolve(), args.summarize)
