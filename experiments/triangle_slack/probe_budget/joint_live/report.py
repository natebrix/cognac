"""Check archived visit counts and compare walker CPU at 1M and filtered 2M."""
import argparse
import csv
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def admitted():
    high = {}
    with (HERE / "gaps.csv").open() as f:
        rows = list(csv.DictReader(f))
    for row in sorted(rows, key=lambda r: int(r["step"])):
        case = row["case"]
        target, best, gl = map(float, (row["cutoff"], row["best"], row["gl"]))
        if (target - best) / target > .00125:
            continue
        if gl > high.get(case, float("-inf")):
            high[case] = gl
            if (target - gl) / target <= .001:
                yield case, int(row["step"])


def extend(results, eligible, args):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(next(iter(results.values())).keys())
    for case, step in sorted(eligible):
        misses = [str(k) for k in range(3) if results[k, (case, step)]["excluded"] == "0"]
        if misses:
            snap = (args.tai if "/" in case else args.grid) / case / f"{step}.bin"
            out = subprocess.check_output([args.program, snap, "2000000", *misses], text=True)
            for row in csv.reader(out.splitlines()):
                writer.writerow([case, step, *row])
            sys.stdout.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode")
    extra = sub.add_parser("extend", help="replay all admitted misses at 2M")
    extra.add_argument("program", type=Path)
    extra.add_argument("tai", type=Path)
    extra.add_argument("grid", type=Path)
    args = p.parse_args()
    with (HERE.parent / "order/samples.csv").open() as f:
        controls = {(r["case"], int(r["step"])): r for r in csv.DictReader(f)}
    with (HERE / "walks.csv").open() as f:
        rows = list(csv.DictReader(f))
    results = {}
    for r in rows:
        key = r["case"], int(r["step"])
        k = int(r["kernel"])
        assert int(r["limit"]) == 1000000
        assert 0 < int(r["visits"]) <= 1000000 and float(r["cpu_s"]) > 0
        assert r["excluded"] in ("0", "1")
        assert r["excluded"] == "1" or int(r["visits"]) == 1000000
        if k == 0:
            control = controls[key]
            assert control["visits"] == r["visits"] and control["leaves"] == r["leaves"]
            assert (control["status"] == "excluded") == (r["excluded"] == "1")
        results[k, key] = r
    assert len(rows) == len(results) == 3 * len(controls) == 90
    eligible = set(admitted())
    assert len(eligible) == 19 and eligible <= controls.keys()
    if args.mode == "extend":
        return extend(results, eligible, args)
    gated = {(k, key): results[k, key] for k in range(3) for key in eligible}
    missing = {q for q, row in gated.items() if row["excluded"] == "0"}
    with (HERE / "extended.csv").open() as f:
        for row in csv.DictReader(f):
            q = int(row["kernel"]), (row["case"], int(row["step"]))
            missing.remove(q)
            assert int(row["limit"]) == 2000000 and float(row["cpu_s"]) > 0
            assert 1000000 < int(row["visits"]) <= 2000000
            assert row["excluded"] == "1" or int(row["visits"]) == 2000000
            gated[q] = row
    assert not missing
    print("sample          method     proofs/tests      hit_s    miss_s   total_s  first proof steps")
    for group in ("tai60b", "sko49t", "all", "stop at proof", "tai60b 2M", "sko49t 2M", "filtered 2M"):
        filtered = group.endswith("2M")
        stop = filtered or group == "stop at proof"
        for k, method in enumerate(("direct", "both", "joint")):
            hits = {}
            times = [[], []]
            for key in sorted(controls):
                case, step = key
                if group[:6] in ("tai60b", "sko49t") and ("/" in case) != group.startswith("tai60b"):
                    continue
                if stop and case in hits:
                    continue
                if filtered and key not in eligible:
                    continue
                row = (gated if filtered else results)[k, key]
                hit = int(row["excluded"])
                times[hit].append(float(row["cpu_s"]))
                if hit:
                    hits.setdefault(case, step)
            miss, hit = map(sum, times)
            detail = " ".join(f"{c}@{s}" for c, s in hits.items()) if stop else ""
            print(f"{group:15} {method:8} {len(times[1]):6}/{sum(map(len, times)):<4}"
                  f" {hit:10.2f} {miss:9.2f} {miss + hit:9.2f}  {detail}".rstrip())


if __name__ == "__main__":
    main()
