"""Replay real 56-free tai60b CP probes on their own and the opposite reduced objective."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from pathlib import Path
import struct
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = HERE.parents[1]/"selective/threshold/traces.zip"
M, N = 56, 56*56+1
CASES = ("a24", "b24")
FIELDS = ("src col step side bound compact mode cap outcome visits leaves setup_s walk_s").split()


def require(cond, detail):
    if not cond:
        raise ValueError(detail)


def other(case):
    return CASES[1-CASES.index(case)]


def objective(case, col):
    # Independently reduce the published QAP, including the solver's symmetrization.
    a, b = np.fromfile(ROOT/"qaplib/tai60b.dat", sep=" ", dtype=np.int64)[1:].reshape(2,60,60)
    require(np.array_equal(a,a.T), "A symmetry")
    b = (b + b.T) / 2
    fixed = [44,43,1,22]
    images = [58,45,24,col] if case == "a24" else [45,58,24,col]
    x = sorted(set(range(60))-set(fixed))
    y = sorted(set(range(60))-set(images))
    c = 2*a[np.ix_(x,fixed)] @ b[np.ix_(y,images)].T
    shift = np.sum(a[np.ix_(fixed,fixed)]*b[np.ix_(images,images)])
    require(np.array_equal(c, c.astype(np.int64)) and int(shift) == shift, "fractional objective")
    return a[np.ix_(x,x)], b[np.ix_(y,y)], c.astype(np.int64), int(shift)


def lap(a):
    return int(a[linear_sum_assignment(a)].sum())


def validate(src, col, path):
    """Compute both zero-visit bounds without reusing the outer duals."""
    with path.open("rb") as f:
        m, offset, scale, _, shift, cutoff = struct.unpack("<3q3d", f.read(48))
        f.seek(0)
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    require((m,scale,cutoff) == (M,256,608215054.05), path)
    a, b, c, s = objective(src,col)
    ta, tb, tc, ts = objective(other(src),col)
    require(np.array_equal(a,ta) and np.array_equal(b,tb), "non-twin objectives")
    material = np.fromfile(path, offset=48, count=3*M*M, dtype="<f8").reshape(3,M,M)
    require(shift == s and np.array_equal(material,np.stack([a,b,c])), path)
    matrix = np.memmap(path, mode="r", offset=48+24*M*M, dtype="<i8", shape=(N,N))
    even = np.arange(M)
    keep = [even[even != i] for i in even]
    outer = np.empty((M,M), dtype=np.int64)
    for i in range(M):
        for j in range(M):
            r = 1 + i*M+j
            block = matrix[r,1:].reshape(M,M)[np.ix_(keep[i],keep[j])]
            outer[i,j] = matrix[0,r]+matrix[r,0]+matrix[r,r]+lap(block)
    def bound(w, delta):
        ticks = int(matrix[0,0])+lap(w)
        return offset+delta+(ticks+scale-1)//scale
    own = bound(outer,0)
    twin = bound(outer+scale*(tc-c),ts-s)
    return digest, own, twin


def original(case, col):
    with ZipFile(OLD) as z:
        t = z.read(f"leaves/{case}/{col}/rc").decode().split()
    return dict(zip(t[::2], t[1::2], strict=True))


def trial(work, binary, step, case, col):
    source = work/case/str(col)/f"{step}.bin"
    target = work/other(case)/str(col)/"100.bin"
    digest, own, twin = validate(case,col,source)
    limit = 200000 if step in (100,250) else 5000000
    lines = subprocess.check_output([binary,source,target,str(limit)],text=True).splitlines()
    require(len(lines) == 4, source)
    for line in lines:
        row = dict(zip(FIELDS,[case,str(col),str(step),*line.split(",")],strict=True))
        require(int(row["bound"]) == (own if row["side"] == "own" else twin), row)
        yield {**row, "sha256": digest}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("binary", type=Path)
    p.add_argument("--steps", type=int, nargs="+", default=[100,250,500,750,0])
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args()
    out = csv.DictWriter(sys.stdout, [*FIELDS,"sha256"],lineterminator="\n")
    out.writeheader()
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for step in a.steps:
            pairs = [(case,col) for case in CASES for col in (31,48)]
            if step == 0:
                pairs = [("a24",31)]
            tasks = [(a.work.resolve(),a.binary.resolve(),step,*pair) for pair in pairs]
            for rows in pool.map(lambda job: list(trial(*job)),tasks):
                out.writerows(rows)
                sys.stdout.flush()


if __name__ == "__main__":
    main()
