"""Replay residual-cost screening at matched child checkpoints (little-endian x86)."""

import argparse
import csv
import gzip
import json
import math
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from collect import HERE, ROOT, cases
from replay import cpu, fields, validate


def prepare(data, tag, child, use_cuts, cached, case=None):
    if case is None:
        case = cases()[tag]
    name = case["instance"]
    log = (data / (tag + ".log")).read_text()
    head = fields(log.split("PARENT ")[1].splitlines()[0])
    cutoff = float(head["cutoff"])
    goal = math.floor(cutoff) + 1
    block = log.split("CHILD-SPEC " + child + "\n")[1].split("CHILD-SPEC ")[0]
    frozen = fields(block.split("FROZEN " + child + " ")[1].splitlines()[0])
    assert int(frozen["kept"]) > 0 and "start=b" in block
    assert len(block.split("RESIDUAL ")) <= 2
    first = max(float(frozen["bound"]), float(head["best"]))
    if "RESIDUAL " not in block:
        if "PHASE " in block:
            first = max(
                first,
                float(
                    fields(block.split("PHASE " + child + " ")[1].splitlines()[0])[
                        "best"
                    ]
                ),
            )
        if first <= cutoff:
            raise ValueError(f"No residual for open node {tag} {child}")
        return None
    info = fields(block.split("RESIDUAL ")[1].splitlines()[0])
    check = fields("CHECK " + block.split("CHECK ")[1].splitlines()[0])
    assert int(check["CHECK"]) == (2400 if name == "tai50b" else 1000)
    base = max(first, float(check["best"]))
    if base > cutoff:
        return None
    shift, margin, poly = (float(info[k]) for k in ["shift", "margin", "poly"])
    assert (
        0 <= margin < 1e6
        and abs(shift) < 1e12
        and abs(poly) < 1e12
        and abs(shift + poly - margin - float(check["current"])) < 1e-4
    )
    path = data / (tag + "." + child.replace(":", "-") + ".pool")
    validate(path, fields(block.split("SNAPSHOT ")[1].splitlines()[0]), check)
    mat = np.fromfile(ROOT / "qaplib" / (name + ".dat"), dtype=np.int64, sep=" ")
    n = int(mat[0])
    dist, flow = mat[1:].reshape(2, n, n)
    pairs = [
        list(map(int, p.split(":"))) for p in (case["parent"] + "," + child).split(",")
    ]
    sol = list(map(int, (ROOT / "QAPSOLN" / (name + ".sln")).read_text().split()))
    on = all(sol[i + 2] - 1 == j for i, j in pairs)
    fx, fy = map(list, zip(*pairs))
    cells = [i for i in range(n) if i not in fx]
    objs = [i for i in range(n) if i not in fy]
    m = len(objs)
    const = int((dist[np.ix_(fx, fx)] * flow[np.ix_(fy, fy)]).sum())
    # Preserve the two directions of the asymmetric original flows.
    linear = (
        flow[np.ix_(objs, fy)] @ dist[np.ix_(cells, fx)].T
        + flow[np.ix_(fy, objs)].T @ dist[np.ix_(fx, cells)]
    )

    def line(x):
        return " ".join(map(str, x.ravel()))

    p = path.read_text().strip().split("/")
    masks = [
        sum(1 << cells.index(int(x)) for x in s.split(","))
        for s in p[3].strip(";").split(";")
    ]
    cuts = []
    for s in p[-1].strip(";").split(";") if use_cuts else []:
        t, r, _, w, *ids = s.split(",")
        val = int(math.nextafter(float(w), 0) * 256)
        cuts.append(
            " ".join(
                map(str, [t, masks[int(r)], *[objs.index(int(i)) for i in ids], val])
            )
        )
    if cached:
        with gzip.open(str(path) + ".rc.gz", "rt") as file:
            payload = file.read()
    else:
        res = np.fromfile(str(path) + ".residual", dtype="<i8")
        assert len(res) == (m * m + 1) ** 2
        payload = line(res)
    # Include the full certificate margin, then sacrifice one extra unit.
    lines = [
        f"{m} {math.floor(shift - margin - 1)} {goal} {len(cuts)}",
        line(flow[np.ix_(objs, objs)]),
        line(dist[np.ix_(cells, cells)]),
        *cuts,
        payload,
        str(const),
        line(linear),
    ]
    return (
        ("\n".join(lines) + "\n").encode(),
        poly,
        m,
        goal,
        base,
        sol[1] if on else None,
        block,
        cutoff,
    )


