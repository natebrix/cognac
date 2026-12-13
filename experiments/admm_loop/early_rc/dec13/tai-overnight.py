#!/usr/bin/env python3
"""Cognac, from the checkout root: make solver && caffeinate -i python3 -I ~/Downloads/tai-overnight.py

Run the two post-CP RC switches in a factorial design, plus a frozen-exit arm.
Eight local workers, no guide. No network, checkout edits or automatic publication.
The results zip beside this script is refreshed after each arm. It excludes scratch,
logs and checkpoints. Interrupted arms do not count as solves.
"""
import csv
import gzip
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT = Path.cwd()
BASE = ROOT / "infra/phase1/recipes/tai50b_cp.par"
if not BASE.is_file() or not (ROOT / "latest/bnbdrv").is_file():
    sys.exit("Run make solver and launch from the Cognac checkout root.")
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
from coord.common import State, objective, read_instance
import tree_check

# The order of the four main arms is reversed for the second instance.
ARMS = {"cp": (0, 0, 0), "both": (5000000, 20000, 0),
        "parent": (5000000, 0, 0), "child": (0, 20000, 0),
        "frozen": (5000000, 20000, 100000)}
FIELDS = ("instance arm status wall_s cpu_s nodes depth cp_calls cp_s "
          "screened excluded parent_visits frozen_checks frozen_hits frozen_s objective").split()
JOBS = 8
WINDOW = 7.5 * 3600
ARM_LIMIT = 75 * 60
RESERVE = 5 * 1024**3


def params(n, arm):
    lines = [s.split("#", 1)[0].strip() for s in BASE.read_text().splitlines()]
    regions = f"experiments/bound_lab/regions/regions/tai{n}b.comb.txt"
    changes = {"cut.regions = ../infra/phase1/recipes/tai50b.regions": "cut.regions = ../" + regions,
               "when = depth 5:48": f"when = depth 5:{n-2}", "[block d5-48]": f"[block d5-{n-2}]"}
    if (not (ROOT/regions).is_file() or any(lines.count(k) != 1 for k in changes)
            or any(s.startswith("cut.rc_") for s in lines) or lines.count("[settings]") != 1):
        raise ValueError("Check the tai50b CP recipe and the region files")
    keys = ("cut.rc_nodes", "cut.rc_child_nodes", "cut.rc_frozen_nodes")
    changes["[settings]"] = "[settings]\n" + "\n".join(f"{k} = {v}" for k,v in zip(keys, ARMS[arm]))
    return "\n".join(changes.get(s,s) for s in lines if s) + "\n"


def archive(out):
    # Keep the last complete bundle readable even during the following run.
    dest = out.parent / (out.name + ".zip")
    temp = out / "partial.zip"
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.rglob("*")):
            if f.is_file() and f.suffix in (".par", ".csv", ".gz", ".py", ".txt"):
                z.write(f, str(f.relative_to(out)))
    temp.replace(dest)
    return dest


