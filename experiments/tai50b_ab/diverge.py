"""python3 -I experiments/tai50b_ab/diverge.py A/nodes.txt.gz B/nodes.txt.gz

Where two traces of the same problem branch differently: for every node both arms bounded and branched, the
line each chose; the topmost nodes where the lines differ, and the subtree CPU and nodes under each in its own arm."""
import gzip, sys, collections
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "estimator_replay"))
import replay

def lines(path):
    out = {}
    for l in gzip.open(path, "rt"):
        f = l.split()
        if f[:1] != ["node"] or len(f) < 12: continue
        key = "" if f[2] == "-" else f[2]
        out[key] = (f[7], f[9])          # outcome, line
    return out

A, B = sys.argv[1], sys.argv[2]
TA = replay.Tree(replay.load_trace(A)); TB = replay.Tree(replay.load_trace(B))
LA, LB = lines(A), lines(B)
keysA = {k: i for k, i in TA.id.items()}; keysB = {k: i for k, i in TB.id.items()}
common = set(keysA) & set(keysB)
same = diff = 0
div = []                                  # topmost nodes branched in both with different lines
def parent(k): return k.rsplit(",", 1)[0] if "," in k else ("" if k else None)
for k in common:
    ia, ib = keysA[k], keysB[k]
    if not (TA.branched[ia] and TB.branched[ib]): continue
    if LA[k][1] == LB[k][1]: same += 1; continue
    diff += 1
    # topmost: no ancestor also diverges
    p, top = parent(k), True
    while p is not None:
        if p in common and TA.branched[keysA[p]] and TB.branched[keysB[p]] and LA[p][1] != LB[p][1]: top = False; break
        p = parent(p)
    if top: div.append(k)
print(f"A {A.split('/')[-2]}: {TA.N[TA.root]} nodes, {TA.C[TA.root]:.0f} CPU s; B {B.split('/')[-2]}: {TB.N[TB.root]} nodes, {TB.C[TB.root]:.0f} CPU s")
print(f"nodes branched in both: {same + diff}, same line {same}, different line {diff}; topmost divergences {len(div)}")
dC = sum(TB.C[keysB[k]] - TA.C[keysA[k]] for k in div); dN = sum(TB.N[keysB[k]] - TA.N[keysA[k]] for k in div)
print(f"under the topmost divergences: B - A = {dC:+.0f} CPU s, {dN:+d} nodes (whole runs: {TB.C[TB.root]-TA.C[TA.root]:+.0f} s, {TB.N[TB.root]-TA.N[TA.root]:+d})")
byd = collections.defaultdict(lambda: [0, 0.0, 0, 0])
rows = []
for k in div:
    ia, ib = keysA[k], keysB[k]; d = TA.depth[ia]
    c = TB.C[ib] - TA.C[ia]
    byd[d][0] += 1; byd[d][1] += c; byd[d][2] += (c > 0); byd[d][3] += (c < 0)
    rows.append((c, k, d, LA[k][1], LB[k][1], TA.C[ia], TB.C[ib], TA.N[ia], TB.N[ib], TA.cutoff[ia] - TA.qpb[ia], TA.cutoff[ia]))
print("by depth of the divergence: depth, count, B - A CPU s, B worse, B better")
for d in sorted(byd): print(f"  {d}: {byd[d][0]}, {byd[d][1]:+.0f}, {byd[d][2]}, {byd[d][3]}")
rows.sort()
print("largest gains for B (CPU s): key, depth, line A -> B, subtree CPU A / B, nodes A / B, QPB gap / cutoff")
for r in rows[:5]: print(f"  {r[1]}  d{r[2]}  {r[3]} -> {r[4]}  {r[5]:.0f} / {r[6]:.0f}  {r[7]} / {r[8]}  {r[9]/abs(r[10]):.3f}")
print("largest losses for B:")
for r in rows[::-1][:8]: print(f"  {r[1]}  d{r[2]}  {r[3]} -> {r[4]}  {r[5]:.0f} / {r[6]:.0f}  {r[7]} / {r[8]}  {r[9]/abs(r[10]):.3f}")
wins = sum(1 for r in rows if r[0] < 0); losses = sum(1 for r in rows if r[0] > 0)
print(f"B better at {wins} divergences, worse at {losses}; gains {sum(r[0] for r in rows if r[0] < 0):.0f} s, losses {sum(r[0] for r in rows if r[0] > 0):+.0f} s")
