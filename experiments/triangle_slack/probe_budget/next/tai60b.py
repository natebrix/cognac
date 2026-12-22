"""Audit the four tai60b-next archives and replay admission on fixed-policy observations."""
from collections import Counter
import csv
from math import fsum
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "selective"), str(HERE.parents[2] / "sko42_ab")]
from full_solve import ROOT, check, hours, load
from arms_by_depth import factor, read
from tai2m import CAP, RUNS, audit

ARMS = ("base", "adaptive", "compact", "sweeps")


def seconds(rows):
    return fsum(float(r["cpu_s"]) for r in rows)


def visits(rows):
    return sum(int(r["visits"]) for r in rows)


def proofs(trace):
    return {k: r["outcome"] for k, r in trace.items() if r["outcome"] in ("cutoff", "exact")}


def adaptive():
    tree, cpu = load("next-adaptive", True)
    paths, trace = list(tree), {}
    folder = RUNS / "tai60b-next-adaptive"
    with (folder / "live_progress.csv").open() as f:
        for row in csv.DictReader(f):
            number = int(row["node"])
            check(0 < number <= len(paths), row)
            key = paths[number-1], int(row["step"])
            check(key not in trace, key)
            trace[key] = row
    totals = [line.split() for line in (folder / "live.txt").read_text().splitlines()
              if line.startswith("total")]
    attempts, skips = totals
    rows = list(trace.values())
    walked = [r for r in rows if not r["outcome"].startswith("skip_")]
    counts = Counter(r["outcome"] for r in rows)
    check([len(walked), counts["cutoff"], counts["exact"], counts["miss"], visits(rows)]
          == list(map(int, attempts[1:6])), attempts)
    check([counts["skip_" + k] for k in ("cp", "gl", "record")] == list(map(int, skips[1:4])), skips)
    check(abs(seconds(walked) - float(attempts[6])) < .00001
          and abs(seconds(rows) - float(skips[5])) < .00001, skips)
    return tree, cpu, trace, read(str(folder))


def replay(exe, arm, trace, observed):
    data = "".join("{node} {cutoff} {best} {gl}\n".format(**r) for r in trace.values())
    actions = subprocess.check_output([exe], text=True, input=data).splitlines()
    check(len(actions) == len(trace), arm)
    skipped = []
    for (key, r), action in zip(trace.items(), actions):
        if action != "walk":
            skipped.append(r)
            check(r["outcome"] == "miss", key)
        if observed is None:
            continue
        actual = observed[key]
        expected = r["outcome"] if action == "walk" else "skip_" + action
        check(actual["outcome"] == expected, key)
        if arm == "compact":  # Same entry cutoffs as adaptive, even on the incumbent path.
            fields = ["depth", "cutoff", "frozen", "best"]
            if action != "cp":
                fields.append("gl")
            if action == "walk":
                fields += ["gl_loss", "ready", "visits", "leaves"]
            else:
                check(actual["visits"] == actual["leaves"] == "0", key)
            check(all(actual[f] == r[f] for f in fields), key)
    print(f"{arm:8} {dict(sorted(Counter(actions).items()))}  all {len(proofs(trace))} hits retained"
          f"  skipped {len(skipped)}  gross CPU s {seconds(skipped):.3f}")


def compare_lines(a, b):
    common = a.keys() & b.keys()
    for label, tree in (("base", a), ("sweeps", b)):
        only = tree.keys() - common
        print(f"{label:8} common {len(common)} paths {hours(tree, common):.4f} h"
              f"  unique {len(only)} paths {hours(tree, only):.4f} h")
    parents = {p for p in common if a[p][7] == b[p][7] == "B"}
    changed = {p for p in parents if a[p][9] != b[p][9]}
    print(f"Branched in both {len(parents)}  changed lines {len(changed)}")
    for p in sorted(changed, key=lambda p: (len(p), p)):
        check(all(p[:i] not in changed for i in range(len(p))), "overlapping subtrees")
        print(f"  depth {len(p)}  {','.join(p)}")
        for label, tree in (("base", a), ("sweeps", b)):
            sub = [q for q in tree if q[:len(p)] == p]
            r = tree[p]
            print(f"    {label:8} CP {r[5]}  cutoff {r[6]}  {r[9]}  {r[10]} children"
                  f"  inclusive subtree {len(sub)} nodes {hours(tree, sub):.5f} h")


