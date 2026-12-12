"""Exercise the two internal CutProjector classes on identical inputs."""
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
LATEST = HERE.parents[1] / "latest"


def main():
    with tempfile.TemporaryDirectory(prefix="projectors-") as tmp:
        work = Path(tmp).resolve()
        source = work / "latest/dnncut.C"
        source.parent.mkdir()
        old = (LATEST / "dnncut.C").read_text()
        source.write_text(old)
        subprocess.run(["git", "apply", "--no-index", "--ignore-space-change", HERE / "projection.patch"],
                       cwd=work, check=True)
        # Both classes live in the anonymous namespace with the same Region
        # and Cut definitions. Exclude the public entry points that need BLAS.
        new = source.read_text()
        end = "\n}  // namespace"
        cls = new[new.index("class CutProjector"):new.index(end)]
        (work / "projectors.h").write_text(old[:old.index(end)] + cls.replace("CutProjector", "Candidate") + end + "\n")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=gnu++17", "-O3", "-march=native",
                        "-ffp-contract=off", "-I", LATEST, "-I", work, HERE / "check_projection.C",
                        "-o", work / "check"], cwd=work, check=True)
        subprocess.run([work / "check"], check=True)


if __name__ == "__main__":
    main()
