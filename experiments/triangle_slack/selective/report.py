"""Collate verified warm subtree trials or summarize the checked-in measurements."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path
from statistics import median
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare import ARMS, HERE, OPT

COUNTERS = ("nodes", "retries", "exclusions", "solved")


def collect(paths, archive):
    destination = csv.writer(sys.stdout, lineterminator="\n")
    seen = defaultdict(int)
    header = None
    for path in paths:
        files = sorted(path.glob("*/*/result.csv"))
        if not files:
            raise ValueError(f"No results in {path}")
        for file in files:
            with file.open() as f:
                table = csv.DictReader(f)
                r, = table
            if not header:
                header = table.fieldnames
                destination.writerow(["rep"]+header)
            if (header != table.fieldnames or file.parent.name != r["arm"] or
                    file.parent.parent.name != r["case"]):
                raise ValueError(file)
            key = (r["profile"], r["case"], r["arm"])
            seen[key] += 1
            destination.writerow([seen[key], *r.values()])
            if archive:
                stem = "/".join([*key, str(seen[key])])
                for name in ("result.csv","run.par","rc","nodes","dnn"):
                    src = file.parent/name
                    if src.exists():
                        archive.write(src, f"{stem}/{name}")


def summary(data):
    groups = defaultdict(dict)
    fingerprints = {}
    for r in data:
        key = (r["profile"], r["case"], int(r["rep"]))
        sig = (r["state_sha256"], r["warm_sha256"], r["reference"])
        if fingerprints.setdefault(r["case"], sig) != sig:
            raise ValueError("Unmatched checkpoints")
        arm = r["arm"]
        if arm in groups[key] or (arm in ("split","base") and int(r["retries"])):
            raise ValueError(r)
        if (int(r["found"]) and int(r["obj"]) != OPT) or (int(r["reference"]) and
                not int(r["frontier"]) and not int(r["found"])):
            raise ValueError("Unexpected objective")
        groups[key][arm] = r
    completed = defaultdict(lambda: defaultdict(list))
    for (profile, case, rep), group in sorted(groups.items()):
        if set(group) != set(ARMS):
            raise ValueError("Incomplete arm set")
        if any(int(r["frontier"]) for r in group.values()):
            print(profile, case, rep, "excluded from totals due to nonempty frontier")
            continue
        if len({(r["found"],r["obj"]) for r in group.values()}) != 1:
            raise ValueError("Inconsistent solution")
        for arm, r in group.items():
            completed[profile, case][arm].append(r)
    print("CPU seconds per complete subtree, median across repetitions")
    print("profile case            reps    base    retry    split     both     nodes by arm")
    for (profile, case), group in completed.items():
        cpu, nodes = [], []
        for arm in ARMS:
            samples = group[arm]
            if len({tuple(r[k] for k in COUNTERS) for r in samples}) != 1:
                raise ValueError(f"Counts changed on {case} {arm}")
            cpu.append(median(float(r["cpu"]) for r in samples))
            nodes.append(samples[0]["nodes"])
        print(f"{profile:7} {case:16} {len(group['base']):3}", *(f"{t:8.2f}" for t in cpu),
              "   " + "/".join(nodes))
    print("\nSum of per-case medians by profile. Count each distinct subtree once per profile.")
    print("profile policy   cases   CPU s  nodes  retries  excluded  solved")
    for profile in sorted({p for p,c in completed}):
        for arm in ARMS:
            groups = [g[arm] for (p, _), g in completed.items() if p == profile]
            cpu = sum(median(float(row["cpu"]) for row in g) for g in groups)
            counts = [sum(int(g[0][k]) for g in groups) for k in COUNTERS]
            print(f"{profile:7} {arm:7} {len(groups):6} {cpu:7.2f}", *(f"{v:7}" for v in counts))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--collect", nargs="+", type=Path)
    ap.add_argument("--data", type=Path, default=HERE/"solves.csv")
    ap.add_argument("--archive", type=Path, help="also collect original trace files in a new zip")
    args = ap.parse_args()
    if args.collect:
        if args.archive:
            with zipfile.ZipFile(args.archive, "x", compression=zipfile.ZIP_DEFLATED) as z:
                collect(args.collect, z)
        else:
            collect(args.collect, None)
    else:
        with args.data.open() as f:
            summary(csv.DictReader(f))
