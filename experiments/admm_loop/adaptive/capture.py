"""Save the warm tai60b A33 input immediately before the first CP iteration.

Run from the repository root. Keep the warm files referenced by the state.

    script=experiments/admm_loop/adaptive/capture.py
    python3 -B "$script" "$out/path/a/33.state" "$out/real.bin"

To regenerate the checkpoint from the root, use the unmodified production
solver (0e36664b) and the archived replay script. This can take hours.

    out=$(mktemp -d)
    script=experiments/admm_loop/adaptive/capture.py
    d=experiments/triangle_slack/tai60b
    make -C latest bnb
    python3 -B "$d/replay.py" latest/bnbdrv "$out/path" root
    python3 -B "$d/replay.py" latest/bnbdrv "$out/path" ancestors --jobs 1
    python3 -B "$script" "$out/path/a/parent.state" "$out/real.bin"

With parent.state the script calls replay.one_node to make a temporary
33.state. This avoids the full depth-three solves. Use --verify on an
existing binary to skip the build and solve. The snapshot uses native
int and double formats as in save.C. Different BLAS builds can change
the trajectory and hash. The inherited pool must always match exactly.
"""
import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "experiments/triangle_slack/tai60b"))
import replay

REFERENCE = "b18b9b7cea47a31109424a17e9365be13b6f912eacb163cb1563c7e578bfd71b"


def inherited_pool(path):
    state = replay.State(str(path))
    if state.n != 60 or state.obj != replay.UB or state.found or len(state.nodes) != 1:
        sys.exit("Expected a single tai60b node at the replay cutoff")
    node, warm = state.nodes[0]
    fields = node.split()
    fixed = {i: int(j) for i, j in enumerate(fields[5:65]) if j != "-1"}
    if fixed != {44: 58, 43: 45, 1: 33} or fields[65:68] != ["44", "43", "1"]:
        sys.exit("Expected the ordered fixes 44:58,43:45,1:33")
    if warm is None or not warm.ref or not Path(warm.ref).is_file():
        sys.exit("Missing parent DNN state")
    pool = warm.text.rsplit(" ", 2)[1].encode("ascii")
    if not pool.startswith(b"P1/0/"):
        sys.exit("Missing inherited pool")
    return pool


def capture(work, state, output):
    archive = subprocess.check_output(["git", "archive", "0e36664b", "latest"], cwd=ROOT)
    subprocess.run(["tar", "-xf", "-"], input=archive, cwd=work, check=True)
    subprocess.run(["git", "apply", "--no-index", "--ignore-space-change", HERE / "capture.patch"],
                   cwd=work, check=True)
    subprocess.run(["make", "-s", "-j3", "bnb", "PYTHON=" + sys.executable],
                   cwd=work / "latest", check=True)
    env = dict(os.environ, SAVE_CP_INPUT=str(output), QAP_DNN_TRACE_HIST="1",
               OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    for key in ("QAP_GUIDE_FILE", "QAP_DNN_WARM_DIR", "QAP_NODE_TRACE", "QAP_DNN_TRACE", "QAP_RC_TRACE"):
        env.pop(key, None)
    subprocess.run([work / "latest/bnbdrv", "-p", replay.RECIPE, "-r", state,
                    "-d", "3", "../qaplib/tai60b.dat"], cwd=ROOT / "latest", env=env, check=True)


def verify(output, pool):
    with output.open("rb") as f:
        m, lb, primal, scale = struct.unpack("=iddd", f.read(28))
        if m != 57 or not scale > 0:
            sys.exit("Invalid A33 snapshot header")
        f.seek(16 * (m * m + 1) ** 2, 1)
        if f.read() != pool:
            sys.exit("Snapshot does not contain the exact inherited pool after Y and Z")
        f.seek(0)
        sha = hashlib.sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
    print(f"m={m} lb={lb:.17g} primal={primal:.17g} scale={scale:.17g} pool_bytes={len(pool)}")
    print(f"sha256={sha.hexdigest()} matches_reference={sha.hexdigest() == REFERENCE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("state", type=Path, help="path/a/33.state or path/a/parent.state")
    parser.add_argument("output", type=Path, help="local CP snapshot (real.bin)")
    parser.add_argument("--verify", action="store_true", help="check an existing snapshot only")
    args = parser.parse_args()
    if not __debug__:
        parser.error("replay requires assertions enabled")
    if not args.verify and args.output.exists():
        parser.error("output already exists")
    with tempfile.TemporaryDirectory(prefix="a33-") as tmp:
        work = Path(tmp).resolve()
        state = args.state.resolve()
        if state.name == "parent.state":
            state = replay.one_node(state, replay.PARENTS["a"], "1:33", work / "33.state")
        pool = inherited_pool(state)
        if not args.verify:
            capture(work, state, args.output.resolve())
        verify(args.output, pool)
