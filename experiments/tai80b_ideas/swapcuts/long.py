"""Does a priced gain persist with more iterations? One node, one transposition, several mu.

usage: long.py N FIXES SIDE A B CP MU[,MU...]   (mu 0 is the unpriced node)
Prints the certified best at every 250 cut-phase iterations for each mu.
"""
import sys
import numpy as np
from swap import *

n = int(sys.argv[1])
fixes = [tuple(map(int, x.split(":"))) for x in sys.argv[2].split(",")]
side, a, b, cp = (int(x) for x in sys.argv[3:7])
P = Probe(n)
ref = None
for mu in map(float, sys.argv[7].split(",")):
    data = priced(P, side, [transposition(n, a, b)], [mu]) if mu > 0 else None
    r = P.solve(fixes, 60, cp, data=data, moments=False)
    h = {k: v for k, v in r["hist"].items() if k % 250 == 0}
    h[r["cut_iters"]] = r["best"]
    if ref is None:
        ref = h
    print(f"tai{n}b {sys.argv[2]} side {side} ({a} {b}) mu {mu:g}: " +
          "  ".join(f"{k}: {(P.cutoff-v)/1e6:.3f}M below cutoff" + (f" ({(v-ref[k])/1e6:+.3f}M)" if k in ref and mu > 0 else "")
                    for k, v in sorted(h.items())) + (" FATHOMED" if r["fathomed"] else ""), flush=True)
P.close()
