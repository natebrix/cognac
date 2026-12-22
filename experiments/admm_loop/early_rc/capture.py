"""Regenerate four groups of warm tai60b children using the adaptive study's save binary.

    python3 -I experiments/admm_loop/early_rc/capture.py --save /path/to/save --out /tmp/early-cp

The archive supplies histories, not matrices. Each group gets one new cold
parent solve and an fp32 handoff to its children. A child fathomed in the
frozen first solve appears in the log but produces no CP snapshot.
"""
import argparse
from collections import defaultdict
import gzip
import hashlib
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "infra/phase1/runs/tai60b-261117/nodes.txt.gz"

# Child free count, SHA-256 prefix of the parent's ordered fixes string,
# number of siblings that branched or were fathomed by CP in the archive.
GROUPS = [(22, "985025eb8c", 5), (23, "9a021ef5d6", 7),
          (21, "81389f7e07", 2), (14, "f68a46eaab", 2)]


def selected():
    groups = defaultdict(list)
    depths = {60 - m for m, _, _ in GROUPS}
    with gzip.open(ARCHIVE, "rt") as f:
        for line in f:
            fields = line.split()
            if not fields or fields[0] != "node" or int(fields[1]) not in depths:
                continue
            if fields[6] != "608215054.0500" or fields[7] not in ("B", "C"):
                continue
            parent, child = fields[2].rsplit(",", 1)
            groups[parent].append(child)
    for m, digest, count in GROUPS:
        matches = [p for p in groups if hashlib.sha256(p.encode()).hexdigest().startswith(digest)]
        if len(matches) != 1:
            raise ValueError(f"m{m} expected one parent, got {len(matches)}")
        parent = matches[0]
        children = groups[parent]
        if len(parent.split(",")) != 59 - m or len(children) != count or len(set(children)) != count:
            raise ValueError(f"m{m} unexpected parent depth or sibling set")
        yield f"m{m}", parent, children


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--save", type=Path, required=True, help="existing binary built from adaptive/save.C")
    parser.add_argument("--out", type=Path, required=True, help="new output directory")
    args = parser.parse_args()
    save = args.save.resolve()
    if not save.is_file() or not os.access(save, os.X_OK):
        parser.error(f"cannot execute {save}")
    out = args.out.resolve()
    out.mkdir(parents=True)
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    for name, parent, children in selected():
        prefix = out / name
        prefix.with_suffix(".fixes").write_text(parent)
        cmd = [save, "tai60b", parent, ",".join(children), prefix]
        with prefix.with_suffix(".log").open("x") as log:
            subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        saved = sum((out / f"{name}.{child}.bin").is_file() for child in children)
        print(f"{name} saved {saved} of {len(children)} children", flush=True)


if __name__ == "__main__":
    main()
