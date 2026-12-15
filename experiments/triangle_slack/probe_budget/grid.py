"""Project seven sko49 children from the same warm parent and capture live probes."""
import argparse
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sko49"))
import replay

COLS = (7, 9, 15, 22, 35, 42, 43)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="existing parent c with c.nodes, c.state and warm/")
    p.add_argument("solver", type=Path, help="instrumented bnbdrv")
    args = p.parse_args()
    folder = args.folder.resolve()
    for col in COLS:
        tag = f"c{col}"
        d = folder / tag
        d.mkdir()
        os.environ["TRACE_CERT_DIR"] = str(d)
        replay.KIDS[tag] = f"46:{col}"
        replay.run(folder, tag, "auto", args.solver.resolve())


if __name__ == "__main__":
    main()
