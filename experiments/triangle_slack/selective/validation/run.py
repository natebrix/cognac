"""Reconstruct each dense handover and check every witness against the unreduced QAP."""
import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
sys.path.insert(0, str(LAB / "warm"))
from collect import ROOT, cases, rows
from residual import prepare


def score(case, fix, perm):
    prefix = case["parent"] + "," + fix
    path = ROOT / "qaplib" / (case["instance"] + ".dat")
    n, *data = map(int, path.read_text().split())
    assigned = [tuple(map(int, f.split(":"))) for f in prefix.split(",")]
    rr, cc = (sorted(set(range(n)) - set(x)) for x in zip(*assigned))
    assert sorted(perm) == list(range(len(rr)))
    assigned.extend((i, cc[j]) for i, j in zip(rr, perm))
    assert all(sorted(x) == list(range(n)) for x in zip(*assigned))
    return sum(data[i*n+j] * data[n*n+a*n+b] for i, a in assigned for j, b in assigned)


def trial(binary, data, case, fix, digest, history, out):
    key = case["tag"] + "." + fix.replace(":", "-")
    path = data / (key + ".pool.residual")
    with path.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == digest
    buf, poly, m, goal, base, opt, _, _ = prepare(data, case["tag"], fix, False, False, case)
    prefix = case["parent"] + "," + fix
    original = history[prefix][9]
    axis = "rc".index(original[0])
    placed = [int(pair.split(":")[axis]) for pair in prefix.split(",")]
    index = int(original[1:])
    assert index not in placed
    line = original[0] + str(index - sum(i < index for i in placed))
    header = f"{base} {poly} {line}\n".encode()
    setup, *calls = subprocess.check_output([binary], input=header+buf).decode().splitlines()
    for call in calls:
        kind, row, col, status, value, visits, leaves, cpu, *p = call.split()
        if status == "solved":
            perm = list(map(int, p))
            assert score(case, fix, perm) == int(value) < goal
            assert int(row) < 0 or perm[int(row)] == int(col)
        if opt is not None and int(row) < 0:
            assert status == "solved" and int(value) == opt
        out.writerow([key, m, goal, original, kind, row, col, status, value,
                      visits, leaves, setup if kind == "staged" else "", cpu, ":".join(p)])
    sys.stdout.flush()


def main():
    if not __debug__:
        raise RuntimeError("Run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("warm", type=Path)
    parser.add_argument("heldout", type=Path)
    args = parser.parse_args()
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("key m goal original kind row col status value nodes leaves setup cpu perm".split())
    manifest = (LAB / "stage_trials/dense.sha256").read_text().splitlines()
    hashes = {f: h for h, f in (line.split() for line in manifest)}
    history = {name: rows(name) for name in ("tai50b", "tai60b")}
    for name in ("warm", "heldout"):
        for case in cases(LAB / name / "cases.csv").values():
            for fix in case["children"].split(","):
                key = case["tag"] + "." + fix.replace(":", "-") + ".pool.residual"
                if key in hashes:
                    trial(args.binary.resolve(), getattr(args, name), case, fix,
                          hashes.pop(key), history[case["instance"]], out)
    assert not hashes


if __name__ == "__main__":
    main()
