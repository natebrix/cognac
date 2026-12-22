"""Recheck a completed intermediate target with the two QAP sides exchanged."""

import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np

from residual import prepare


def reorder(buf, k, swap_sides=True):
    # Flip the bipartite graph in the dense, pre-GL data. This changes the
    # search order and may change both sets of Hungarian dual potentials.
    head, flow, dist, entries, const, linear = buf.splitlines()
    m, offset, _, _ = map(int, head.split())
    if swap_sides:
        flow, dist = dist, flow
        idx = np.r_[0, 1 + np.arange(m * m).reshape(m, m).T.ravel()]
    else:
        # Reverse both local index sets while preserving which side branches.
        flow = b" ".join(flow.split()[::-1])
        dist = b" ".join(dist.split()[::-1])
        idx = np.r_[0, np.arange(m * m, 0, -1)]
    matrix = np.fromstring(entries, sep=" ", dtype=np.int64).reshape(len(idx), len(idx))
    cost = np.fromstring(linear, sep=" ", dtype=np.int64).reshape(m, m)

    def line(a):
        return " ".join(map(str, a.ravel())).encode()

    return (
        b"\n".join(
            [
                f"{m} {offset} {k} 0".encode(),
                flow,
                dist,
                line(matrix[np.ix_(idx, idx)]),
                const,
                line(cost.T if swap_sides else cost[::-1, ::-1]),
            ]
        )
        + b"\n"
    )


def check(binary, data, row, case=None):
    buf, *_ = prepare(data, row["case"], row["fix"], False, False, case)
    k = int(row["completed"].split()[-1])
    try:
        raw = subprocess.check_output([binary], input=reorder(buf, k), timeout=60)
    except subprocess.TimeoutExpired:
        print(row["case"], row["fix"], "transpose timed out, reversing both index sets")
        raw = subprocess.check_output(
            [binary], input=reorder(buf, k, False), timeout=60
        )
    out = json.loads(raw)
    assert out["bound"] == int(row["bound"]) and out["leaves"] == int(row["leaves"])
    print(row["case"], row["fix"], out, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("binary", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("staged", type=Path)
    args = p.parse_args()
    with args.staged.open() as f:
        for row in csv.DictReader(f):
            if row["completed"]:
                check(args.binary.resolve(), args.data, row)
