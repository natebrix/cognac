#!/usr/bin/env python3
"""Build and run the paired sko42t / sko49t grid-QAP frontier study (sko_grid_lab.C).

Tests 8 screening arms on identical certified CP exit states across 5 real
frontier branching nodes from sko42-rc-scale-auto and sko49:
  1. s42_bparent (m=34, d=8, line c27): the missing-branch parent of 28:27
  2. s42_d5_c13  (m=37, d=5, line c13): partial-exclusion parent (auto left 7/37)
  3. s42_d5_r36  (m=37, d=5, line r36): partial-exclusion parent (auto left 10/37)
  4. s42_d5_wide (m=37, d=5, line r7):  wider-shortfall (~40-45) parent
  5. sko49_c35   (m=43, d=6, line c42): sko49 warm-study partial-exclusion node
"""

import os
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def build_binary(build_dir):
    header = (ROOT / "latest/rcbound.h").read_text()
    assert "private:" in header
    patched = header.replace("private:", "public: // scratch access for ChildGL2 lab\n", 1)
    (build_dir / "rcbound.h").write_text(patched)
    (build_dir / "rcbound.C").write_text((ROOT / "latest/rcbound.C").read_text())
    objs = [
        str(ROOT / "latest" / f"{name}.o")
        for name in (
            "qap",
            "assign",
            "mat",
            "linalg",
            "util",
            "settings",
            "dnn",
            "dnncut",
            "amx_gemm",
            "symeig",
        )
    ]
    bin_path = build_dir / "sko_grid_lab"
    cmd = [
        "g++",
        "-O3",
        "-march=native",
        "-ffp-contract=off",
        "-std=gnu++17",
        "-DHAVE_DNN",
        "-I",
        str(build_dir),
        "-I",
        str(ROOT / "latest"),
        str(HERE / "sko_grid_lab.C"),
        *objs,
        "-o",
        str(bin_path),
        "-lm",
        "-l:liblapack.so.3",
        "-l:libblas.so.3",
    ]
    subprocess.run(cmd, check=True)
    return bin_path


def main():
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
    )
    cases = [
        (
            "s42_bparent",
            ROOT / "qaplib/sko42t.dat",
            "6:7",
            "1",
            "15810.05",
            "450",
            "49",
            "22:0,12:35,5:6,40:41,7:13,39:20,2:5,24:34",
            "c27",
        ),
        (
            "s42_d5_c13",
            ROOT / "qaplib/sko42t.dat",
            "6:7",
            "1",
            "15810.05",
            "450",
            "49",
            "22:0,26:35,5:20,40:41,7:6",
            "c13",
        ),
        (
            "s42_d5_r36",
            ROOT / "qaplib/sko42t.dat",
            "6:7",
            "1",
            "15810.05",
            "450",
            "49",
            "22:0,12:35,24:6,33:41,40:5",
            "r36",
        ),
        (
            "s42_d5_wide",
            ROOT / "qaplib/sko42t.dat",
            "6:7",
            "1",
            "15810.05",
            "350",
            "49",
            "22:0,12:35,5:6,40:41,24:13",
            "r7",
        ),
        (
            "sko49_c35",
            ROOT / "qaplib/sko49t.dat",
            "7:7",
            "1",
            "23384.05",
            "400",
            "72",
            "45:0,27:1,40:23,43:48,9:26,46:35",
            "c42",
        ),
        (
            "sko49_c7",
            ROOT / "qaplib/sko49t.dat",
            "7:7",
            "1",
            "23384.05",
            "350",
            "72",
            "45:0,27:1,40:23,43:48,9:26,46:7",
            "c6",
        ),
    ]
    import sys
    only = set(sys.argv[1:])
    with tempfile.TemporaryDirectory() as tmp:
        bin_path = build_binary(Path(tmp))
        if not only:
            print("=== Paired sko42t / sko49t Grid-QAP Frontier Screening Study ===", flush=True)
        for args in cases:
            if only and args[0] not in only:
                continue
            cmd = [str(bin_path), args[0], str(args[1]), *args[2:]]
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, check=True)
            for ln in proc.stdout.splitlines():
                if ln.startswith(("NODE ", "  ARM ")):
                    print(ln, flush=True)


if __name__ == "__main__":
    main()
