"""Feed two earlier 57-free production snapshots to the dense handover driver."""
import csv
import hashlib
import io
import math
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import LAB, score


def trial(command, data, rec, original, out):
    key = rec["key"]
    path = data / (key + ".bin")
    with path.open("rb") as fp:
        assert hashlib.file_digest(fp, "sha256").hexdigest() == rec["certificate_sha256"]
        fp.seek(0)
        m, offset, scale, poly, shift, cutoff = struct.unpack("<3q3d", fp.read(48))
    assert m == 57 and scale == 256 and rec["cp_iters"] == "10"
    assert offset == int(rec["offset"]) and cutoff == float(rec["cutoff"])
    assert poly == float(rec["poly"]) and original[0] == "r"
    goal = math.floor(cutoff) + 1
    fixed = [int(p.split(":")[0]) for p in rec["fixes"].split(",")]
    row = int(original[1:])
    assert row not in fixed
    index = row - sum(i < row for i in fixed)
    a, b, c = np.fromfile(path, dtype="<f8", count=3*m*m, offset=48).reshape(3, m, m)
    size = m*m + 1
    cert = np.memmap(path, dtype="<i8", mode="r", offset=48+24*m*m, shape=(size, size))
    buf = io.BytesIO()
    buf.write(f"{rec['best']} {poly} r{index}\n{m} {offset} {goal} 0\n".encode())
    np.savetxt(buf, b, "%.17g")
    np.savetxt(buf, a, "%.17g")
    np.savetxt(buf, cert, "%d")
    buf.write(f"{shift}\n".encode())
    np.savetxt(buf, c.T, "%.17g")
    setup, *calls = subprocess.check_output(command, input=buf.getvalue()).decode().splitlines()
    for call in calls:
        kind, row, col, status, value, visits, leaves, cpu, *p = call.split()
        if status == "solved":
            perm = list(map(int, p))
            prefix, fix = rec["fixes"].rsplit(",", 1)
            case = dict(instance=rec["instance"], parent=prefix)
            assert score(case, fix, perm) == int(value) < goal
            assert int(row) < 0 or perm[int(row)] == int(col)
        # Report bounds in whole objective units. The first possible
        # completed stage is 100,000 above ceil(best).
        out.writerow([key, m, goal, original, kind, row, col, status, round(float(value)), visits,
                      leaves, setup if kind=="staged" else "", cpu, ":".join(p)])
    sys.stdout.flush()


def main(binary, data, *options):
    if not __debug__:
        raise RuntimeError("Run without -O")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("key m goal original kind row col status value nodes leaves setup cpu perm".split())
    with (LAB/"tai60b/from_root/depth3.csv").open() as f:
        lines = {r["fixes"]: r["archived_line"] for r in csv.DictReader(f)}
    with (LAB/"joint/fresh/meta.csv").open() as f:
        selected = [r for r in csv.DictReader(f) if r["m"] == "57"]
    assert len(selected) == 2
    for r in selected:
        trial([binary, *options], data, r, lines[r["fixes"]], out)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]), *sys.argv[3:])
