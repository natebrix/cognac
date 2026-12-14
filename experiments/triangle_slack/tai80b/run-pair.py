"""Replay the two swapped tai80b grandchildren from their original Mac checkpoints."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp
import time
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pilot import DATA, ROOT, UB, State, record

SOLVER = ROOT / "latest/bnbdrv"


def verify_inputs(manifest):
    for line in manifest.decode().splitlines():
        digest, path = line.split()
        if not (ROOT / path).is_file() or sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise SystemExit(f"{path} is missing or changed since the original pilot.")


def fixes(line):
    t = line.split()
    p = list(map(int, t[5:85]))
    history = list(map(int, t[85:85+int(t[4])]))
    if (t[0] != "node" or len(p) != 80 or len(history) != int(t[1]) or
            sorted(history) != [i for i, j in enumerate(p) if j >= 0]):
        raise ValueError("Inconsistent checkpoint history")
    return [f"{i}:{p[i]}" for i in history]


def find_parent(downloads, pattern, expected, policy, pair):
    for path in sorted(downloads.glob(pattern)):
        try:
            if (path.parent / "pilot.par").read_bytes() != policy or record(path.parent, path.stem) != expected:
                continue
            state = State(path)
            if state.found or state.obj != UB:
                continue
            node, = [node for node in state.nodes if fixes(node[0]) == pair]
            return path, state, node
        except (OSError, ValueError, IndexError, StopIteration):
            continue  # An incomplete or unrelated run may also match the filename.
    raise SystemExit(f"No verified parent of {','.join(pair)} under {downloads / pattern}")


def run(out, state, node, pair, settings):
    name = "-".join(pair).replace(":", "-")
    stem = out / name
    state.zero_stats()
    state.write(str(stem.with_suffix(".input")), nodes=[node])
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_DNN_WARM_DIR=str(out / "warm"), QAP_DNN_TRACE_HIST="1")
    for tag in ("NODE", "DNN", "RC"):
        env["QAP_" + tag + "_TRACE"] = str(stem.with_suffix("." + tag.lower()))
    print(f"Starting {','.join(pair)}", flush=True)
    start = time.monotonic()
    with stem.with_suffix(".log").open("x") as log:
        subprocess.run([SOLVER, "-p", out / "pilot.par", "-o", stem.with_suffix(".state"),
                        "-d", "2", "-r", stem.with_suffix(".input"), DATA], cwd=ROOT / "latest",
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    stem.with_suffix(".metrics").write_text(f"rc 0 wall_s {time.monotonic()-start:.4f}\n")
    result = record(out, name)
    trace = result["node"].split()
    if trace[:3] != ["node", "2", ",".join(pair)] or result["settings"] != settings:
        raise ValueError("Wrong processed node or solver settings")
    children = [fixes(line) for line, _ in State(stem.with_suffix(".state")).nodes]
    if any(len(child) != 3 or child[:2] != pair for child in children):
        raise ValueError("Unexpected descendant")
    result["survivors"] = [child[2] for child in children]
    if len(set(result["survivors"])) != result["children"] or len(children) != (
            int(trace[10]) if trace[7] == "B" else 0):
        raise ValueError("Descendant count mismatch")
    report = stem.with_suffix(".json")
    report.write_text(json.dumps(result, indent=2) + "\n")
    print(result["node"], flush=True)
    return report


def main(check):
    downloads = Path.home() / "Downloads"
    with ZipFile(HERE / "full.zip") as full, ZipFile(HERE / "nearby.zip") as nearby:
        manifest = full.read("inputs.sha256")
        policy = full.read("wide/pilot.par")
        if nearby.read("inputs.sha256") != manifest or nearby.read("pilot.par") != policy:
            raise ValueError("Archived inputs differ")
        left = json.loads(full.read("wide/path.json"))
        right = json.loads(nearby.read("6-37.json"))
        right.pop("survivors")
    verify_inputs(manifest)
    cases = [("tai80b-full-*/wide/path.state", left, ["6:0", "11:37"]),
             ("tai80b-nearby-*/6-37/sibling.state", right, ["6:37", "11:0"])]
    parents = [find_parent(downloads, pattern, expected, policy, pair) for pattern, expected, pair in cases]
    print("Matched both parents, warm states, solver and inputs.", flush=True)
    if check:
        return
    out = Path(mkdtemp(prefix="tai80b-pair-", dir=downloads))
    (out / "warm").mkdir()
    (out / "pilot.par").write_bytes(policy)
    archive = out / "pair.zip"
    print(f"Results: {archive}", flush=True)
    with ZipFile(archive, "x", compression=ZIP_DEFLATED) as z:
        z.writestr("inputs.sha256", manifest)
        z.writestr("pilot.par", policy)
    for (_, expected, pair), (path, state, node) in zip(cases, parents):
        verify_inputs(manifest)
        if (out / "pilot.par").read_bytes() != policy or record(path.parent, path.stem) != expected:
            raise SystemExit("Parent or policy changed before replay.")
        report = run(out, state, node, pair, expected["settings"])
        with ZipFile(archive, "a", compression=ZIP_DEFLATED) as z:
            z.write(report, report.name)
        print(f"Updated {archive}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify both parents without running the solver")
    main(parser.parse_args().check)
