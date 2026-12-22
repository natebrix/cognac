"""Replay a matching terminal CP check and triangle pool. See README.md."""

import argparse
import csv
from decimal import Decimal as D, ROUND_FLOOR
import math
import os
from pathlib import Path
import re
import resource
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def generate(o, case, dat, tag):
    grid = case["instance"].startswith("sko")
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1")
    if grid:
        shape = "7:7" if case["instance"] == "sko49t" else "6:7"
        env.update(
            SCHED="two,f=1.6667,t=60,w=0.25,wc=1.4", GRID=f"{shape}:1:{case['cp']}"
        )
        env.pop("REGIONS", None)
    else:
        regions = (
            REPO
            / "experiments/bound_lab/regions/regions"
            / (case["instance"] + ".comb.txt")
        )
        env.update(
            SCHED="w=0.36,wc=2.88", GRID=f"0:0:0:{case['cp']}", REGIONS=str(regions)
        )
    cmd = [
        o.probe,
        "-i",
        case["first"],
        "-s",
        "0",
        "-H",
        "0",
        "-l",
        "1",
        "-dumpY",
        str(tag),
        "-B",
        ".3" if grid else ".21",
        "-G",
        "1",
        "-g",
        "1",
        "-d",
        "3",
        "-L",
        "2",
        "-r",
        "40" if grid else "120",
        "-k",
        case["every"],
        "-T",
        "1",
    ]
    if case["fixes"] != "-":
        cmd.extend(["-x", case["fixes"]])
    if case["name"] == "sko49-d3":
        cmd.append("-v")
    with tag.with_suffix(".log").open("x") as log:
        subprocess.run([*cmd, dat], env=env, stdout=log, check=True)


def replay(o, case, writer):
    tag = o.data / case["name"]
    dat = REPO / "qaplib" / (case["instance"] + ".dat")
    if o.probe:
        generate(o, case, dat, tag)
    log = tag.with_suffix(".log").read_text()
    line = [s for s in log.splitlines() if s.startswith("cp it ")][-1]
    if int(line.split()[2]) != int(case["cp"]):
        raise ValueError("wrong check iteration")
    ell = D(line.split()[4])
    best = D(re.search(r"cutlb=(\S+)", log)[1])
    m = int(re.search(r"RESULT node=0 m=(\d+)", log)[1])
    active = int(re.search(r" active (\d+)", line)[1])
    hsum = float(re.search(r" hsum (\S+)", line)[1])
    pool = tag.with_suffix(".pool")
    p = pool.read_text().strip().split("/")
    cuts = [s.split(",") for s in p[5].split(";") if s]
    if (
        not ell.is_finite()
        or p[0] != "P1"
        or p[1] != str(int(case["instance"].startswith("sko")))
        or active != len(cuts)
        or active != int(p[4])
        or not math.isclose(
            hsum, math.fsum(float(c[3]) for c in cuts if c[0] == "3"), rel_tol=5.1e-6
        )
    ):
        raise ValueError(f"unmatched pool {tag}")

    def call(cmd):
        return subprocess.check_output(cmd, text=True, timeout=o.timeout).splitlines()

    for t in case["budgets"].split():
        T = int(t)
        args = [o.slack, pool, str(m), p[2], t]
        # The diagnostic is separate and its cost is not included in the GL arm.
        try:
            minimum = next(
                s.split()[2] for s in call(args) if s.startswith("lower bound ")
            )
        except subprocess.TimeoutExpired:
            minimum = "timeout"
        target = math.ceil(ell) + T
        start = 4 if case["instance"].startswith("sko") else 1
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        try:
            result = call([*args, dat, case["fixes"], str(target), str(start), "1"])[
                -1
            ].split()
            if result[0] != "checked":
                raise ValueError(result)
            row = dict(zip(result[::2], result[1::2]))
            bound = min(ell + T, D(row["lower"]))
            fields = [
                row["checked"],
                row["gl"],
                row["pruned"],
                row["lower"],
                bound.quantize(D(".001"), rounding=ROUND_FLOOR),
            ]
        except subprocess.TimeoutExpired:
            fields = ["", "", "", "", "timeout"]
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        seconds = (after.ru_utime - before.ru_utime) + (
            after.ru_stime - before.ru_stime
        )
        writer.writerow(
            [case["name"], m, active, ell, best, T, minimum, *fields, round(seconds, 3)]
        )
        sys.stdout.flush()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("slack", type=Path)
    ap.add_argument("names", nargs="*")
    ap.add_argument("--timeout", type=float, default=10)
    ap.add_argument(
        "--probe",
        type=Path,
        help="regenerate with patched dnntest into an empty --data directory",
    )
    ap.add_argument("--data", type=Path, default=HERE / "data")
    o = ap.parse_args()
    o.slack = o.slack.resolve()
    if o.probe:
        o.probe = o.probe.resolve()
        o.data.mkdir(exist_ok=True, parents=True)
        if any(o.data.iterdir()):
            ap.error("select an empty directory with --data")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        "name,m,active,last_cert,best_cp,T,min_slack_capped,checked,gl_calls,pruned,low_slack_lb,bound,cpu_s".split(
            ","
        )
    )
    with (HERE / "cases.csv").open() as f:
        cases = list(csv.DictReader(f))
    if set(o.names) - {c["name"] for c in cases}:
        ap.error("unknown case")
    for case in cases:
        if not o.names or case["name"] in o.names:
            replay(o, case, writer)
