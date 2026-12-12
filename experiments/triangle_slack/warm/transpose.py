"""Recheck a completed intermediate target with the two QAP sides exchanged."""

import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np

from residual import prepare


def check(binary, data, row):
    # Flip the bipartite graph in the dense, pre-GL data. This changes the
    # search order and may change both sets of Hungarian dual potentials.
    buf, _, m, _, _, _, _, _ = prepare(data, row["case"], row["fix"], False, False)
    head, flow, dist, entries, const, linear = buf.splitlines()
    _, offset, _, _ = map(int, head.split())
    k = int(row["completed"].split()[-1])
    idx = np.r_[0, 1 + np.arange(m * m).reshape(m, m).T.ravel()]
    matrix = np.fromstring(entries, sep=" ", dtype=np.int64).reshape(len(idx), len(idx))
    cost = np.fromstring(linear, sep=" ", dtype=np.int64).reshape(m, m)

    def line(a):
        return " ".join(map(str, a.ravel())).encode()

    transposed = (
        b"\n".join(
            [
                f"{m} {offset} {k} 0".encode(),
                dist,
                flow,
                line(matrix[np.ix_(idx, idx)]),
                const,
                line(cost.T),
            ]
        )
        + b"\n"
    )
    out = json.loads(subprocess.check_output([binary], input=transposed, timeout=60))
    assert out["bound"] == int(row["bound"]) and out["leaves"] == int(row["leaves"])
    print(row["case"], row["fix"], out)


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