def main():
    trees, cpu, traces, hosts = {}, {}, {}, {}
    for arm in ARMS:
        if arm == "adaptive":
            tree, total, trace, host = adaptive()
        else:
            tree, total, batches, host = audit("next-" + arm, CAP)
            trace = {(p, s): r for p, batch in batches.items() for s, r in batch.items()}
        trees[arm], cpu[arm], traces[arm], hosts[arm] = tree, total, trace, host
        speed = factor(host, hosts["base"])
        print(f"  CPU change {total/cpu['base']-1:+.2%}  DNN factor {speed:.5f}"
              f"  adjusted change {total/speed/cpu['base']-1:+.2%}  branched {sum(r[7]=='B' for r in tree.values())}")
        print(f"  checks {len(trace)}  visits {visits(trace.values())}  CPU s {seconds(trace.values()):.3f}"
              f"  outcomes {dict(sorted(Counter(r['outcome'] for r in trace.values()).items()))}")
        step = [r for (_, s), r in trace.items() if s == 250]
        print(f"  step 250 checks {len(step)}  hits {sum(s==250 for _,s in proofs(trace))}  CPU s {seconds(step):.3f}")

    a, d, c, b = (trees[k] for k in ARMS)
    x, y, z, w = (traces[k] for k in ARMS)
    check(a.keys() == d.keys() == c.keys() and x.keys() == y.keys() == z.keys(), "paths or checks")
    check(proofs(x) == proofs(y) == proofs(z), "different proof locations")
    for p in a:
        check(d[p][:-1] == c[p][:-1] and a[p][7:11] == c[p][7:11], p)
    matched = [k for k in x if x[k]["cutoff"] == z[k]["cutoff"]]
    for k in matched:
        check(all(x[k][f] == z[k][f] for f in x[k] if f not in ("node", "cpu_s")), k)
    print(f"Compact vs base  identical checks at matching cutoff {len(matched)}"
          f"  changed visits {sum(x[k]['visits'] != z[k]['visits'] for k in x)}"
          f"  delta {visits(z.values())-visits(x.values())}")
    print(f"Adaptive vs base  live CPU h {(seconds(y.values())-seconds(x.values()))/3600:+.4f}"
          f"  depth 5 node CPU s {hosts['base'][0][5]:.2f} -> {hosts['adaptive'][0][5]:.2f}")
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "policy"
        subprocess.run(["c++", "-std=c++17", "-I", ROOT / "latest", HERE / "policy.cpp", "-o", exe], check=True)
        for arm in ("base", "compact", "sweeps"):
            replay(exe, arm, traces[arm], None if arm == "sweeps" else y)
    base_step = dict(proofs(x).keys())
    sweep_step = dict(proofs(w).keys())
    common = a.keys() & b.keys()
    both = common & base_step.keys() & sweep_step.keys()
    print(f"Sweeps vs base  shared paths with two hits {len(both)}"
          f"  earlier {sum(sweep_step[p] < base_step[p] for p in both)}"
          f"  later {sum(sweep_step[p] > base_step[p] for p in both)}"
          f"  gained {len((common & sweep_step.keys()) - both)}"
          f"  lost {len((common & base_step.keys()) - both)}")
    extra = proofs(w).keys() - x.keys()
    print(f"Sweeps hits at new path/step {len(extra)}  on new paths {sum(p not in a for p, _ in extra)}")
    compare_lines(a, b)


if __name__ == "__main__":
    main()
