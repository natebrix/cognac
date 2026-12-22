"""Verify the replay hashes, reduced QAP orientation and sampled pointwise inequalities."""
from collections import Counter
import csv
import hashlib
from pathlib import Path
import struct
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def check(folder):
    rng = np.random.default_rng(20261214)
    statuses = Counter()
    checked = references = 0
    with (HERE / "meta.csv").open() as f:
        for row in csv.DictReader(f):
            path = folder / (row["key"] + ".bin")
            with path.open("rb") as fp:
                m, offset, scale, _, shift, _ = struct.unpack("<3q3d", fp.read(48))
                fp.seek(0)
                if hashlib.file_digest(fp, "sha256").hexdigest() != row["certificate_sha256"]:
                    raise ValueError(f"Certificate mismatch at {path}")
            statuses[row["baseline"]] += 1
            name = row["instance"]
            data = np.fromfile(ROOT / f"qaplib/{name}.dat", sep=" ", dtype=np.int64)
            n = int(data[0])
            a, b = data[1:].reshape(2, n, n)
            assigned = dict(tuple(map(int, t.split(":"))) for t in row["fixes"].split(","))
            x = sorted(set(range(n)) - assigned.keys())
            y = sorted(set(range(n)).difference(assigned.values()))
            local = np.fromfile(path, offset=48, count=3*m*m, dtype="<f8").reshape(3,m,m)
            size = m*m+1
            cert = np.memmap(path, mode="r", offset=48+24*m*m, dtype="<i8", shape=(size,size))
            samples = [rng.permutation(m) for _ in range(8)]
            if row["reference"]:
                _, value, *perm = map(int, (ROOT / f"QAPSOLN/{name}.sln").read_text().split())
                samples.append(np.array([y.index(perm[i]-1) for i in x]))
                references += 1
            for k, q in enumerate(samples):
                p = {**assigned, **{i:y[j] for i,j in zip(x,q)}}
                full = [p[i] for i in range(n)]
                exact = int((a*b[np.ix_(full, full)]).sum())
                reduced = shift + local[2, range(m), q].sum() + (local[0]*local[1][np.ix_(q,q)]).sum()
                indices = np.r_[0, 1 + np.arange(m)*m + q]
                ticks = int(cert[np.ix_(indices,indices)].sum())
                if (reduced != exact or offset*scale + ticks > exact*scale or
                        (k == 8 and (exact != value or value != int(row["reference"])))):
                    raise ValueError(f"Invalid completion at {path} sample {k}")
                checked += 1
    print(f"{sum(statuses.values())} digests, {checked} completions including {references} references")
    print(dict(statuses))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
