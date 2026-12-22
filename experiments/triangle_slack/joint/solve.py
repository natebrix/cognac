"""Matched child-only tai25b integration smoke test on Linux and SciPy OpenBLAS."""
import argparse
import csv
import re
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import scipy

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/"production")]
from build import ROOT, replace
from smoke import laptop_params, RECIPES, State, objective, read_instance, parse_output


def solve(work, witness):
    src = work/"latest"
    src.mkdir()
    for name in subprocess.check_output(["git", "ls-files", "latest"], cwd=ROOT, text=True).splitlines():
        dst = work/name
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT/name, dst)
    lib = next((Path(scipy.__file__).resolve().parents[1]/"scipy.libs").glob("libscipy_openblas-*.so"))
    par = laptop_params(work, "child", RECIPES/"tai50b_cp_rc.par")
    par.write_text(replace(par.read_text(), "cut.rc_nodes = 5000000", "cut.rc_nodes = 0"))
    if witness:
        par.write_text(replace(par.read_text(), "cut.rc_nodes = 0", "cut.rc_nodes = 0\ncut.rc_child_witness = 1"))
    data = ROOT/"qaplib/tai25b.dat"
    ins = read_instance(data)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("mode nodes objective cpu_s rc".split())
    for mode in (0, 1):
        if mode:
            kernel = src/"rcbound.C"
            kernel.write_text(replace(kernel.read_text(), "      cost = &next;", """      remaining -= lap;
      for (int i = 0; i < m; ++i) if (i != col)
        for (int j = 0; j < m; ++j) if (j != row)
          next[i][j] = sub[i - (i > col)][j - (j > row)];
      cost = &next;"""))
        subprocess.run(["make", "-s", "-j2", "bnb", "DNN_LAPACK_DEFS=-DDNN_BLAS_PREFIX=scipy_ -DDNN_OPENBLAS",
                        f"DNN_LAPACK={lib} -Wl,-rpath,{lib.parent}"], cwd=src, check=True, stdout=sys.stderr)
        env = {k:v for k,v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
        output, trace = work/f"{mode}.state", work/f"{mode}.rc"
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", QAP_RC_TRACE=str(trace))
        console = subprocess.check_output([src/"bnbdrv", "-p", par, "-u", "344355647", "-o", output, data],
                                          cwd=ROOT/"latest", env=env, text=True)
        (work/f"{mode}.log").write_text(console)
        result = parse_output(console)
        saved = State(str(output))
        p = list(map(int, saved.perm))
        if (not result["finished"] or saved.nodes or not saved.found or result["objective"] != 344355646
                or sorted(p) != list(range(ins[0])) or objective(ins, p) != 344355646 or saved.obj != 344355646):
            raise ValueError(result)
        log = trace.read_text().strip()
        if " ready 1 " not in log:
            raise ValueError("No RC trace")
        log = re.sub(r"(?m)^pid [0-9]+ ", "", log)
        writer.writerow([mode, result["nodes"], saved.obj, result["solver_time"], log])
        sys.stdout.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--witness", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        solve(Path(tmp), args.witness)
