"""Compare the unmodified solver with a single 100k frozen exit test on a shadow hit."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report import PROD_FIELDS, check_frozen, parse, production, read, write
from frontier import State
from run import build, parent_path, solve


def baseline(out, cases, collect):
    nodes = read(out / "nodes.csv")
    probes = read(out / "probes.csv")
    rows = []
    if not collect:
        build(out, "stop")
    for case in cases:
        group, fix = case.split(".")
        node, = [n for n in nodes if n["group"] == group and n["child"] == fix]
        p, = [p for p in probes if p["group"] == group and p["child"] == fix and p["when"] == "exit"]
        if "1" not in (p["proof"], p["retry_proof"]) or node["control"] == "1":
            raise ValueError(f"Expected an off-path frozen exit proof at {case}")
        tag = "check." + case
        fast = "stop." + case
        path = parent_path(out, group) + "," + fix
        if not collect:
            solve(out, tag, path, out / f"{case}.state")
            solve(out, fast, path, out / f"{case}.state", stop=True)
        result = production(out, tag, path)
        check_frozen(node, result)
        stopped = production(out, fast, path)
        log = (out / f"{fast}.log").read_text().splitlines()
        test, = [parse(x) for x in log if x.startswith("stop it=")]
        visits = p["visits"] if p["proof"] == "1" else p["retry_visits"]
        if (test["proof"] != "1" or test["visits"] != visits or test["fixed"] != p["fixed"] or
                test["first"] != node["first"] or test["it"] != node["it"] or
                stopped["status"] != "D" or float(stopped["bound"]) != 608215055 or int(stopped["cp_it"])):
            raise ValueError(f"Direct exit test disagrees with the paired run at {case}")
        state = State(out / f"{fast}.state")
        if state.nodes or state.found or state.obj != 608215055:
            raise ValueError(f"Did not close the node cleanly at {case}")
        print(f"{case} matched, production CP {result['cp_it']} steps in {result['cp_s']} CPU s, "
              f"node CPU {result['parent_s']} -> {stopped['parent_s']}")
        rows.append(dict(group=group, child=fix, **result, proof_s=test["cpu"], visits=visits,
                         stop_s=stopped["parent_s"], stop_status=stopped["status"], stop_bound=stopped["bound"]))
    write(out / "baseline.csv", rows, "group child " + PROD_FIELDS +
          " proof_s visits stop_s stop_status stop_bound")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("cases", nargs="+", help="group.child, e.g. 50.13:23")
    parser.add_argument("--collect", action="store_true", help="only parse existing check logs")
    args = parser.parse_args()
    baseline(args.out.resolve(), args.cases, args.collect)
