"""Replay one warm node every ten steps, with and without pair costs."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report import parse, read, write
from run import build, child, parent_path


def detail(out, case, collect):
    group, fix = case.split(".")
    node, = [n for n in read(out / "nodes.csv") if n["group"] == group and n["child"] == fix]
    original = [p for p in read(out / "probes.csv") if p["group"] == group and p["child"] == fix]
    if [p["when"] for p in original] != ["live", "exit"]:
        raise ValueError("Choose a node open through both probes")
    if not collect:
        build(out, "detail")
        child(out, node, detail=True)
    lines = (out / f"detail.{case}.log").read_text().splitlines()
    inp, = [parse(x) for x in lines if x.startswith("input m=")]
    arms = [parse(x) for x in lines if x.startswith("arm ")]
    if (inp["history"] != parent_path(out, group)+","+fix or lines[-1] != "paired identical" or
            len(arms) != 2 or any(a[k] != node[k] for a in arms for k in ("first", "primal", "it", "status"))):
        raise ValueError("Frozen replay differs")
    probes = [parse(x) for x in lines if x.startswith("probe ")]
    extra = [parse(x) for x in lines if x.startswith("detail ")]
    expected = [*range(50, int(node["it"]), 10), int(node["it"])]
    if any([int(p["it"]) for p in records] != expected for records in (probes, extra)):
        raise ValueError("Unexpected detail schedule")
    rows = []
    for p, e in zip(probes, extra):
        if p["ready"] != "1":
            raise ValueError("No certificate")
        if p["it"] in ("50", node["it"]):
            ref = original[0 if p["it"] == "50" else 1]
            if any(p[k] != ref[k] for k in p if not k.endswith("_s") and k != "cpu"):
                raise ValueError("Original probe differs")
        hit = p["proof"] == "1" or p["retry_proof"] == "1"
        if hit != (e["full"] == "1" and int(e["visits"]) <= 100000):
            raise ValueError("Inconsistent proof at 100k")
        if hit and e["visits"] != (p["visits"] if p["proof"] == "1" else p["retry_visits"]):
            raise ValueError("Different visit counts at the same proof")
        if node["control"] == "1" and "1" in (e["full"], e["outer"]):
            raise ValueError("Lost published solution")
        rows.append(dict(group=group, child=fix, best=p["best"], gl=p["gl"], fixed=p["fixed"],
                         excluded=p["excluded"], smallest=p["smallest"], **e))
        print(p["it"], p["gl"], e["visits"], e["full"], e["outer_visits"], e["outer"])
    write(out / "detail.csv", rows, "group child it best gl fixed excluded smallest full visits leaves "
          "outer outer_visits outer_leaves")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("case", help="group.child, e.g. 50.13:23")
    parser.add_argument("--collect", action="store_true", help="only parse an existing detail log")
    args = parser.parse_args()
    detail(args.out.resolve(), args.case, args.collect)
