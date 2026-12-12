"""Compare CP filters on identical Taillard child states, with exit RC screening."""
import argparse
import csv
import gzip
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REVISION = "bb7a5592"  # keep the solver fixed as production gains new options
ARCHIVES = {"tai50b": "tai50b-261211-cp", "tai60b": "tai60b-261205"}
SNAPSHOTS = ["t60m23", "t60m25", "t50m23", "t50m26"]
CAPTURED = {"a33": "44:58,43:45", "b33": "44:45,43:58", "b39": "44:45,43:58"}
FIELDS = ("case child limit m policy switch first cutoff it status cp seconds active post "
          "rc_limit visits rc_seconds line left mask it05 cpu05 it10 cpu10").split()
TRACE = "case child limit policy iteration degree cp_best proxy cpu_s".split()
TARGETS = """
save: $(OBJS) $(DNN_CORE) save.o
	$(CPP) $(CFLAGS) $^ -o $@ $(LDLIBS) $(DNN_LAPACK)
study.o: study.C
	$(CPP) $(CFLAGS) $(DNN_LAPACK_DEFS) $(INCLUDES) -c study.C
replay: $(OBJS) $(filter-out dnn.o,$(DNN_CORE)) study.o replay.o
	$(CPP) $(CFLAGS) $^ -o $@ $(LDLIBS) $(DNN_LAPACK)
"""


def build(work, revision):
    latest = work / "latest"
    src = subprocess.check_output(["git", "archive", revision, "latest"])
    subprocess.run(["tar", "-xf", "-"], cwd=work, input=src, check=True)
    for name in ("nodes.h", "study.h", "save.C", "replay.C"):
        shutil.copyfile(HERE / name, latest / name)
    # The snapshot generator links the unmodified solver. Only the CP replay
    # links study.o in place of dnn.o.
    shutil.copyfile(latest / "dnn.C", latest / "study.C")
    patch = (HERE / "study.patch").read_bytes().replace(b"latest/dnn.C", b"latest/study.C")
    subprocess.run(["git", "apply", "--no-index", "--ignore-space-change"], input=patch, cwd=work, check=True)
    with (latest / "makefile").open("a") as f:
        f.write(TARGETS)
    subprocess.run(["make", "-s", "-j3", "save", "replay", "PYTHON=" + sys.executable],
                   cwd=latest, check=True)
    return latest


def parent(case):
    if case["name"] in CAPTURED:
        return CAPTURED[case["name"]]
    problem = case["instance"]
    depth = int(problem[3:5]) - int(case["m"])
    path = ROOT / "infra/phase1/runs" / ARCHIVES[problem] / "nodes.txt.gz"
    with gzip.open(path, "rt") as f:
        matches = [x[2].rsplit(",", 1)[0] for x in map(str.split, f)
                   if x and x[0] == "node" and int(x[1]) == depth and x[7] == "C"
                   and x[2].endswith("," + case["anchor"])]
    if len(matches) != 1:
        sys.exit(f"Expected one archived anchor for {case['name']}")
    return matches[0]


def read_result(path, case, limit, rc_limit=100000):
    result, points = None, []
    for line in path.read_text().splitlines():
        if line.startswith("point "):
            points.append(line.split()[1:])
        if line.startswith("result "):
            result = dict(item.split("=", 1) for item in line.split()[1:])
    if not result or not points or int(result["m"]) != int(case["m"]):
        sys.exit(f"Incomplete replay in {path}")
    # The third column is the best fully certified CP bound. Column four can
    # be a lazy proxy and never counts as a target hit.
    first, cutoff = float(result["first"]), float(result["cutoff"])
    for fraction, suffix in [(0.05, "05"), (0.10, "10")]:
        target = first + fraction*(cutoff-first)
        hit = next((pt for pt in points if float(pt[2]) >= target), None)
        result["it"+suffix] = hit[0] if hit else ""
        result["cpu"+suffix] = hit[-1] if hit else ""
    return dict(result, case=case["name"], child=case["child"], limit=limit, rc_limit=rc_limit), points


