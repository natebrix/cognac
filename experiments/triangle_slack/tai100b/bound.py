"""Price a regional flow inequality with the unmodified QPB solver. No subtree search."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from structure import ROOT, load, below, crossing, linkage


def region_prices(f, group, ref):
    # A feasible set gives an enumeration cap, never the bound itself.
    # Find the exact minimum, then remove each member in turn. A swap
    # gives a cap containing all the required conditional minima.
    n = len(f)
    selected = {ref[i] for i in group}
    def alternative(s, i):
        return min(crossing(f, s - {i} | {j}) for j in range(n) if j not in s)
    mu, ids = below(f, len(group), crossing(f, selected))[0]
    cap = max(alternative(set(ids), i) for i in ids)
    feasible = below(f, len(group), cap)
    assert feasible[0] == (mu, ids)
    outside, x = max((next(v for v,t in feasible if j not in t), j) for j in ids)
    return x, mu, outside


def transform(d, group, x, mu, outside, weight):
    # Subtract weight * flow(p[S]). Restore its lower bound via column x,
    # which is selected exactly once. All arithmetic here is integral.
    assert weight >= 0 and outside >= mu
    inside = np.isin(np.arange(len(d)), list(group))
    residual = d - weight * (inside[:, None] != inside[None, :])
    linear = np.zeros_like(d)
    linear[:, x] = weight * np.where(inside, mu, outside)
    return residual, linear


def root(ub, folder, par, data, label):
    trace = folder / f"{label}.nodes"
    recipe = folder / "test.par"
    recipe.write_text(par)
    env = {k:v for k,v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(QAP_NODE_TRACE=str(trace), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    run = subprocess.run(["./bnbdrv", "-u", str(ub), "-p", recipe, "-d", "0", "-o",
                          folder / "root.state", data], cwd=ROOT/"latest", env=env, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if run.returncode:
        raise RuntimeError(run.stdout)
    line, = trace.read_text().splitlines()
    t = line.split()
    assert t[:3] == ["node", "0", "-"] and t[4:8] == ["-", "-", f"{ub-.95:.4f}", "B"], line
    assert float(t[3]) <= ub - 1
    return line


def original(n):
    name = f"tai{n}b"
    _, _, _, value = load(n)
    with tempfile.TemporaryDirectory() as tmp:
        return root(value + 1, Path(tmp), (HERE/"root.par").read_text(),
                    ROOT/f"qaplib/{name}.dat", "raw")


def price(n):
    name = f"tai{n}b"
    a, f, ref, value = load(n)
    d = np.asarray(a, dtype=np.int64)
    b = np.asarray((ROOT / f"qaplib/{name}.dat").read_text().split()[1+n*n:], dtype=np.int64).reshape(n,n)
    history = linkage(a, range(n))
    steps = list(history)
    lo, _ = max(zip(steps, steps[1:]), key=lambda t: t[1]-t[0])
    group = history[lo][0]
    x, mu, outside = region_prices(f, group, ref)
    inside = np.isin(np.arange(n), list(group))
    split = inside[:, None] != inside[None, :]
    span = d[split].min()
    assigned = {ref[i] for i in group}
    flows = crossing(f, assigned)
    print(f"{name} S {sorted(group)} facility {x} cut {mu} outside {outside} spacing {span}")
    # Rule 2 avoids lookahead after the measured bound. Keep the same FW
    # options as the ordinary root, then repeat at a larger budget.
    par = (HERE/"root.par").read_text().split("[branch")[0] + """
[branch score]
rule = 2

[block all]
branch = score
bounds = root
"""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        def measure(weight, conditional, label, recipe):
            residual, linear = transform(d, group, x, mu, outside if conditional else mu, weight)
            assert residual.min() >= 0
            restored = outside if conditional and x not in assigned else mu
            test = (residual * b[np.ix_(ref, ref)]).sum() + linear[np.arange(n), ref].sum()
            assert test == value - weight*(flows-restored) <= value
            data = tmp / "priced.dat"
            np.savetxt(data, np.vstack((residual, b, linear)), fmt="%d", header=str(n), comments="")
            return float(root(value+1, tmp, recipe, data, label).split()[3])

        print("limit/giveup  weight    plain cut LB   conditional LB    gain vs zero  remaining gap")
        for cap, give in [(150,100), (1000,1000)]:
            recipe = par.replace("fw = 150", f"fw = {cap}").replace("fw_giveup = 100", f"fw_giveup = {give}")
            for i in (0,1,2,4,6,8):
                w = int(i*span//8)
                u = measure(w, False, f"cut{cap}_{i}", recipe)
                v = measure(w, True, f"outside{cap}_{i}", recipe) if w else u
                if not i:
                    base = v
                print(f"{cap:4}/{give:<4} {w:10d} {u:15.2f} {v:16.2f} {v-base:15.2f} {(value-v)/value:13.4%}", flush=True)


if __name__ == "__main__":
    for size in (100, 80, 60):
        if sys.argv[1:] == ["--lookahead"]:
            print(f"tai{size}b", original(size), flush=True)
        elif len(sys.argv) == 1:
            price(size)
        else:
            raise SystemExit("usage: bound.py [--lookahead]")
