"""Collect, measure and check the preselected warm sibling pairs."""

import argparse
import csv
import json
import subprocess
import sys
import time
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "warm"))
from collect import ROOT, cases, collect, rows
from replay import cpu
from residual import cache, prepare, run
from transpose import check

MANIFEST = HERE / "cases.csv"


def line_info(case, fix, trace):
    name = case["instance"]
    key = case["parent"] + "," + fix
    raw = trace[key]
    assert raw[7] == "B"
    n, _, *opt = map(int, (ROOT / "QAPSOLN" / f"{name}.sln").read_text().split())
    pairs = [list(map(int, p.split(":"))) for p in key.split(",")]
    on = all(opt[i] - 1 == j for i, j in pairs)
    cells, objects = [[i for i in range(n) if i not in used] for used in zip(*pairs)]
    line = raw[9]
    side = cells if line[0] == "r" else objects
    local = line[0] + str(side.index(int(line[1:])))
    assert line[0] in "rc"
    # Count the work rooted at each actual child once (including the child).
    costs = Counter()
    for path, data in trace.items():
        if path.startswith(key + ","):
            child = path[len(key) + 1 :].split(",")[0]
            costs[child] += Decimal(data[11])
    assert len(costs) == int(raw[10]) <= len(side)
    return cells, objects, line, local, costs, opt if on else None


def lookahead(args, tag, case, fix, trace, details):
    cells, objects, line, local, costs, opt = line_info(case, fix, trace)
    row = {"case": tag, "fix": fix, "line": line}
    start, tic = time.process_time() + cpu(), time.monotonic()
    record = prepare(args.data, tag, fix, False, not args.raw, case)
    if not record:
        return dict(row, outcome="already_pruned")
    buf, poly, m, *_ = record
    cmd = [args.binary, "--line", local]
    if not args.raw:
        cmd.append("--cached")
    out = subprocess.check_output(cmd, input=buf, timeout=30)
    wall, spent = time.monotonic() - tic, time.process_time() + cpu() - start
    results = [json.loads(s) for s in out.splitlines()]
    assert len(results) == m
    decisions = {}
    for result in results:
        loss = poly - result["gl"] / 256
        assert -1e-4 <= loss <= (m + 1) ** 2 / 256 + 1e-4
        i, j = cells[result["cell"]], objects[result["object"]]
        child = f"{i}:{j}"
        decision = result["decision"]
        if opt and opt[i] - 1 == j:
            assert decision in ("limit", "open")
        if child not in costs:  # Already removed before branching in the trace.
            continue
        decisions[child] = decision
        if details:
            details.writerow(
                dict(
                    row,
                    child=child,
                    decision=decision,
                    nodes=result["nodes"],
                    leaves=result["leaves"],
                    history_s=costs[child],
                )
            )
    assert decisions.keys() == costs.keys()
    counts = Counter(decisions.values())
    closed = [k for k, v in decisions.items() if v not in ("limit", "open")]
    for stage in ["outer", "outer_lap", "pair_lap", "search", "limit", "open"]:
        row[stage] = counts[stage]
    return dict(
        row,
        outcome="tested",
        children=len(costs),
        pruned=len(closed),
        nodes=sum(r["nodes"] for r in results),
        cpu=round(spent, 5),
        wall=round(wall, 5),
        history_pruned_s=sum(costs[c] for c in closed),
        history_s=sum(costs.values()),
    )


def execute(args):
    manifest = cases(args.manifest)
    tags = args.tags or list(manifest)
    if args.action == "check":
        with args.results.open() as f:
            for row in csv.DictReader(f):
                if row["case"] in tags and row["mode"] == "staged" and row["completed"]:
                    check(args.binary, args.data, row, manifest[row["case"]])
        return
    if args.action == "measure":
        cols = "case fix mode path baseline goal outcome bound gain nodes leaves poly_loss cpu wall cp_used cp_limit cp_prune interrupted completed"
    elif args.action == "line":
        cols = "case fix line outcome children outer outer_lap pair_lap search limit open pruned nodes cpu wall history_pruned_s history_s"
        trace = {}
        details = None
        if args.details:
            fields = "case fix line child decision nodes leaves history_s"
            details = csv.DictWriter(
                args.details, fieldnames=fields.split(), lineterminator="\n"
            )
            details.writeheader()
    if args.action in ("line", "measure"):
        out = csv.DictWriter(sys.stdout, fieldnames=cols.split(), lineterminator="\n")
        out.writeheader()
    for tag in tags:
        case = manifest[tag]
        if args.action == "collect":
            collect(args.binary, args.data, tag, case)
            continue
        if args.action == "line" and case["instance"] not in trace:
            trace[case["instance"]] = rows(case["instance"])
        for fix in case["children"].split(","):
            if args.action == "cache":
                cache(args, tag, fix, case)
            elif args.action == "measure":
                for mode in ("staged", "outer_staged"):
                    out.writerow(run(args, tag, fix, mode, case=case))
                    sys.stdout.flush()
            elif args.action == "line":
                out.writerow(
                    lookahead(args, tag, case, fix, trace[case["instance"]], details)
                )
                sys.stdout.flush()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["collect", "measure", "line", "check", "cache"])
    p.add_argument("binary", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("tags", nargs="*")
    p.add_argument(
        "--details", type=argparse.FileType("x"), help="save individual line decisions"
    )
    p.add_argument("--manifest", type=Path, default=MANIFEST)
    p.add_argument("--results", type=Path, default=HERE / "staged.csv")
    p.add_argument(
        "--cached",
        action="store_false",
        dest="raw",
        help="replay post-LAP inputs (exclude setup)",
    )
    options = p.parse_args()
    if not options.raw and options.action not in ("measure", "line"):
        p.error("--cached is for measure or line only")
    options.seconds = 5.0
    options.binary = options.binary.resolve()
    execute(options)
