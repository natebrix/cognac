"""Matched comparisons of parent target schedules on archived Taillard residuals."""
import argparse
import csv
import math
from pathlib import Path
import statistics
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "warm"))
from collect import ROOT, cases
from residual import prepare


def rescore(task, child, p):
    n, *data = map(int, (ROOT / "qaplib" / (task["instance"] + ".dat")).read_text().split())
    fixed = [tuple(map(int, t.split(":"))) for t in (task["parent"] + "," + child).split(",")]
    rows, cols = (sorted(set(range(n))-set(side)) for side in zip(*fixed))
    assert sorted(p) == list(range(len(rows)))
    assert len(rows) == len(cols) == n-len(fixed)
    assignments = fixed + [(i, cols[j]) for i, j in zip(rows, p)]
    assert all(sorted(side) == list(range(n)) for side in zip(*assignments))
    return sum(data[i*n+j] * data[n*n+x*n+y] for i, x in assignments for j, y in assignments)


def execute(args, task, child, data):
    tag = task["tag"]
    path = data / (tag + "." + child.replace(":", "-") + ".pool")
    cache = Path(str(path) + ".rc.gz")
    raw = Path(str(path) + ".residual")
    dense = not args.cached and raw.exists()
    if not cache.exists() and not dense:
        return
    buf, poly, m, goal, base, opt, _, cutoff = prepare(
        data, tag, child, False, cache.exists(), task)
    assert goal == math.floor(cutoff)+1
    head, flow, dist, payload = buf.split(b"\n", 3)
    body, shift, linear, _ = payload.rsplit(b"\n", 3)
    size, offset, target, cuts = map(int, head.split())
    assert (size, target, cuts) == (m, goal, 0)
    params = f"{m} {offset} {goal} {base} {poly} {args.cap} {args.repeat}".encode()
    buf = b"\n".join([params, flow, dist, shift, linear, b"" if dense else body])
    cmd = [args.binary] + ([raw] if dense else [])
    lines = subprocess.check_output(cmd, input=buf).decode().splitlines()
    results, seconds = {}, {}
    assert len(lines) == 4 * args.repeat
    for line in lines:
        policy, rep, value, visits, leaves, setup, elapsed, *perm = line.split()
        value, visits, leaves = float(value), int(visits), int(leaves)
        assert base <= value <= goal and 0 < visits <= args.cap
        if perm:
            assert value == rescore(task, child, list(map(int, perm))) < goal
        outcome = "exact" if perm else "exclude" if value == goal else "limited"
        if opt is not None:
            assert value <= opt and (outcome == "limited" or (perm and value == opt))
        rec = dict(case=tag, fix=child, free=m, cap=args.cap, mode=policy, path="on" if opt else "off",
                   outcome=outcome, base=round(base, 4), goal=goal, bound=round(value, 4),
                   gain=round(value-base, 4), visits=visits, leaves=leaves)
        assert results.setdefault(policy, rec) == rec
        seconds.setdefault(policy, []).append(float(elapsed))
    for policy, record in results.items():
        elapsed = statistics.median(seconds[policy])
        yield dict(record, setup_s=f"{float(setup):.6f}" if dense else "", search_s=f"{elapsed:.6f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--warm", type=Path, default=HERE.parent / "warm/data")
    parser.add_argument("--heldout", type=Path, default=HERE.parent / "heldout/data")
    parser.add_argument("--cap", type=int, default=5000000)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--cached", action="store_true", help="use only compact archives")
    parser.add_argument("--tags", nargs="+")
    parser.add_argument("--check", action="store_true",
                        help="compare each replay with schedules.csv, ignoring CPU times")
    args = parser.parse_args()
    if not __debug__ or not 0 < args.cap <= 100000000 or not args.repeat > 0:
        parser.error("use assertions and valid budgets")

    def key(r):
        return (r["case"], r["fix"], str(r["cap"]), r["mode"])

    if args.check:
        with (HERE / "schedules.csv").open() as f:
            ref = {key(r): r for r in csv.DictReader(f)}
    seen = set()
    writer = None
    for cohort in ("warm", "heldout"):
        for tag, task in cases(HERE.parent / cohort / "cases.csv").items():
            if args.tags and tag not in args.tags:
                continue
            for child in task["children"].split(","):
                for row in execute(args, task, child, getattr(args, cohort)):
                    if writer is None:
                        writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                        writer.writeheader()
                    if args.check:
                        for field in row:
                            if not field.endswith("_s") and ref[key(row)][field] != str(row[field]):
                                raise ValueError(f"Unexpected {field} for {key(row)}")
                        seen.add(key(row))
                    writer.writerow(row)
                    sys.stdout.flush()
    if writer is None:
        parser.error("no matching inputs")
    if args.check:
        expected = {k for k in ref if k[2] == str(args.cap)
                    and (not args.tags or k[0] in args.tags)}
        if args.cached:
            expected = {k for k in expected if k[0].startswith("t") or k[0] == "h60m40"}
        assert seen == expected, f"Unexpected coverage, check input directories {seen ^ expected}"


if __name__ == "__main__":
    main()
