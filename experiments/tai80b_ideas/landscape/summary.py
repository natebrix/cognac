#!/usr/bin/env python3
"""Tables from land's outputs.

  summary.py NAME WORKDIR ROOTGAP_PCT [OUTDIR]

Merges the exhaustive Hamming <= 4 minima (NAME.fmin, NAME.pmin) with the constrained tabu
searches (NAME.tfmin, NAME.tpmin). All costs are upper bounds on the constrained optima.
"""
import sys, os, re
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import load, cost

name, W, gap = sys.argv[1], sys.argv[2], float(sys.argv[3])
out = sys.argv[4] if len(sys.argv) > 4 else None
n, A, B = load(name)
p = np.loadtxt(f"{W}/{name}.ref", dtype=int)
cl = np.loadtxt(f"{W}/{name}.cl", dtype=int)
K = cl.max() + 1
ref = cost(A, B, p)
fcl = cl[np.argsort(p)]
sizes = np.bincount(cl)
print(f"== {name}: n={n}, reference {ref}, {K} clusters of sizes {sizes.tolist()}, root gap {gap}% = {gap / 100 * ref:,.0f}")

# thresholds: the instance's own root gap, then tai80b's 16.5M, 5M, 1M, 0.2M as percentages
T80 = 818415043
labels = ["own root gap", "2.01% (16.5M on tai80b)", "0.61% (5M)", "0.122% (1M)", "0.024% (0.2M)"]
thr = [gap / 100 * ref] + [x / T80 * ref for x in (16.454e6, 5e6, 1e6, 0.2e6)]

# enumeration
log = open(f"{W}/{name}.enum.log").read()
print("\nExhaustive enumeration around the reference (within-cluster 2-swap descent for each signature):")
hdr = re.search(r"thresholds.*", log).group(0)
print("  " + hdr)
for m in re.finditer(r"ENUM d=(\d) total (\d+) minexcess (-?\d+) within: (.*)", log):
    print(f"  Hamming {m.group(1)}: {int(m.group(2)):>9,} signatures, smallest excess {int(m.group(3)):>10,} ({100 * int(m.group(3)) / ref:.3f}%), within: {m.group(4)}")

# per-decision excess
f = np.loadtxt(f"{W}/{name}.fmin", dtype=np.int64)
import glob
fperms = sorted(glob.glob(f"{W}/{name}*.fperm"))  # a run resumed under another prefix leaves two files
have_tabu = bool(fperms)
if have_tabu:
    t = np.full((n, K), np.iinfo(np.int64).max, dtype=np.int64)
    nrow = 0
    for fn in fperms:
        for l in open(fn):
            r = l.split()
            if len(r) != 3 + n:
                continue
            a, k, c = int(r[0]), int(r[1]), int(r[2])
            if nrow % 20 == 0:  # independent rescoring, and the constraint
                q = np.array(r[3:], dtype=int)
                assert cost(A, B, q) == c and cl[np.where(q == a)[0][0]] == k
            nrow += 1
            t[a, k] = min(t[a, k], c)
    assert (t[np.arange(n)[:, None] * 0 + np.arange(K)[None, :] != fcl[:, None]] < np.iinfo(np.int64).max).all(), "tabu table incomplete"
    f2 = f.copy(); f2[f2 < 0] = np.iinfo(np.int64).max
    both = np.minimum(f2, t)
    for a in range(n):
        both[a, fcl[a]] = ref
    better = int(((t < f2) & (both != ref)).sum())
    worse = int(((t > f2) & (t < np.iinfo(np.int64).max)).sum())
    print(f"\nPer-decision (facility a forced into cluster k): {n * (K - 1)} decisions; the tabu search beat the Hamming<=4 enumeration on {better}, lost on {worse}")
else:
    both = f
# permutations saved by the censuses (within 0.5% / 0.25%) tighten the small entries
extra = []
for fn in (f"{W}/{name}.census", f"{W}/{name}.ilsbest"):
    if os.path.exists(fn):
        for l in open(fn):
            r = l.split()
            if len(r) == 2 + n:
                extra.append((int(r[0]), np.array(r[2:], dtype=int)))
ntight = 0
for i, (c, q) in enumerate(extra):
    if i % 50 == 0:
        assert cost(A, B, q) == c
    qcl = cl[np.argsort(q)]          # cluster of each facility in q
    for a in np.where(qcl != fcl)[0]:
        if c < both[a, qcl[a]]:
            both[a, qcl[a]] = c; ntight += 1
if extra:
    print(f"  {len(extra)} census permutations within 0.5% tightened {ntight} entries")
ex = both - ref
mask = np.ones_like(ex, dtype=bool)
for a in range(n):
    mask[a, fcl[a]] = False
e = ex[mask]
assert (e > 0).all(), "something beats the reference"
print(f"  smallest excess {e.min():,} ({100 * e.min() / ref:.3f}%), median {int(np.median(e)):,}, largest {e.max():,}")
for lab, x in zip(labels, thr):
    print(f"  excess <= {lab:<26} {int((e <= x).sum()):>4} of {len(e)}   ({100 * (e <= x).mean():.0f}%)")
