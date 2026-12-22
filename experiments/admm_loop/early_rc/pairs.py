"""Paired CP solves on the five pilot states and four additional sibling groups."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent / "adaptive")]
from capture import selected
import run as adaptive

# group, child, CP cap, which arm runs first (0 = exit alone)
PILOT = [("t60m23", "39:1", 1000, 1), ("t60m25", "30:16", 400, 0),
         ("t60m25", "30:7", 120, 1), ("t50m23", "13:18", 120, 0),
         ("t50m26", "21:20", 120, 1)]


def capture(out):
    subprocess.run(["make", "-C", "latest", "-f", "makefile", "-f", "../experiments/admm_loop/early_rc/targets.mk",
                    f"OUT={out}", out / "probe", out / "save"], check=True)
    subprocess.run([sys.executable, "-I", HERE / "capture.py", "--save", out / "save", "--out", out / "new"],
                   check=True)
    with (adaptive.HERE / "cases.csv").open() as f:
        cases = list(csv.DictReader(f))
    for name in adaptive.SNAPSHOTS:
        group = [c for c in cases if c["name"] == name]
        path = adaptive.parent(group[0])
        (out / f"{name}.fixes").write_text(path)
        children = ",".join(c["child"] for c in group)
        with (out / f"{name}.log").open("x") as log:
            subprocess.run([out / "save", group[0]["instance"], path, children, out / name],
                           stdout=log, check=True)


def cases(prior, new):
    for name, child, cap, order in PILOT:
        yield prior, name, child, cap, order, 100000
    for name, child, _, order in PILOT[:2]:
        yield prior, name, child, 70, 1-order, 1  # force both checks to miss
    for name, parent, children in selected():
        if (new / f"{name}.fixes").read_text() != parent:
            raise ValueError(f"Wrong parent for {name}")
        order = 0
        for child in sorted(children):
            if not (new / f"{name}.{child}.bin").exists():
                lines = (new / f"{name}.log").read_text().splitlines()
                if not any(s.startswith(f"child {child} ") and s.endswith(" fathomed") for s in lines):
                    raise ValueError(f"Missing snapshot for {name} {child}")
                adaptive.check_solution("tai60b", f"{parent},{child}", None)
                print(f"{name} {child} closed before CP", flush=True)
                continue
            yield new, name, child, 1000, order, 100000
            order = 1-order


def replay(out, folder, name, child, cap, order, budget, collect):
    instance = "tai50b" if name.startswith("t50") else "tai60b"
    if name == "a33":
        path = adaptive.CAPTURED[name] + "," + child
        snap = folder
    else:
        path = (folder / f"{name}.fixes").read_text() + "," + child
        snap = folder / f"{name}.{child}.bin"
    log = out / (f"{name}.{child}" + (".limit" if budget == 1 else "") + ".out")
    if not collect:
        with log.open("x") as f:
            subprocess.run([out / "probe", instance, path, snap, str(cap), str(budget), str(order)],
                           stdout=f, check=True)
    sln = (ROOT / "QAPSOLN" / (instance+".sln")).read_text().split()
    perm = [int(x)-1 for x in sln[2:]]
    fixed = [tuple(map(int, x.split(":"))) for x in path.split(",")]
    control = all(perm[i] == j for i, j in fixed)
    rows = [line.split() for line in log.read_text().splitlines() if line.startswith(("arm ", "probe "))]
    arms, checks = {}, {}
    for kind, *fields in rows:
        row = dict(item.split("=", 1) for item in fields)
        if kind == "arm":
            arms[int(row["id"])] = row
        else:
            checks[int(row["it"])] = row
    a, b = arms[0], arms[1]
    hit = int(b["hit"])
    if list(arms) != [order, 1-order] or a["first"] != b["first"] or int(a["it"]) > cap:
        raise ValueError(f"Invalid pairing in {log}")
    if control and (hit or max(float(r["post"]) for r in arms.values()) > float(sln[1])):
        raise ValueError(f"Excluded published optimum in {log}")
    if budget == 1 and (hit or list(checks) != [10, 50]):
        raise ValueError(f"Expected two misses in {log}")
    if hit and (checks[hit]["proved"] != "1" or b["post"] != str(int(sln[1])+1)):
        raise ValueError(f"Bad proof in {log}")
    result = dict(case=name, child=child, control=int(control), cap=cap, budget=budget, order=order,
                  frozen=a["first"], hit=hit)
    for it in (10, 50):
        for key in ("best", "gl", "visits", "cpu"):
            result[f"{key}{it}"] = checks.get(it, {}).get(key, "")
    for arm, row in zip(("base", "early"), (a, b)):
        for key in ("it", "cp", "cpu", "post", "exit_visits", "exit_cpu"):
            result[f"{arm}_{key}"] = row[key]
    result["sha256"] = hashlib.sha256(snap.read_bytes()).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new folder for binaries, snapshots, logs and results.csv")
    parser.add_argument("--collect", action="store_true", help="only summarize existing successful runs")
    parser.add_argument("--prior", type=Path, help="existing pilot inputs for --collect")
    parser.add_argument("--new", type=Path, help="existing additional inputs for --collect")
    parser.add_argument("--a33", type=Path, help="include a 57-free stress test on adaptive/capture.py's A33 snapshot")
    args = parser.parse_args()
    out = args.out.resolve()
    a33 = args.a33.resolve() if args.a33 else None
    prior, new = (args.prior or out).resolve(), (args.new or out / "new").resolve()
    os.chdir(ROOT)
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    if not args.collect:
        if args.prior or args.new:
            parser.error("Use --collect with existing inputs")
        out.mkdir(parents=True)
        capture(out)
    results = []
    for case in cases(prior, new):
        row = replay(out, *case, args.collect)
        results.append(row)
        print(row["case"], row["child"], row["budget"], "hit", row["hit"], flush=True)
    if a33:
        results.append(replay(out, a33, "a33", "1:33", 60, 1, 100000, args.collect))
    with (out / "results.csv").open("w") as f:
        writer = csv.DictWriter(f, results[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