def run_one(n, arm, out, deadline):
    inst = f"tai{n}b"
    dest = out / (inst + "-" + arm)
    dest.mkdir()
    par, state = dest/"policy.par", dest/"final.state"
    par.write_text(params(n, arm))
    data = ROOT / f"qaplib/{inst}.dat"
    opt = int((ROOT / f"QAPSOLN/{inst}.sln").read_text().split()[1])
    env = {k:v for k,v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OMP_NUM_THREADS="1")
    for key in ("NODE", "DNN", "RC"):
        env[f"QAP_{key}_TRACE"] = str(dest / key.lower())
    print(time.strftime("%H:%M:%S"), inst, arm, "starting", flush=True)
    start = time.monotonic()
    row = dict(instance=inst, arm=arm)
    with tempfile.TemporaryDirectory(prefix="tai-rc-") as work, (dest/"run.log").open("w") as log:
        cmd = [sys.executable, "-I", "bench/parallel.py", str(data), "--jobs", str(JOBS),
               "--ub", str(opt+1), "--params", str(par), "--workdir", work,
               "--checkpoint", str(state), "--checkpoint-every", "900",
               "--wall-limit", str(max(1, min(ARM_LIMIT, deadline-start-120)))]
        proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while proc.poll() is None:
                if time.monotonic() >= deadline:
                    row["status"] = "window-ended"
                    break
                if min(shutil.disk_usage(d).free for d in (out,work)) < RESERVE:
                    row["status"] = "low-disk"
                    break
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        finally:
            # Only the isolated group started for this arm, including its workers.
            if proc.poll() is None or proc.returncode not in (0,3):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
    row["wall_s"] = round(time.monotonic()-start, 2)
    for key in ("node", "rc", "dnn"):
        f = dest / key
        if f.exists():
            with f.open("rb") as src, gzip.open(dest/(key+".gz"), "wb") as dst:
                shutil.copyfileobj(src, dst)
    if "status" in row:
        return row
    if proc.returncode == 3:
        return dict(row, status="time-limit")
    if proc.returncode:
        raise RuntimeError(f"solver exit {proc.returncode}, see {dest/'run.log'}")
    st = State(str(state))
    perm = [int(x) for x in st.perm]
    if (st.n != n or st.nodes or not st.found or st.obj != opt or sorted(perm) != list(range(n))
            or objective(read_instance(data), perm) != opt):
        raise ValueError(f"Invalid final state for {dest.name}")
    nodes = (dest/"node").read_text().splitlines()
    if not nodes or nodes[0].split()[1:3] != ["0","-"] or tree_check.check(str(dest/"node.gz")):
        raise ValueError(f"Invalid tree for {dest.name}")
    (dest/"solution.txt").write_text(f"{n} {opt}\n" + " ".join(str(x+1) for x in perm) + "\n")
    recs = []
    if (dest/"rc").exists():
        for line in (dest/"rc").read_text().splitlines():
            t = line.split()
            recs.append(dict(zip(t[::2], t[1::2])))
    return dict(row, status="PASS", objective=opt, nodes=st.counters[0],
                cpu_s=round(st.times[0],3), depth=max(int(x.split()[1]) for x in nodes),
                cp_calls=sum(st.arrays["cut_n_level"]), cp_s=round(sum(st.arrays["cut_t_level"]),3),
                screened=sum(int(x["children"]) for x in recs), excluded=sum(int(x["excluded"]) for x in recs),
                parent_visits=sum(int(x["parent_nodes"]) for x in recs),
                frozen_checks=sum("frozen_hit" in x for x in recs),
                frozen_hits=sum(int(x.get("frozen_hit",0)) for x in recs),
                frozen_s=round(sum(float(x.get("frozen_cpu",0)) for x in recs),5))


def main():
    order = [(35,k) for k in ("cp","both","parent","child","frozen")]
    order += [(40,k) for k in ("child","parent","both","cp","frozen")]
    for n,k in order:
        params(n,k)
    if "cut.rc_frozen_nodes" not in (ROOT/"latest/settings.C").read_text():
        sys.exit("Use research/triangle-slack with frozen RC support.")
    deadline = time.monotonic() + WINDOW
    out = Path(tempfile.mkdtemp(prefix="tai-rc-", dir=str(Path(__file__).resolve().parent)))
    print("Results:", out, flush=True)
    shutil.copyfile(__file__, out/"tai-overnight.py")
    rev = subprocess.check_output(["git","rev-parse","HEAD"], text=True).strip()
    dirty = bool(subprocess.check_output(["git","status","--porcelain","--","latest","bench/parallel.py"]))
    (out/"run.txt").write_text(f"commit {rev}\nsolver changes {dirty}\njobs {JOBS}\nUB best+1, guide none\n")
    passed = 0
    with (out/"summary.csv").open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        f.flush()
        bundle = archive(out)
        for n,k in order:
            if deadline-time.monotonic() < 180 or shutil.disk_usage(out).free < RESERVE:
                print("Stopped before the next run for time or disk space.")
                break
            try:
                row = run_one(n,k,out,deadline)
            except Exception:
                writer.writerow(dict(instance=f"tai{n}b",arm=k,status="ERROR"))
                f.flush()
                archive(out)
                raise
            writer.writerow(row)
            f.flush()
            bundle = archive(out)
            print(row, flush=True)
            passed += row["status"] == "PASS"
            if row["status"] in ("low-disk","window-ended"):
                break
    print((out/"summary.csv").read_text())
    print(f"{passed}/{len(order)} verified. Share this file:\n{bundle}", flush=True)


if __name__ == "__main__":
    main()
