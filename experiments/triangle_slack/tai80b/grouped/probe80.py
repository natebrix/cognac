"""Two bounded DNN probes from the existing tai80b Mac pilot. No tree updates."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(HERE), str(ROOT / "bench")]
import parallel
from design import diag

PILOT = runpy.run_path(str(HERE.parent / "tai80b-c7.py"))
REV = "b50b6aad880860f97ee15fbe44139088661f36be"
# Keep the original pair reproducible, including any cached arm on the Mac.
PROBE = "3f099b475dddee43b196c5d7c3c546fd7c34d6e6"
CUTOFF = 818415043.05


def probe_file(name):
    path = (HERE / name).relative_to(ROOT)
    return subprocess.check_output(["git", "show", f"{PROBE}:{path}"], cwd=ROOT)


def build(directory):
    # Isolate the experimental binary from both the checkout and the pilot.
    code = subprocess.check_output(["git", "archive", REV, "latest", "qaplib/tai80b.dat"], cwd=ROOT)
    subprocess.run(["tar", "-xf", "-", "-C", directory], input=code, check=True)
    for name in ("group_probe.C", "group.mk"):
        (directory / name).write_bytes(probe_file(name))
    with (directory / "build.log").open("w") as log:
        proc = subprocess.run(["make", "-C", "latest", "-j3", "-f", "../group.mk", "group_probe"],
                       cwd=directory, env=PILOT["env"](), stdout=log, stderr=subprocess.STDOUT)
    if proc.returncode:
        sys.exit((directory / "build.log").read_text()[-4000:])


def verify_mask(output, label, rows):
    lines = [x.split() for x in output.splitlines() if x.strip()]
    group, = (x for x in lines if x[0] == "group")
    members = [x for x in lines if x[0] == "member"]
    if (group[1:4] != [label, "25", "20"] or len(members) != 20 or
            sorted(int(x[2]) for x in members if x[1] == label and x[3] == "25") != rows or
            sum(float(x[4]) > CUTOFF for x in members) != int(group[6])):
        raise ValueError("Unexpected group result")
    return group


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=Path.home()/"dev/tai80b-c7")
    parser.add_argument("--lab", type=Path, default=Path.home()/"dev/tai80b-groups")
    flags = parser.add_mutually_exclusive_group(required=True)
    flags.add_argument("--check", action="store_true")
    flags.add_argument("--run", action="store_true")
    args = parser.parse_args()
    pilot = args.pilot.resolve()
    path = pilot/"root/root.state"
    if not path.is_file():
        sys.exit(f"Saved wide root missing at {path}. No solve started.")
    _, expected, _ = PILOT["archives"](ROOT)
    _, nodes, root, matched = PILOT["load_root"](parallel, pilot, expected)
    if not matched:
        sys.exit("This is not the archived wide root. No solve started.")
    y = diag(Path(nodes[0][1].ref).read_bytes(), 80)
    geo = list(range(3,13)) + list(range(33,43))
    mass = sorted(sorted(range(80), key=lambda i: (y[i,25], i))[:20])
    plan = {"revision": REV, "state": root["frontier_sha256"], "warm": root["warm_sha256"],
            "code": sha256(probe_file("group_probe.C")).hexdigest(), "column": 25, "iterations": 200,
            "cutoff": CUTOFF, "groups": {"geo": geo, "mass": mass}}
    lab = args.lab.resolve()
    lab.mkdir(parents=True, exist_ok=True)
    spec = lab/"plan.json"
    if spec.exists() and json.loads(spec.read_text()) != plan:
        sys.exit("Existing plan changed. Choose a new --lab.")
    print("Matched the full pilot. Column 25, 20 rows each, overlap", len(set(geo)&set(mass)))
    for name, rows in plan["groups"].items():
        print(name, "diagonal sum", round(sum(y[i,25] for i in rows), 6), rows)
    with tempfile.TemporaryDirectory(dir=lab) as tmp:
        d = Path(tmp)
        build(d)
        if args.check:
            print("Build and data checked. No bounds run.")
            return
        PILOT["save"](spec, plan)
        report = {}
        for label, ids in plan["groups"].items():
            if label == "mass" and ids == geo:
                print("Identical masks. No second probe needed.")
                break
            result = lab/(label+".json")
            if not result.exists():
                print(time.strftime("%H:%M:%S"), "Probing", label, flush=True)
                request = " ".join(map(str, [label,25,200,0,*ids]))+"\n"
                start = time.monotonic()
                output = subprocess.check_output([d/"group_probe", d/"qaplib/tai80b.dat", path, str(CUTOFF)],
                                                 input=request, text=True, env=PILOT["env"]())
                entry = {"output": output, "wall_s": time.monotonic()-start}
                verify_mask(output, label, ids)
                PILOT["save"](result, entry)
            report[label] = json.loads(result.read_text())
            g = verify_mask(report[label]["output"], label, ids)
            print(label, "iterations", g[4], "LB", g[5], "members proved", g[6], "CPU s", g[8], flush=True)
        PILOT["save"](lab/"results.json", {"plan": plan, "records": report})
        print(lab/"results.json")


if __name__ == "__main__":
    main()
