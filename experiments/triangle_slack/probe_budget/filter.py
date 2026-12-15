"""Fixed-trajectory triage of 2M live checks. No solver policy changes."""
import csv
from itertools import groupby
from math import fsum, isfinite
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE.parents[2] / "infra/phase1/runs"


def audit(label, path, expected):
    with (path / "live_progress.csv").open() as f:
        rows = list(csv.DictReader(f))
    seen = set()
    for node, group in groupby(rows, key=lambda r: int(r["node"])):
        assert node not in seen
        seen.add(node)
        high = -float("inf")
        steps = list(group)
        admissible_high = -float("inf")
        for r in steps:
            assert int(r["ready"]) == 1
            target, best, gl, frozen = map(float, (r["cutoff"], r["best"], r["gl"], r["frozen"]))
            assert target > 0 and all(map(isfinite, (best, gl, frozen)))
            r["running"] = (target - best) / target
            r["fresh"] = (target - gl) / target
            r["entry"] = (target - frozen) / target
            r["new"] = gl > high
            # At a skipped start there is no fresh GL to compare next time.
            r["hold_walk"] = False
            if r["running"] <= .00125:
                r["hold_walk"] = r["fresh"] > .001 or gl <= admissible_high
                admissible_high = max(admissible_high, gl)
            r["hit"] = r["outcome"] in ("cutoff", "exact")
            r["visits"] = int(r["visits"])
            r["hours"] = float(r["cpu_s"]) / 3600
            assert (r["hit"] and r is steps[-1]) or (not r["hit"] and r["visits"] == 2000000)
            high = max(high, gl)
    hits = [r for r in rows if r["hit"]]
    assert (len(rows), len(seen), len(hits)) == expected
    print(f"{label}  {len(rows)} checks  {len(seen)} nodes  {len(hits)} hits")
    print("Measured probe CPU h includes setup. Removing a hit censors the rest of that path.")
    print("step   hits   hits over 200k  max CP gap %   max GL gap %   no new high hits/total")
    def step_number(r):
        return int(r["step"])

    for step, group in groupby(sorted(rows, key=step_number), key=step_number):
        g = list(group)
        ok = [r for r in g if r["hit"]]
        weak = [r for r in g if not r["new"]]
        gaps = [f"{max(r[key] for r in ok)*100:.5f}" if ok else "-" for key in ("running", "fresh")]
        print(f"{step:4} {len(ok):6} {sum(r['visits']>200000 for r in ok):15}"
              f" {gaps[0]:>13} {gaps[1]:>14} {sum(r['hit'] for r in weak):14}/{len(weak)}")

    def report(name, drop):
        skipped = [r for r in rows if drop(r)]
        lost = [r for r in skipped if r["hit"]]
        miss = fsum(r["hours"] for r in skipped if not r["hit"])
        print(f"{name:27} {len(skipped):7} {len(lost):7} "
              f"{sum(r['outcome']=='exact' for r in lost):10} {miss:10.4f}")
    print("skip if                      checks    hits      exact    miss h")
    report("frozen gap > 0.1%", lambda r: r["entry"] > .001)
    for threshold in (.0005, .00075, .001, .00125, .0015, .002):
        report(f"CP gap > {threshold:.3%}", lambda r: r["running"] > threshold)
    report("GL gap > 0.1%", lambda r: r["fresh"] > .001)
    report("no fresh GL high", lambda r: not r["new"])
    # CP best is available before starting. GL is known only after recertification.
    report("additional after CP 0.125%", lambda r: r["hold_walk"])
    report("all misses", lambda r: not r["hit"])


if __name__ == "__main__":
    audit("tai60b", RUNS / "tai60b-probe2m", (1258, 357, 135))
    print()
    audit("sko42 (original trace)", HERE / "coverage/observed", (5409, 2858, 844))
