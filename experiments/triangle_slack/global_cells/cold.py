"""Cold DNN controls on two children of the archived h60m40 34:16 node."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run import HELD, build, cases, line_info, prepare, rows
from collect import ROOT

DATA = ROOT / "qaplib/tai60b.dat"
OPTIONS = "-s 0 -l 1 -B .21 -G 1 -g 1 -H 0 -d 3 -L 2 -r 120 -k 10 -T 1 -v -dumpY".split()


def parent(tmp):
    case = cases(HELD / "cases.csv")["h60m40"]
    fix = "34:16"
    rr, cc, line, _, costs, _ = line_info(case, fix, rows(case["instance"]))
    buf, poly, m, goal, base, _, _, cutoff = prepare(HELD / "data", case["tag"], fix, False, True, case)
    head, _, cells, _, _ = subprocess.check_output([build(tmp), "0"], input=buf).decode().splitlines()
    gl, _ = map(int, head.split())
    assert -1e-4 <= poly - gl/256 <= (m+1)**2/256 + 1e-4
    mask = cells.split()[7]
    assert line == "c10" and m == 40 and cells.startswith("cells ") and mask.count("1") == 1295
    assert goal == 608215055 and cutoff == 608215054.05
    # The saved LAPs use object then cell. dnntest -E takes original row:column.
    dead = {(r, c) for i, r in enumerate(rr) for j, c in enumerate(cc) if mask[j*m+i] == "0"}
    live = [key for key in costs if tuple(map(int, key.split(":"))) not in dead]
    assert len(dead) == 305 and len(live) == 22
    assert min(live, key=costs.get) == "21:10" and max(live, key=costs.get) == "31:10"
    return case["parent"] + "," + fix, dead, goal, base, cutoff


def read(path, fixes, cutoff, eliminated, limit):
    lines = path.read_text().splitlines()
    assert lines[0].startswith("settings ") and " hash " in lines[0]
    policy = lines[0].split()[-1]
    node, = (s for s in lines if s.startswith("node 0 "))
    result, = (s for s in lines if s.startswith("RESULT "))
    header = dict(x.split("=") for x in node.split()[2:])
    final = dict(x.split("=") for x in result.split()[1:])
    # Recompute the fixed constant from the original directed integer data.
    n, *data = map(int, DATA.read_text().split())
    a, b = np.array(data, dtype=np.int64).reshape(2, n, n)
    ir, ic = zip(*(map(int, pair.split(":")) for pair in fixes.split(",")))
    shift = int((a[np.ix_(ir, ir)] * b[np.ix_(ic, ic)]).sum())
    assert float(header["shift"]) == shift and float(header["cutoff"]) == cutoff
    rr = [r for r in range(n) if r not in ir]
    cc = [c for c in range(n) if c not in ic]
    m = int(header["m"])
    assert m == len(rr) == len(cc) == 39 and len(ir) == int(header["fixed"]) == 21
    assert final["m"] == str(m) and int(final["certs"]) > 0 and final["cert_fail"] == "0"
    lb = float(final["lb"])
    assert np.isfinite(lb) and 0 < int(final["iters"]) <= limit
    assert (lb > cutoff) == bool(int(final["fathomed"]))
    assert lb > cutoff or int(final["iters"]) == limit
    # Verify both the row and the column for every forbidden lifted label.
    y = np.fromfile(str(path) + ".Y.bin", dtype=np.float64).reshape((m*m+1, m*m+1))
    assert np.isfinite(y).all() and y[0, 0] == 1
    indices = [1 + m*rr.index(i) + cc.index(j) for i, j in eliminated]
    active = sum(np.any(y[k]) or np.any(y[:, k]) for k in indices)
    return policy, shift, final, active


def experiment(tmp, solver, limit, reverse=False, sibling_control=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DNN_", "QAP_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    prefix, dead, goal, base, cutoff = parent(tmp)
    policy = None
    for row in ((21,) if sibling_control else (31, 21)):
        assert (row, 10) not in dead
        eliminated = sorted((i, j) for i, j in dead if i != row and j != 10)
        names = ",".join(f"{i}:{j}" for i, j in eliminated)
        fixes = f"{prefix},{row}:10"
        first_control = (row == 31) != reverse
        arms = ("base", "mask") if first_control else ("mask", "base")
        for arm in (("base",) if sibling_control else arms):
            path = tmp / f"cold-{row}-{arm}.txt"
            cmd = [solver, "-x", fixes, "-c", str(cutoff), "-i", str(limit), *OPTIONS, path]
            if arm == "mask":
                cmd.extend(["-E", names])
            with path.open("x") as log:
                subprocess.run([*cmd, DATA], env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
            settings, shift, result, active = read(path, fixes, cutoff, eliminated, limit)
            assert policy in (None, settings)
            policy = settings
            if arm == "mask":
                assert active == 0
            else:
                assert active > 0
            capped = min(goal, float(result["lb"]))
            yield dict(fix=f"{row}:10", arm=arm, policy=policy, shift=shift,
                       mask_sha256=hashlib.sha256(names.encode()).hexdigest(), mask_size=len(eliminated),
                       nonzero_mask_labels=active, cutoff=cutoff, final_lb=result["lb"],
                       capped_lb=capped, with_parent_lb=max(base, capped),
                       **{k: result[k] for k in ("iters", "cpu", "certs", "cert_fail", "margin", "status")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--solver", type=Path, default=ROOT / "latest/dnntest")
    ap.add_argument("--iters", type=int, default=300)
    ap.add_argument("--reverse", action="store_true")
    ap.add_argument("--sibling-control", action="store_true", help="only the 21:10 unmasked arm")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        writer = None
        for row in experiment(Path(folder), args.solver.resolve(), args.iters, args.reverse, args.sibling_control):
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()
