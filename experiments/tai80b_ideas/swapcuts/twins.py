"""Near-twin locations and facilities (pure data, no solve), and the exact interchange test.

For a transposition (r s) of locations the cut's coefficient is D - D^(r s), nonzero only in
rows/columns r, s: its size is the row difference sum_j |D[r,j] - D[s,j]|. The exact test:
node r:a, child s:b is dominated when f(pi) - f(pi o (r s)) = 2 sum_j (D[r,j]-D[s,j])
(F[a,pi j]-F[b,pi j]) > 0 for EVERY completion: a minimal scalar product, no relaxation.
"""
import sys
import numpy as np
from qaplib import read, sym

for name in sys.argv[1:]:
    D, F, opt = read(name)
    D, F = sym(D), sym(F)
    n = len(D)
    R = np.abs(D[:, None, :] - D[None, :, :]).sum(2) / D.sum(1).mean()
    np.fill_diagonal(R, np.inf)
    S = np.abs(F[:, None, :] - F[None, :, :]).sum(2) / F.sum(1).mean()
    np.fill_diagonal(S, np.inf)
    print(f"{name}: locations with a partner within 2% / 5% of the mean row sum: "
          f"{int((R.min(1) < .02).sum())} / {int((R.min(1) < .05).sum())} of {n}; "
          f"facilities: {int((S.min(1) < .02).sum())} / {int((S.min(1) < .05).sum())}")
    print("  location partners per location within 5%: median", int(np.median((R < .05).sum(1))),
          "max", int((R < .05).sum(1).max()))
    # exact dominance at depth 1 on the row with the most children pruned (sample rows)
    count = total = 0
    rows = range(n) if n <= 40 else [6]
    for r in rows:
        for a in range(n):
            for s in range(n):
                if s == r:
                    continue
                d = np.sort(np.delete(D[r] - D[s], [r, s]))
                for b in range(n):
                    if b == a:
                        continue
                    phi = np.sort(np.delete(F[a] - F[b], [a, b]))[::-1]
                    total += 1
                    count += 2 * (d * phi).sum() > 0
    print(f"  exact interchange dominance at depth 1 (rows {list(rows) if n > 40 else 'all'}): "
          f"{count} of {total} (node, child) pairs eliminated")
    if name == "tai80b":
        o = np.argsort(R[6])[:8]
        print("  location 6 (depth-1 row): closest partners", [(int(s), round(float(R[6, s]), 4), int(D[6, s])) for s in o])
    if name == "tai35b":
        print("  pair (18, 19): relative row difference", round(float(R[18, 19]), 4), "distance", int(D[18, 19]))
