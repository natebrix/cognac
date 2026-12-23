"""Build the forced-row variant from the current solver in an isolated directory."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LATEST = HERE.parents[2] / "latest"


def build(work):
    for path in LATEST.iterdir():
        if path.name == "makefile" or path.suffix in (".C", ".c", ".h"):
            shutil.copy2(path, work / path.name)

    branch = work / "branch.C"
    text = branch.read_text()
    dispatch = "  switch (bp->how) {"
    if text.count(dispatch) != 1:
        raise SystemExit("Review the forced-row hook. The branching dispatch changed.")
    forced = (HERE / "branch_order.inc").read_text()
    branch.write_text(text.replace(dispatch, forced + dispatch))
    subprocess.run(["make", *sys.argv[1:]], cwd=work, check=True)
    shutil.copy2(work / "bnbdrv", HERE / "bnbdrv_exp")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        build(Path(tmp))
