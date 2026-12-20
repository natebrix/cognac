"""Coarse QAP cut g(pi) = sum_ab B_ab Delta[c(a),c(b)] >= h for the K single-linkage clusters.

  python3 -I price.py NAME K DELTA OUTDIR [--t 0.25,0.5,1] [--exact NODE_LIMIT]

DELTA: min (smallest distance between two clusters, 0 inside), meanoff (mean distance between two
clusters, 0 inside) or mean (also the mean inside a cluster). Distances are floored to integers
(a valid, slightly weaker g) so that coarse_bb's arithmetic is exact. Writes OUTDIR/NAME.K.DELTA.bb
(input of coarse_bb) and, per t, OUTDIR/NAME.K.DELTA.t.price (input of cont). h is the heuristic
minimum unless --exact proves it.
"""
import argparse
import subprocess
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coarse  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("name"); ap.add_argument("K", type=int); ap.add_argument("delta"); ap.add_argument("out")
ap.add_argument("--t", default="0.25,0.5,1")
ap.add_argument("--exact", type=int, default=0)
ap.add_argument("--bb", default="/home/user/work/coarsecuts/bb/coarse_bb")
a = ap.parse_args()
A, B, p, opt = coarse.instance(a.name)
n = len(A)
lab, _ = coarse.clusters(A, K=a.K)
K = a.K
sizes = np.bincount(lab)
E = coarse.onehot(lab, K)
cnt = sizes[:, None]*sizes[None, :] - np.diag(sizes)
mean = np.divide(E.T @ A @ E, cnt, out=np.zeros((K, K)), where=cnt > 0)
mn = np.array([[A[np.ix_(lab == k, lab == l)].min() if k != l else 0.0 for l in range(K)] for k in range(K)])
D = np.floor({"min": mn, "meanoff": mean*(1 - np.eye(K)), "mean": mean}[a.delta])
q = np.empty(n, dtype=int); q[p] = np.arange(n)
G = coarse.kb_tensor(B, D)
rng = np.random.default_rng(3)
h, hc = coarse.local_search(G, sizes, rng, c0=lab[q], kicks=60)
for _ in range(10):
    v, c = coarse.local_search(G, sizes, rng, kicks=60)
    if v < h: h, hc = v, c
print(f"{a.name} K {K} sizes {sizes.tolist()} Delta {a.delta}: heuristic min {h:.0f}, g(optimal permutation) {coarse.coarse_value(G, lab[q]):.0f}")
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
W = (B + B.T).astype(np.int64)
stem = out / f"{a.name}.{K}.{a.delta}"
with open(f"{stem}.bb", "w") as f:
    f.write(f"{n} {K}\n" + " ".join(map(str, sizes)) + "\n")
    for r in W: f.write(" ".join(map(str, r)) + "\n")
    for r in D.astype(np.int64): f.write(" ".join(map(str, r)) + "\n")
    f.write(f"{int(round(h))}\n")
status = "heuristic"
if a.exact:
    r = subprocess.run([a.bb, f"{stem}.bb", str(a.exact)], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.stdout.startswith("EXACT"):
        hx = int(r.stdout.split()[2])
        status = "exact"
        h = float(hx)
for t in [float(x) for x in a.t.split(",")]:
    with open(f"{stem}.{t:g}.price", "w") as f:
        f.write(f"{t:g} {h:.1f} {K}\n" + " ".join(map(str, lab)) + "\n")
        for r in D: f.write(" ".join(f"{v:.0f}" for v in r) + "\n")
print(f"h = {h:.0f} ({status}); wrote {stem}.*.price")