def check_solution(problem, fixes, result):
    # A published solution on this path must survive the cutoff and its
    # particular branch must stay open under the fixed-line screen.
    sln = (ROOT / "QAPSOLN" / (problem + ".sln")).read_text().split()
    perm = [int(x)-1 for x in sln[2:]]
    fixed = dict(tuple(map(int, ij.split(":"))) for ij in fixes.split(","))
    if any(perm[i] != j for i, j in fixed.items()):
        return
    if result is None:
        sys.exit(f"Published solution excluded before CP at {fixes}")
    index = int(result["line"][1:])
    if result["line"][0] == "c":
        free = [i for i in range(len(perm)) if i not in fixed]
        pos = free.index(perm.index(index))
    else:
        free = [j for j in range(len(perm)) if j not in fixed.values()]
        pos = free.index(perm[index])
    if float(result["post"]) > float(sln[1]) or result["mask"][pos:pos+1] != "1":
        sys.exit(f"Published solution excluded in {result}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cases", nargs="+", choices=SNAPSHOTS+list(CAPTURED))
    ap.add_argument("--out", type=Path, required=True, help="new directory for snapshots and logs")
    for name in CAPTURED:
        ap.add_argument("--"+name, type=Path, help=f"{name} input made by capture.py")
    ap.add_argument("--early", action="store_true", help="restart with shorter CP caps of 10 and 50")
    ap.add_argument("--rc-visits", type=int, default=100000, help="parent RC budget per replay")
    ap.add_argument("--arms", nargs="+", choices=["2", "3", "23", "32"])
    args = ap.parse_args()
    if not 0 < args.rc_visits <= 2147483647:
        ap.error("--rc-visits must be a positive 32-bit integer")
    captured = {}
    for name in dict.fromkeys(args.cases):
        if name not in CAPTURED:
            continue
        path = getattr(args, name)
        if not path or not path.is_file():
            ap.error(f"{name} needs --{name} pointing to a captured input")
        captured[name] = path.resolve()
    if len(set(captured.values())) != len(captured):
        ap.error("each captured node needs its own snapshot")
    out = args.out.resolve()
    out.mkdir(parents=True)
    os.chdir(ROOT)
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    rev = subprocess.check_output(["git", "rev-parse", REVISION], text=True).strip()
    (out / "revision").write_text(rev+"\n")
    with (HERE / "cases.csv").open() as f:
        cases = list(csv.DictReader(f))
    checks = []
    with tempfile.TemporaryDirectory(prefix="adaptive-") as tmp, (out / "results.csv").open("x", newline="") as f:
        binaries = build(Path(tmp).resolve(), rev)
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for name in dict.fromkeys(args.cases):
            group = [c for c in cases if c["name"] == name]
            path = parent(group[0])
            if name not in captured:
                children = ",".join(c["child"] for c in group)
                cmd = [binaries / "save", group[0]["instance"], path, children, out / name]
                with (out / (name+".log")).open("x") as log:
                    subprocess.run(cmd, stdout=log, check=True)
            for c in group:
                key = name+"."+c["child"]
                snap = captured.get(name, out / (key+".bin"))
                fixes = path+","+c["child"]
                if not snap.is_file():
                    check_solution(c["instance"], fixes, None)
                    print(f"{key} closed before CP", flush=True)
                    continue
                for limit in ([10, 50] if args.early else [int(c["limit"])]):
                    arms = args.arms or (["3", "2"] if args.early else c["order"].split())
                    for arm in dict.fromkeys(arms):
                        log = out / f"{key}.{limit}.{arm}.out"
                        cmd = [binaries / "replay", c["instance"], fixes, snap, arm, str(limit), c["line"], str(args.rc_visits)]
                        with log.open("x") as output:
                            subprocess.run(cmd, stdout=output, check=True)
                        row, points = read_result(log, c, limit, args.rc_visits)
                        check_solution(c["instance"], fixes, row)
                        if name in captured:
                            checks.extend([name, c["child"], limit, arm, *pt] for pt in points)
                        writer.writerow(row)
                        f.flush()
                        print(key, limit, arm, row["seconds"], row["post"], row["left"], flush=True)
    if checks:
        with (out / "trace.csv").open("x", newline="") as f:
            writer = csv.writer(f, lineterminator="\n")
            writer.writerow(TRACE)
            writer.writerows(checks)


if __name__ == "__main__":
    main()