def run(args, tag, child, mode, save=None, case=None):
    staged = mode in ("staged", "outer_staged")
    start = time.monotonic()
    tcpu = time.process_time() + cpu()
    data = prepare(args.data, tag, child, mode == "both+triangles", not args.raw, case)
    row = {"case": tag, "fix": child, "mode": mode}
    if data is None:
        return dict(row, outcome="already_pruned", cpu=0, wall=0)
    buf, poly, m, goal, base, optimum, block, cutoff = data
    cmd = [args.binary]
    if not args.raw:
        cmd.append("--cached")
    if mode in ("outer", "outer_staged"):
        cmd.append("--outer")
    if staged:
        cmd.extend(["--first", str(math.ceil(base + 100000))])
    if save:
        cmd.extend(["--save", save])
    outcome = "timeout"
    after = base
    try:
        back = subprocess.run(
            cmd,
            input=buf,
            timeout=max(0, args.seconds - (time.monotonic() - start)),
            check=True,
            stdout=subprocess.PIPE,
        )
        if time.monotonic() - start > args.seconds:
            raise subprocess.TimeoutExpired(cmd, args.seconds)
        records = back.stdout
    except subprocess.TimeoutExpired as exc:
        # Only newline-terminated records were completed before the timeout.
        records = (exc.stdout or b"") if staged else b""
        if staged:
            row["interrupted"] = 1
    records = [json.loads(line) for line in records.split(b"\n")[:-1]]
    if records:
        out = records[-1]
        gap = poly - out["gl"] / 256
        assert -1e-4 <= gap <= (m + 1) ** 2 / 256 + 1e-4
        after = max(base, out["bound"])
        outcome = "prune" if after >= goal else "gain" if after > base else "flat"
        row.update(
            bound=out["bound"],
            nodes=out["nodes"],
            leaves=out["leaves"],
            poly_loss=round(gap, 4),
        )
        if staged:
            row["completed"] = " ".join(str(r["target"]) for r in records)
    wall = time.monotonic() - start
    spent = time.process_time() + cpu() - tcpu
    if optimum is not None and after > optimum:
        raise ValueError("inconsistent result on known solution path")
    checks = [fields(s) for s in block.splitlines() if s.startswith("CHECK ")]
    first = float(checks[0]["cpu"])

    def cp(t):
        return max(
            [base] + [float(x["best"]) for x in checks if float(x["cpu"]) - first <= t]
        )

    assert float(checks[-1]["cpu"]) - first >= args.seconds or cp(args.seconds) > cutoff
    return dict(
        row,
        path="on" if optimum is not None else "off",
        outcome=outcome,
        cpu=round(spent, 5),
        wall=round(wall, 5),
        goal=goal,
        baseline=round(base, 4),
        gain=round(after - base, 4),
        cp_used=round(cp(spent) - base, 4),
        cp_limit=round(cp(args.seconds) - base, 4),
        cp_prune=int(cp(args.seconds) > cutoff),
    )


def cache(args, tag, child, case=None):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "cache"
        row = run(args, tag, child, "both", path, case)
        if row["outcome"] == "already_pruned":
            return
        data = path.read_bytes()
        outfile = args.data / (tag + "." + child.replace(":", "-") + ".pool.rc.gz")
        outfile.write_bytes(gzip.compress(data, mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("tags", nargs="*")
    parser.add_argument("--data", type=Path, default=HERE / "data")
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument(
        "--raw",
        action="store_true",
        help="include reading the dense quantized matrix and solving every LAP",
    )
    parser.add_argument(
        "--save-cache",
        action="store_true",
        help="write compact .rc.gz fixtures for replay",
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="start at a gain of 100,000 and increase by 50,000 within the same time limit",
    )
    args = parser.parse_args()
    args.binary = args.binary.resolve()
    if not 0 < args.seconds <= 5 or (args.save_cache and not args.raw):
        parser.error("choose a budget in (0,5] and use --raw for cache export")
    cols = "case fix mode path baseline goal outcome bound gain nodes leaves poly_loss cpu wall cp_used cp_limit cp_prune"
    if args.staged:
        cols += " interrupted completed"
    out = csv.DictWriter(sys.stdout, fieldnames=cols.split(), lineterminator="\n")
    if not args.save_cache:
        out.writeheader()
    for tag in args.tags or cases():
        for child in cases()[tag]["children"].split(","):
            if args.save_cache:
                cache(args, tag, child)
            else:
                for mode in (
                    ("staged",) if args.staged else ("both", "outer", "both+triangles")
                ):
                    out.writerow(run(args, tag, child, mode))
                    sys.stdout.flush()
