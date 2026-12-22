"""[1] and [1d] only: triangles and hypermetric rows on a region file's moments at a stored Y.

  python3 -I hyper_regions.py NAME WARM_DIR_OR_Y REGIONS [STARTS]
"""
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coarse  # noqa: E402
from analyze import region_moments, triangle_violation, hypermetric  # noqa: E402

name, state, regions = sys.argv[1:4]
starts = int(sys.argv[4]) if len(sys.argv) > 4 else 150
A, B, p, opt = coarse.instance(name)
n = len(A)
tok = Path(state)
if tok.is_dir():
    tok = coarse.root_token(tok)
Y, _ = coarse.read_token(tok, y_only=True)
T4 = np.ascontiguousarray(Y[1:, 1:]).reshape(n, n, n, n)
rng = np.random.default_rng(1)
regs = [list(map(int, l.split())) for l in Path(regions).read_text().splitlines() if l.strip() and l[0] != "#"]
by, neg, worst, cnt, used = {}, 0, 0.0, 0, 0
for S in regs:
    if len(S) in (0, n):
        continue
    used += 1
    z, M = region_moments(T4, n, S)
    v, c = triangle_violation(z, M)
    worst = max(worst, v); cnt += c
    best = hypermetric(z, M, rng, starts=starts)
    neg += any(v[0] < -0.01 for sz, v in best.items() if sz >= 4)
    for sz, v in best.items():
        by[sz] = min(by.get(sz, 0.0), v[0])
print(f"{name}: {used} regions; triangles: largest violation {worst:.2e}, above 1e-3: {cnt}")
print("hypermetric, most negative by support: " + "  ".join(f"{sz}: {by[sz]:.4f}" for sz in sorted(by)))
print(f"most negative over supports >= 4: {min([v for s, v in by.items() if s >= 4], default=0):.4f};  "
      f"regions with a row of support >= 4 below -0.01: {neg} of {used}")
