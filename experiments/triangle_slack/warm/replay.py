"""Run the time-limited postprocessor on the paired sibling checkpoints."""

import argparse
import csv
import math
import resource
import subprocess
import sys
import time
from decimal import ROUND_FLOOR
from decimal import Decimal as D
from pathlib import Path

from collect import HERE, ROOT, cases


def fields(line):
    x = line.split()
    assert len(x) % 2 == 0
    return dict(zip(x[::2], x[1::2]))


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def timed(cmd, seconds):
    start, tic = cpu(), time.monotonic()
    try:
        out = subprocess.check_output(cmd, text=True, timeout=seconds)
    except subprocess.TimeoutExpired:
        return None, cpu() - start, time.monotonic() - tic
    duration = time.monotonic() - tic
    if duration > seconds:
        return None, cpu() - start, duration
    last = fields(out.splitlines()[-1])
    assert "checked" in last and "lower" in last
    return last, cpu() - start, duration


def validate(pool, snapshot, check):
    if not pool.exists():
        raise ValueError(f"missing snapshot {pool}")
    p = pool.read_text().strip().split("/")
    if len(p) != 6 or p[:2] != ["P1", "0"]:
        raise ValueError(f"invalid pool {pool}")
    cuts = [s.split(",") for s in p[5].split(";") if s]
    hs = math.fsum(float(c[3]) for c in cuts if c[0] == "3")
    if (
        len(cuts) != int(p[4])
        or p[4] != snapshot["cuts"]
        or p[2] != snapshot["regions"]
        or not math.isclose(hs, float(check["hsum"]), rel_tol=1e-12, abs_tol=1e-10)
    ):
        raise ValueError(f"wrong snapshot {pool}")
    return p[2]


def paired(args, case):
    name, tag = case["instance"], case["tag"]
    n, opt, *perm = map(int, (ROOT / "QAPSOLN" / (name + ".sln")).read_text().split())
    optimal = {f"{i}:{j - 1}" for i, j in enumerate(perm)}
    m = n - len(case["parent"].split(",")) - 1
    hand = 2400 if n == 50 else 1000
    log = (args.data / (tag + ".log")).read_text()
    parent = fields(log.split("PARENT ")[1].splitlines()[0])
    cutoff = D(parent["cutoff"]).quantize(D(".0001"))
    assert int(parent["iterations"]) == hand and "WARM-ROUNDED to fp32" in log
    children = log.split("CHILD-SPEC ")[1:]
    assert [s.splitlines()[0] for s in children] == case["children"].split(",")
    for block in children:
        fix = block.splitlines()[0]
        fixes = case["parent"] + "," + fix
        on = optimal.issuperset(fixes.split(","))
        sample = {
            "case": tag,
            "fix": fix,
            "path": "on" if on else "off",
            "cutoff": cutoff,
        }
        frozen = fields(block.split("FROZEN " + fix + " ")[1].splitlines()[0])
        assert "start=b" in block and int(frozen["kept"]) > 0
        inherited = max(D(parent["best"]), D(frozen["bound"]))
        checks = [fields(s) for s in block.splitlines() if s.startswith("CHECK ")]
        if not checks:
            # A child that was already pruned is not a win for either arm.
            if "PHASE " in block:
                phase = fields(block.split("PHASE " + fix + " ")[1].splitlines()[0])
                inherited = max(inherited, D(phase["best"]))
            assert inherited > cutoff and not on
            yield dict(
                sample, baseline=inherited, outcome="already_pruned", cpu=0, wall=0
            )
            continue
        first = checks[0]
        current = D(first["current"])
        assert int(first["CHECK"]) == hand and current.is_finite()
        base = max(inherited, D(first["best"]))
        if base > cutoff:
            assert not on
            yield dict(sample, baseline=base, outcome="already_pruned", cpu=0, wall=0)
            continue
        assert base >= current
        pool = args.data / (tag + "." + fix.replace(":", "-") + ".pool")
        snapshot = fields(block.split("SNAPSHOT ")[1].splitlines()[0])
        k = validate(pool, snapshot, first)
        # The cutoff is nonintegral. Any completion costing strictly more
        # than floor(cutoff) is prunable. Use this check's own multiplier.
        target = math.floor(cutoff) + 1
        budget = math.floor(cutoff - current) + 1
        cmd = [
            args.slack,
            pool,
            str(m),
            k,
            str(budget),
            ROOT / "qaplib" / (name + ".dat"),
            fixes,
            str(target),
            "1",
            "1",
            "--within",
        ]
        result, spent, wall = timed(cmd, args.seconds)
        after = base
        if result is None:
            outcome = "timeout"
        else:
            assert int(result["cap"]) == budget
            after = max(base, min(current + budget, D(result["lower"])))
            outcome = "prune" if after > cutoff else "gain" if after > base else "flat"
        if on:
            assert after <= opt
        start = float(first["cpu"])

        def cp(seconds, base=base, checks=checks, start=start):
            return max(
                [base]
                + [D(s["best"]) for s in checks if float(s["cpu"]) - start <= seconds]
            )

        cp_limit = cp(args.seconds)
        cp_used = cp(spent)
        assert float(checks[-1]["cpu"]) - start >= args.seconds or cp_limit > cutoff
        assert not on or cp_limit <= opt
        yield dict(
            sample,
            baseline=base,
            current=current,
            cap=budget,
            outcome=outcome,
            cpu=round(spent, 5),
            wall=round(wall, 5),
            after=after,
            gain=after - base,
            cp_used=cp_used - base,
            cp_limit=cp_limit - base,
            cp_prune=int(cp_limit > cutoff),
            gl=result["gl"] if result else "",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("slack", type=Path)
    parser.add_argument("tags", nargs="*")
    parser.add_argument("--data", type=Path, default=HERE / "data")
    parser.add_argument("--seconds", type=float, default=5.0)
    opt = parser.parse_args()
    opt.slack = opt.slack.resolve()
    if not 0 < opt.seconds <= 5:
        parser.error("choose a time cap in (0, 5] seconds")
    cols = "case fix path cutoff baseline current cap outcome cpu wall after gain cp_used cp_limit cp_prune gl"
    writer = csv.DictWriter(sys.stdout, fieldnames=cols.split(), lineterminator="\n")
    writer.writeheader()
    for tag in opt.tags or cases():
        for row in paired(opt, cases()[tag]):
            writer.writerow(
                {
                    k: (
                        v.quantize(D(".0001"), rounding=ROUND_FLOOR)
                        if isinstance(v, D)
                        else v
                    )
                    for k, v in row.items()
                }
            )
            sys.stdout.flush()