nfac = [(int(((ex <= x) & mask).any(axis=1).sum())) for x in thr]
print(f"  facilities with at least one alternative cluster within: " + ", ".join(f"{l.split(' ')[0]}: {c}" for l, c in zip(labels, nfac)))
if out:
    with open(f"{out}/{name}_excess_by_facility_cluster.csv", "w") as g:
        g.write("facility,reference_cluster," + ",".join(f"cluster{k}" for k in range(K)) + "\n")
        for a in range(n):
            g.write(f"{a},{fcl[a]}," + ",".join(str(int(ex[a, k])) for k in range(K)) + "\n")

# pairs
pm = np.loadtxt(f"{W}/{name}.pmin", dtype=np.int64)
pe = pm[:, 4].astype(np.int64)
pe[pe < 0] = np.iinfo(np.int64).max
if os.path.exists(f"{W}/{name}.tpmin"):
    rows = [l.split() for l in open(f"{W}/{name}.tpmin")]
    tp = np.array([int(r[4]) for r in rows], dtype=np.int64)
    # independent rescoring of the tabu permutations
    for r in rows[:5]:
        q = np.array(r[5:], dtype=int)
        assert cost(A, B, q) == int(r[4])
    pe = np.minimum(pe, tp)
for c, q in extra:
    qcl = cl[np.argsort(q)]
    for t in range(len(pm)):
        x, y = int(pm[t, 0]), int(pm[t, 1])
        if (qcl[x] == qcl[y]) != (fcl[x] == fcl[y]) and c < pe[t]:
            pe[t] = c
pe = pe - ref
same = pm[:, 3] == 1
print(f"\nThe 100 heaviest flow pairs (B[a,b]+B[b,a]), status flipped: {int(same.sum())} are together in the reference (forced apart), {int((~same).sum())} apart (forced together)")
for lab, x in zip(labels, thr):
    print(f"  excess <= {lab:<26} together->apart {int((pe[same] <= x).sum()):>3} of {int(same.sum())}, apart->together {int((pe[~same] <= x).sum()):>3} of {int((~same).sum())}")
print(f"  smallest excess: split a pair {pe[same].min() if same.any() else None:,}, join a pair {pe[~same].min() if (~same).any() else None:,}; medians {int(np.median(pe[same])) if same.any() else 0:,} / {int(np.median(pe[~same])) if (~same).any() else 0:,}")
if out:
    with open(f"{out}/{name}_excess_top_pairs.csv", "w") as g:
        g.write("a,b,flow,together_in_reference,excess_when_flipped\n")
        for r, x in zip(pm, pe):
            g.write(f"{r[0]},{r[1]},{r[2]},{r[3]},{int(x)}\n")

# censuses
pcts = [0.05, 0.1, 0.25, 0.5, 1.0, 2.0]
for cf, what in ((f"{W}/{name}.censusrows", "signatures visited by the constrained tabu searches (polished within clusters)"),
                 (f"{W}/{name}.ilsrows", "signatures of the random walk within 1% and of the ILS runs from random permutations (within-cluster descent only)")):
    if not os.path.exists(cf):
        continue
    c = np.loadtxt(cf, dtype=np.int64)
    cex, ham = c[:, 0] - ref, c[:, 1]
    print(f"\nCensus: {what}: {len(c):,} recorded")
    print("  within      signatures   Hamming from the reference min / median / max   Hamming >= 20   >= 40")
    for x in pcts + [gap]:
        m = (cex <= x / 100 * ref) & (ham > 0)
        lab = f"{x:>6}%" if x != gap else "root gap"
        if m.any():
            print(f"  {lab:>8}  {int(m.sum()):>10,}   {ham[m].min():>3} / {int(np.median(ham[m])):>3} / {ham[m].max():>3}   {int((m & (ham >= 20)).sum()):>26,}   {int((m & (ham >= 40)).sum()):>6,}")
        else:
            print(f"  {lab:>8}  {0:>10}")
    assert cex[ham > 0].min() > 0
    k = np.argsort(cex + (ham == 0) * 10 ** 12)[:5]
    print("  five nearest: " + ", ".join(f"{int(cex[i]):,} (Hamming {int(ham[i])})" for i in k))
for lf in (f"{W}/{name}.ils.log",):
    if os.path.exists(lf):
        for l in open(lf):
            if l.startswith("ILS global") or "IMPROVED" in l:
                print("  " + l.rstrip())
cl_ = f"{W}/{name}.compose.log"
if os.path.exists(cl_):
    print("\nSignatures made of k disjoint single swaps, each swap within G on its own (importance sampling; an estimate of a lower bound):")
    for l in open(cl_):
        if l.startswith("COMPOSE G"):
            print("  " + l.rstrip())
        elif l.startswith("k=") and "exact" not in l:
            t = l.split()
            print(f"      {t[0]:<5} Hamming {t[2]:>2}: {float(t[t.index('estimate') + 1]):.3g} +- {float(t[t.index('se') + 1]):.2g}   (within G: {t[t.index('within-G') + 1]} of {t[t.index('samples') + 1]} samples)")
        elif "exact count" in l:
            print("      " + l.rstrip() + " (check of the k=2 estimate)")
        elif l.startswith("COMPOSE total"):
            print("    total " + l.split("estimate")[1].strip().replace(" se ", " +- "))
tl = f"{W}/{name}.tabu.log"
if os.path.exists(tl):
    for l in open(tl):
        if l.startswith("GLOBAL") or "IMPROVED" in l or "nothing below" in l or "threshold" in l:
            print("  " + l.rstrip())
