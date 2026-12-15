"""Repeat the sko49t c35 node. Use a parent c state made by sko49/replay.py."""
import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "sko49"))
import replay

OPTIONS = {
    "base": "",
    "adaptive": "cut.rc_probe_cp_gap = 0.00125\ncut.rc_probe_gl_gap = 0.001\ncut.rc_probe_record = 1\n",
    "compact": "cut.rc_compact = 1\n",
}
COMMON = """cut.cp_iters = 350
cut.rc_auto_scale = 1
cut.rc_frozen_nodes = 100000
cut.rc_probe_nodes = 2000000
cut.rc_probe_late = 1
cut.rc_probe_max = 49
cut.rc_child_nodes = 20000
"""


def summarize(path):
    children = b"".join(s for s in (path / "result").read_bytes().splitlines(True) if s.startswith(b"node "))
    warm, = (path / "warm").glob("*.dnn")
    print(path.name, "children", hashlib.sha256(children).hexdigest(),
          "warm", hashlib.sha256(warm.read_bytes()).hexdigest())
    for file in ("nodes", "dnn", "rc"):
        line, = (path / file).read_text().splitlines()
        print(path.name, line)


def run(path):
    path.mkdir()
    (path / "warm").mkdir()
    par = path / "test.par"
    par.write_text(replay.RECIPE.read_text().replace(
        "[settings]\n", "[settings]\n" + OPTIONS[path.name] + COMMON, 1))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_DNN_WARM_DIR=str(path / "warm"), QAP_DNN_TRACE_HIST="1",
               QAP_NODE_TRACE=str(path / "nodes"), QAP_RC_TRACE=str(path / "rc"),
               QAP_DNN_TRACE=str(path / "dnn"))
    subprocess.run(["./bnbdrv", "-p", par, "-r", path.parent / "input", "--allow-settings-change",
                    "-d", "6", "-s", "SYM/sko49t.sym", "-o", path / "result", "../qaplib/sko49t.dat"],
                   cwd=replay.ROOT / "latest", env=env, stdout=subprocess.DEVNULL, check=True)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    args = parser.parse_args()
    state, child, _ = replay.select(args.parent.resolve(), "c35")
    with tempfile.TemporaryDirectory() as tmp:
        state.write(str(Path(tmp) / "input"), nodes=[child])
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            for path in pool.map(run, [Path(tmp) / name for name in OPTIONS]):
                summarize(path)
