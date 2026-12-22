"""Build a private copy of the production kernel with one experimental dispatch."""
from pathlib import Path
import argparse
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def replace(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"Check kernel insertion point {old}")
    return src.replace(old, new)


def build(out, sanitize=False):
    out = out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if out == ROOT / "latest":
        raise ValueError("Use a scratch folder")
    kernel = (ROOT / "latest/rcbound.C").read_text()
    header = (ROOT / "latest/rcbound.h").read_text()
    header = replace(header, "private:", "private:\n  friend struct Replay;")
    kernel = replace(kernel, "struct RCBound::Impl {", """static thread_local int trial_mode = 0, trial_tail = 10;
struct RCBound::Impl {
#include "joint.inc" """.rstrip())
    kernel = replace(kernel, "      cost = &next;", """      if (trial_mode) {
        // Copy out of the packed (m-1) LAP before reusing its scratch.
        remaining -= lap;
        for (int i = 0; i < m; ++i) if (i != col)
          for (int j = 0; j < m; ++j) if (j != row)
            next[i][j] = sub[i - (i > col)][j - (j > row)];
      }
      cost = &next;""")
    kernel = replace(kernel, "if (!visit(objects, cells, remaining, *cost, best, left, stats))",
                     "if (!visit_trial(objects, cells, remaining, *cost, best, left, stats, row, col))")
    (out / "rcbound.h").write_text(header)
    (out / "rcbound.C").write_text(kernel)
    flags = (["-O1", "-g", "-fsanitize=undefined,address", "-fno-sanitize-recover=all",
              "-fno-omit-frame-pointer", "-no-pie"] if sanitize else ["-O3", "-march=native"])
    for src in ("replay", "check"):
        subprocess.run(["g++", "-std=c++17", *flags, "-Wall", "-Wextra", "-I", str(out),
                        "-I", str(HERE), "-I", str(ROOT / "latest"), str(HERE / (src+".C")),
                        "-o", str(out / src)], check=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--sanitize", action="store_true")
    args = p.parse_args()
    build(args.out, args.sanitize)
