#!/usr/bin/env python3
"""Run one chunk (up to --wall-limit s) of a checkpointed parallel.py solve.

Exits with code 0 when the solve completes (writes final log to --log),
code 10 when checkpointed and ready to resume on the next call,
and non-zero on error.
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PAR_PY = os.path.join(ROOT, "bench", "parallel.py")
ENV = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dat")
    ap.add_argument("--ub", required=True)
    ap.add_argument("--params", required=True)
    ap.add_argument("--ckpt-dir", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--depth", type=int, default=0)
    ap.add_argument("--wall-limit", type=int, default=420)
    ap.add_argument("--extra", default="")
    args = ap.parse_args()

    os.makedirs(args.ckpt_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
    ckpt = os.path.join(args.ckpt_dir, "ckpt.state")
    warm = os.path.join(args.ckpt_dir, "warm")
    os.makedirs(warm, exist_ok=True)

    cmd = [
        sys.executable, PAR_PY, args.dat,
        "--jobs", str(args.jobs),
        "--depth", str(args.depth),
        "--ub", str(args.ub),
        "--params", os.path.abspath(args.params),
        "--checkpoint", ckpt,
        "--checkpoint-every", "180",
        "--wall-limit", str(args.wall_limit),
        "--warm-dir", warm,
    ]
    if args.extra:
        cmd += ["--extra", args.extra]
    if os.path.exists(ckpt) and any(ln.startswith("node ") for ln in open(ckpt)):
        cmd += ["--resume", ckpt]
        print(f"Resuming from {ckpt}...", flush=True)
    else:
        print(f"Starting fresh solve -> {ckpt}...", flush=True)

    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=ENV)
    out = r.stdout + r.stderr
    mode = "a" if os.path.exists(args.log) else "w"
    with open(args.log, mode) as f:
        f.write(out)

    # Print tail summary lines
    for ln in out.splitlines()[-15:]:
        print(ln, flush=True)

    if r.returncode == 3:
        print("CHUNK_CHECKPOINTED", flush=True)
        sys.exit(10)
    if r.returncode != 0:
        sys.exit(r.returncode)
    print("SOLVE_COMPLETE", flush=True)
    sys.exit(0)


if __name__ == "__main__":
    main()
