"""tai80b fixed-price smoke test. Default checks archived traces offline.
Use --run to repeat BOTH roots locally, one at a time (~8 GiB, several CPU minutes each).
Only the translated lower bounds have meaning for the original objective.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / d) for d in ("tai80b", "tai100b")]
from pilot import DATA, ROOT, State, UB, recipe
from structure import load, below, crossing

N, S, KEY = 80, range(74, 80), 49
W, MU, OUT = 301, 185318, 199859
SOLVER = ROOT / "latest/bnbdrv"


def inputs():
    a, flow, ref, value = load(N)
    assert value + 1 == UB
    # Certify both constants without assuming any knowledge of the minimizers.
    sets = below(flow, len(S), OUT)
    assert sets[0][0] == MU and min(v for v, t in sets if KEY not in t) == OUT
    assert min(a[i][j] for i in S for j in range(S.start)) == 402
    raw = list(map(int, DATA.read_text().split()[1+N*N:]))
    b = [raw[i:i+N] for i in range(0, N*N, N)]
    d = [[v - W*((i in S) != (j in S)) for j, v in enumerate(row)] for i, row in enumerate(a)]
    # Keep W*MU outside the lifted objective, to avoid inflating max |L|.
    c = [[W*(OUT-MU) if i not in S and j == KEY else 0 for j in range(N)] for i in range(N)]
    rng = random.Random(80)
    for p in [ref] + [rng.sample(range(N), N) for _ in range(48)]:
        t = {p[i] for i in S}
        rhs = MU if KEY in t else OUT
        cost = sum(c[i][p[i]] for i in range(N)) + W*MU
        cost += sum((d[i][j]-a[i][j])*b[p[i]][p[j]] for i in range(N) for j in range(N))
        assert cost == W * (rhs-crossing(flow, t)) <= 0
        if p is ref:
            assert cost == 0
    # For symmetric distances L[ia,jb] = A[i,j] * flow[a,b]/2,
    # L[0,ia] = C[i,a]/2. Track the change in DNN's normalization.
    peak = max(map(max, flow))
    scales = max(map(max, a))*peak/2, max(max(map(max, d))*peak, max(map(max, c)))/2
    data = f"{N}\n" + "".join(" ".join(map(str, row))+"\n" for row in d+b+c)
    # Recover the original short control, before cut.rc_max_free was exposed.
    # Both the former built-in ceiling and its current default exclude m=80.
    par = recipe(True, True).replace("cut.rc_probe_max = 80\ncut.rc_max_free = 60", "cut.rc_probe_max = 60")
    assert sha256(par.encode()).hexdigest() == "1fa2d56207821478138437d0d66ec43b658bbba6c742b409bfb4349fa160309d"
    return data, par, scales


def collect(folder):
    state = State(folder / "root.state")
    assert state.n == N and state.counters[0] == 1 and not state.found
    assert not (folder / "root.rc").exists()
    info = dict(settings=state.settings[0], solver_cpu_s=round(state.times[0], 6))
    for tag in ("node", "dnn"):
        info[tag], = (folder / f"root.{tag}").read_text().splitlines()
    return info


def run(data, par, weight):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        path = DATA
        if weight:
            path = folder / "input.dat"
            path.write_text(data)
        (folder / "short.par").write_text(par)
        (folder / "warm").mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
        env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
                   QAP_DNN_WARM_DIR=str(folder/"warm"), QAP_DNN_TRACE_HIST="1")
        for tag in ("NODE", "DNN", "RC"):
            env[f"QAP_{tag}_TRACE"] = str(folder / ("root."+tag.lower()))
        subprocess.run([SOLVER, "-p", folder/"short.par", "-o", folder/"root.state", "-d", "0",
                        "-u", str(UB-weight*MU), path], cwd=ROOT/"latest", env=env,
                       check=True, stdout=subprocess.DEVNULL)
        return collect(folder)


def report(weight, info):
    # Compare certified columns in the original objective. Never accept a
    # permutation, a residual budget, or a child from a modified objective.
    t = info["node"].split()
    delta = weight*MU
    assert weight in (0, W)
    assert t[:3] == ["node", "0", "-"] and t[6:8] == [f"{UB-delta-.95:.4f}", "B"]
    first, cut = info["dnn"].split(" | ")[1:3]
    assert "iters 60 " in first and "iters 12 " in cut
    assert first.split()[2] == t[4] and cut.split()[3] == t[5]
    bounds = [float(v)+delta for v in t[3:6]]
    assert max(bounds) <= UB-1
    print(f"{weight:6d} {delta:10d}", *(f"{x:15.4f}" for x in bounds),
          f"{info['solver_cpu_s']:10.3f}  {t[9]:>4} {t[10]:>4}")
    return bounds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="run two fresh short roots")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("Use Python without -O to keep validation enabled")
    data, par, scales = inputs()
    if args.run:
        build = sha256(SOLVER.read_bytes()).hexdigest()
        base, priced = (run(data, par, w) for w in (0, W))
        assert build == sha256(SOLVER.read_bytes()).hexdigest()
    else:
        build, base, priced = json.loads((HERE / "price.txt").read_text().splitlines()[-1])
    assert base["settings"] == priced["settings"]
    print(f"Solver SHA-256 {build}, settings {base['settings']}. The last line records both raw traces.")
    print("tai80b root, 60 DNN + 12 CP steps, RC off. Bounds include the offset.")
    print(f"Lifted max |L| is {scales[0]} then {scales[1]}. The ADMM normalization changes.")
    print("weight     offset             QPB             DNN         CP best      CPU s  line kids")
    lo = report(0, base)
    hi = report(W, priced)
    print("change            ", *(f"{b-a:+15.4f}" for a, b in zip(lo, hi)))
    print(json.dumps([build, base, priced]))


if __name__ == "__main__":
    main()
