"""Recompute GL independently and recheck recorded exclusions with the QAP sides exchanged."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "warm"))
from transpose import reorder
from verify import recompute_gl

from bench import MANIFEST, cases, line_info, prepare, rows


def recheck(binary, data, case, fix, trace, details):
    tag = case["tag"]
    cells, objects, _, local, costs, _ = line_info(case, fix, trace)
    relevant = {r["child"]: r for r in details if r["case"] == tag and r["fix"] == fix}
    record = prepare(data, tag, fix, False, False, case)
    if not record:
        assert not relevant
        print(tag, fix, "already pruned")
        return
    assert relevant.keys() == costs.keys()
    buf, _, m, goal, *_ = record
    prefix = tag + "." + fix.replace(":", "-") + ".pool.residual"
    a = np.fromfile(data / prefix, dtype="<i8").reshape((m * m + 1,) * 2)
    gl = recompute_gl(a, m)
    # Running the reversed search may visit a different number of nodes.
    # Full proofs must have the same set of affordable leaves in either order.
    pending = {c for c, r in relevant.items() if r["decision"] != "limit"}
    matched = []
    for swap in (True, False):
        if not pending:
            break
        if swap:
            flipped = ("c" if local[0] == "r" else "r") + local[1:]
        else:
            flipped = local[0] + str(m - 1 - int(local[1:]))
        out = subprocess.check_output(
            [binary, "--verify-line", flipped],
            input=reorder(buf, goal, swap),
            timeout=90,
        )
        before = len(pending)
        seen = set()
        for line in out.splitlines():
            r = json.loads(line)
            assert r["gl"] == gl
            i, j = r["cell"], r["object"]
            i, j = (j, i) if swap else (m - 1 - i, m - 1 - j)
            child = f"{cells[i]}:{objects[j]}"
            seen.add(child)
            if child not in pending or r["decision"] == "limit":
                continue
            original = relevant[child]
            assert int(original["leaves"]) == r["leaves"]
            assert (original["decision"] == "open") == (r["decision"] == "open")
            pending.remove(child)
        assert relevant.keys() <= seen
        matched.append(before - len(pending))
    print(
        tag,
        fix,
        "GL",
        gl,
        "matched (transposed, then reversed if needed)",
        matched,
        "pending",
        sorted(pending),
        flush=True,
    )
    assert not pending


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("details", type=Path)
    p.add_argument("tags", nargs="*")
    p.add_argument("--manifest", type=Path, default=MANIFEST)
    args = p.parse_args()
    with args.details.open() as file:
        details = list(csv.DictReader(file))
    manifest = cases(args.manifest)
    traces = {}
    for tag in args.tags or manifest:
        case = manifest[tag]
        name = case["instance"]
        if name not in traces:
            traces[name] = rows(name)
        for fix in case["children"].split(","):
            recheck(args.binary.resolve(), args.data, case, fix, traces[name], details)
