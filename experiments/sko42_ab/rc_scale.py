"""Recheck the sko42 precision trial and compare children of matched branching nodes."""
from collections import Counter, defaultdict
import gzip
from itertools import combinations
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
import arms_by_depth as depth
from coord.common import objective, read_instance

NAMES = ("base", "fixed", "auto")
RUNS = ROOT / "infra/phase1/runs"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(name):
    folder = RUNS / ("sko42-rc-scale-" + name)
    status = json.loads((folder / "status.json").read_text())
    winner = json.loads((folder / "incumbent.json").read_text())
    perm = winner["perm"]
    problem = read_instance(ROOT / "qaplib/sko42t.dat")
    report = (folder / "results.txt").read_text()
    check(status["status"] == "finished" and sorted(perm) == list(range(problem[0])) and
          status["incumbent"] == winner["obj"] == objective(problem, perm) == 15812 and
          "PASS: the optimum" in (folder / "compare.txt").read_text(), f"Bad solve {name}")
    cpu = float(report.split("Total Time:")[1].split()[0])
    wall = float(report.split(", wall ")[1].split()[0])
    phases = [float(report.split(label)[1].splitlines()[0].split()[-2])
              for label in ("DNN bound:", "cut phase:", "strong branch:")]
    check(abs(cpu - status["cpu_s"]) < .001, "CPU mismatch")
    rows, kids = {}, defaultdict(set)
    with gzip.open(folder / "nodes.txt.gz", "rt") as stream:
        for t in map(str.split, stream):
            if not t or t[0] != "node":
                continue
            key = t[2] if t[2] != "-" else ""
            check(key not in rows and int(t[1]) == (1 + key.count(",") if key else 0),
                  f"Invalid history {key}")
            rows[key] = t
            if key:
                kids[key.rpartition(",")[0]].add(key)
    counts = Counter(t[7] for t in rows.values())
    check(len(rows) - counts["P"] == status["nodes"], "Node mismatch")
    check(kids.keys() <= rows.keys(), "Missing parent")
    for k, t in rows.items():
        if t[7] == "B":
            # A branch with zero survivors still belongs in the comparison.
            check(len(kids[k]) == int(t[10]), "Child count mismatch")
        else:
            check(k not in kids, "Children of a closed node")
    return rows, kids, cpu, wall, phases, depth.read(folder)


def hours(rows, keys):
    return sum(float(rows[k][11]) for k in keys) / 3600


def compare(left, right, trees):
    a, ka = trees[left][:2]
    b, kb = trees[right][:2]
    common = a.keys() & b.keys()
    parents = {k for k in ka.keys() & kb.keys() if a[k][6] == b[k][6] and a[k][9] == b[k][9]}
    gone = {k for p in parents for k in ka[p] - kb[p]}
    added = {k for p in parents for k in kb[p] - ka[p]}
    diff = [k for k in common if a[k][9] != b[k][9]]
    print(f"\n{left} -> {right}, {len(parents)} matched branching parents")
    print(f"  {len(diff)} different branch decisions/lines on common histories, "
          f"{sum(a[k][6] == b[k][6] for k in diff)} with the same cutoff")
    for label, rows, keys in (("absent", a, gone), ("added", b, added)):
        counts = Counter(rows[k][7] for k in keys)
        print(f"  {label} " + " ".join(f"{tag}={counts[tag]}" for tag in "DCBEP") +
              f", direct node CPU {hours(rows, keys):.4f} h")
    same = [k for k in common if 3 <= int(a[k][1]) <= 6 and a[k][7] == "D"
            and a[k][3:8] == b[k][3:8]]
    print(f"  {len(same)} matched D leaves at d3-6, CPU ratio {hours(b, same)/hours(a, same):.5f}")
    if (left, right) != ("base", "auto"):
        return

    for k in sorted(gone):
        if a[k][7] == "B":
            p = k.rpartition(",")[0]
            print(f"  Missing branch {k}, parent {a[p][9]}, children in base/fixed/auto",
                  *(trees[name][0][p][10] for name in NAMES))
            for name in NAMES:
                rows = trees[name][0]
                subtree = [q for q in rows if q == k or q.startswith(k + ",")]
                print(f"  {name} subtree {len(subtree)} records, {hours(rows, subtree)*3600:.2f} s")

    # A trial cutoff would have to use the auto parent's own CP value.
    gap = {k: float(b[k][6]) - float(b[k][5]) for k in parents if b[k][5] != "-"}
    missing = {k for k in gone if a[k][7] != "P" and k.rpartition(",")[0] in gap}
    print("  CP shortfall in auto, cumulative. CPU is the baseline cost of absent direct children.")
    print("  max gap    parents    absent processed     CPU h   share")
    for limit in (10, 20, 30, 40, 50, 60, float("inf")):
        selected = {k for k in gap if gap[k] <= limit}
        lost = {k for k in missing if k.rpartition(",")[0] in selected}
        cost = hours(a, lost)
        print(f"  {limit:7g} {len(selected):10} {len(lost):19} {cost:9.4f} {cost/hours(a, missing):7.2%}")
    far = {k for k in gap if gap[k] > 40}
    lost = {k for k in missing if k.rpartition(",")[0] in far}
    check(all(a[k][7] == "D" for k in lost), "Expected only first-solve closures beyond 40")
    seconds = hours(a, lost)*3600
    print(f"  Above 40, {len(far)} parents, {len(lost)} D leaves, {seconds:.2f} s "
          f"or {seconds/len(far):.3f} s per parent")


def main():
    trees = {name: load(name) for name in NAMES}
    print("All incumbent permutations score 15,812. Processed nodes exclude P.")
    print("arm     CPU h   wall h  nodes     B     DNN h    cut h     SB h    other h   factor   norm h")
    for name, (rows, kids, cpu, wall, phases, data) in trees.items():
        factor = depth.factor(data, trees["base"][-1])
        work = sum(t[7] != "P" for t in rows.values())
        rest = cpu - sum(phases)
        print(f"{name:5} {cpu/3600:7.2f} {wall/3600:8.3f} {work:6} {len(kids):5} " +
              " ".join(f"{s/3600:8.2f}" for s in phases) +
              f" {rest/3600:10.2f} {factor:8.5f} {cpu/3600/factor:8.2f}")
    for left, right in combinations(NAMES, 2):
        compare(left, right, trees)


if __name__ == "__main__":
    main()
