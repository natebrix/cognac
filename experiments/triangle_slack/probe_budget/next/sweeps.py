"""Matched cold-root trajectories with one or two Dykstra sweeps."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[4]
CASES = {"tai25b": 344355646, "tai30b": 637117113}


def run(case):
    name, arm = case
    original = ROOT / f"infra/phase1/recipes/tai60b_{arm}.par"
    # Retain the same ADMM controls and incumbent policy. Stop measuring
    # before exit postprocessing so CP times isolate the extra sweep.
    params = original.read_text().replace(
        "../infra/phase1/recipes/tai60b.regions",
        f"../experiments/bound_lab/regions/regions/{name}.comb.txt",
    ).replace("cut.cp_iters = 3000", "cut.cp_iters = 1000").replace(
        "cut.rc_nodes = 5000000", "cut.rc_nodes = 0"
    ).replace("cut.rc_child_nodes = 20000", "cut.rc_child_nodes = 0")
    with tempfile.TemporaryDirectory() as tmp:
        par, dnn = Path(tmp) / "test.par", Path(tmp) / "dnn"
        par.write_text(params)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
                   QAP_DNN_TRACE_HIST="1", QAP_DNN_TRACE=str(dnn))
        subprocess.run(["./bnbdrv", "-p", par, "-u", str(CASES[name]+1), "-d", "0",
                        "-o", Path(tmp)/"state", f"../qaplib/{name}.dat"],
                       cwd=ROOT / "latest", env=env, stdout=subprocess.DEVNULL, check=True)
        line, = dnn.read_text().splitlines()
        return f"{name} {arm}  {line.split(' fixes', 1)[1]}"


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for line in pool.map(run, [(name, arm) for name in CASES for arm in ("probe2m", "sweeps")]):
            print(line, flush=True)
