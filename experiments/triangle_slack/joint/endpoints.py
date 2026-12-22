"""Check the different branch rules against the same recent CP snapshots."""
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import verify


def main(binary, data):
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow("key m mode rep status value nodes leaves cpu".split())
    for rec in csv.DictReader((data / "meta.csv").open()):
        key = rec["key"]
        path = data / (key + ".bin")
        if sha256(path.read_bytes()).hexdigest() != rec["certificate_sha256"]:
            raise ValueError("Mismatched input")
        with path.open("rb") as f:
            raw = subprocess.check_output([binary, "100000", "3", "10", "-", "2", "0",
                                           "0", "2", "3", "4", "5", "6", "7"], stdin=f)
        rows = iter(csv.reader(raw.decode().splitlines()))
        outcomes = set()
        for rep, row, col, status, val, visits, leaves, cpu, perm in rows:
            _, mode = next(rows)
            if mode == "0" and [status, val, visits, leaves] != [
                    rec[k] for k in ("baseline", "value", "visits", "leaves")]:
                raise ValueError("Production traversal mismatch")
            if status != "limit":
                outcomes.add((status, val))
                if rec["reference"] and val != rec["reference"]:
                    raise ValueError("Incorrect reference result")
            if status == "solved":
                prefix, fix = rec["fixes"].rsplit(",", 1)
                verify(dict(instance=rec["instance"], parent=prefix), fix, perm, int(val), -1, -1)
            out.writerow([key, rec["m"], mode, rep, status, val, visits, leaves, cpu])
        if len(outcomes) > 1:
            raise ValueError("Inconsistent completed searches")
        sys.stdout.flush()


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
