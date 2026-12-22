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
        current = (LATEST / "dnncut.C").read_text()
        source.write_text(current)
        # Always compare the historical projector with the optimized one,
        # whether or not the checkout already contains the optimization.
        apply = ["git", "apply", "--no-index", "--ignore-space-change"]
        patch = HERE / "projection.patch"
        if subprocess.run([*apply, "--check", patch], cwd=work, stderr=subprocess.DEVNULL).returncode:
            subprocess.run([*apply, "--reverse", patch], cwd=work, check=True)
            old, new = source.read_text(), current
        else:
            subprocess.run([*apply, patch], cwd=work, check=True)
            old, new = current, source.read_text()
        # Both classes live in the anonymous namespace with the same Region
        # and Cut definitions. Exclude the public entry points that need BLAS.
        end = "\n}  // namespace"
        cls = new[new.index("class CutProjector"):new.index(end)]
        (work / "projectors.h").write_text(old[:old.index(end)] + cls.replace("CutProjector", "Candidate") + end + "\n")
        subprocess.run([os.environ.get("CXX", "c++"), "-std=gnu++17", "-O3", "-march=native",
                        "-ffp-contract=off", "-I", LATEST, "-I", work, HERE / "check_projection.C",
                        "-o", work / "check"], cwd=work, check=True)
        subprocess.run([work / "check"], check=True)


if __name__ == "__main__":
    main()
