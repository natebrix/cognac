"""Read-only comparison of post-CP, frozen and live tai60b archives.
Run from the repository root with the data at 8ff72fc6 or later.
The archived frozen.txt reports hits by depth, not individual pre-probe scores.
"""
import gzip
import json
from pathlib import Path
from collections import Counter

RUNS = Path("infra/phase1/runs")


def require(test, message):
    if not test:
        raise ValueError(message)


def load(folder):
    result, children = {}, Counter()
    with gzip.open(folder/"nodes.txt.gz", "rt") as trace:
        for x in map(str.split, trace):
            p = () if x[2]=="-" else tuple(x[2].split(","))
            require(p not in result and len(p)==int(x[1]),"bad fixing history")
            result[p]=x
            if p:
                children[p[:-1]]+=1
    require(() in result and children.keys() <= result.keys(),"missing parent")
    for p, x in result.items():
        require(children[p] == (int(x[10]) if x[7]=="B" else 0),"bad child count")
    status=json.loads((folder/"status.json").read_text())
    inc=json.loads((folder/"incumbent.json").read_text())
    n,*d=map(int,Path("qaplib/tai60b.dat").read_text().split())
    p = inc["perm"]
    require(sorted(p)==list(range(n)), "permutation")
    obj=sum(d[i*n+j]*d[n*n+p[i]*n+p[j]] for i in range(n) for j in range(n))
    require(obj==inc["obj"]==status["incumbent"]==608215054,"wrong objective")
    require(status["status"]=="finished" and len(result)==status["nodes"],"incomplete")
    print(folder.name, f"{obj:,}; {len(result)} nodes; {status['cpu_s']/3600:.3f} CPU h")
    solution={f"{i}:{v}" for i,v in enumerate(p)}
    w=max((path for path in result if solution.issuperset(path)), key=len)
    def post(path):
        return sum(float(result[path[:i]][11]) for i in range(1,len(path)+1))
    print(f"  Post-root CPU seconds on longest chain {max(map(post,result)):.2f}, solution path {post(w):.2f}")
    return result


old=load(RUNS/"tai60b-rc")
new=load(RUNS/"tai60b-frozen")
require(old.keys()==new.keys(), "trees differ")
changes=Counter((old[p][7],new[p][7]) for p in old)
require(set(changes)=={("D","D"),("C","C"),("B","B"),("C","D")},"unexpected outcome")
def gain(p):
    return float(old[p][11])-float(new[p][11])

hits={p for p in old if old[p][7]!=new[p][7]}
for p in old:
    diff={i for i in range(11) if old[p][i]!=new[p][i]}
    require(diff==({4,5,7} if p in hits else set()), "unexpected non-time field change")
for pair,n in sorted(changes.items()):
    paths=[p for p in old if (old[p][7],new[p][7])==pair]
    print(" -> ".join(pair), f"{n:4d} nodes, historical difference {sum(map(gain,paths)):,.2f} CPU s")
print(f"Share on switched nodes {sum(map(gain,hits))/sum(map(gain,old)):.2%}")
print(f"Range per switched node {min(map(gain,hits)):.2f} to {max(map(gain,hits)):.2f} CPU s")
# Lower envelope over all ways of assigning the reported lost proofs to hit nodes at that depth.
rows=[line.split() for line in (RUNS/"tai60b-frozen/frozen.txt").read_text().splitlines()
      if line and line.split()[0].isdigit()]
depths = {int(x[0]) for x in rows}
require(len(rows) == len(depths), "duplicate probe depth")
require({len(p) for p in old if p and old[p][7] != "D"} == depths, "missing probe depth")
mins = []
candidates = []
for t in rows:
    depth,probes,proofs=map(int,t[:3])
    skipped,lost=map(int,t[6:8])
    at=[p for p in hits if len(p)==depth]
    require(len(at)==proofs and lost<=proofs,"hit count")
    mins.extend(sorted(map(gain,at))[:lost])
    # Diagnostic only. A retry can replace the old first bound, so do not treat individual identities as known.
    eligible=[p for p in old if len(p)==depth and old[p][7]!="D"]
    proxy=[p for p in eligible if float(old[p][6])-float(old[p][4]) > 0.0005*abs(float(old[p][6]))]
    matched=hits.intersection(proxy)
    require((len(eligible),len(proxy),len(matched))==(probes,skipped,lost),"proxy tally differs")
    candidates.extend(matched)
for i,k in ((1,"probes"),(2,"proofs"),(4,"probe seconds"),(6,"would skip"),(7,"lost"),(8,"skipped probe seconds")):
    print(k, round(sum(float(t[i]) for t in rows),6))
print(f"Any matching set of lost hits accounts for at least {sum(mins):,.2f} CPU s of observed difference.")
print(f"Old first-bound proxy matches all depth counts. Its proposed hits account for {sum(map(gain,candidates)):,.2f} CPU s.")
print("Historical timing differences include solver and machine effects. No numerical certificates replayed.")

# The live report aggregates hits by CP step. A successful direct search and
# a later staged search can leave the same integer target in the node log.
live_dir = RUNS / "tai60b-live"
live = load(live_dir)
require(live.keys() == new.keys(), "live histories differ")
changed = 0
for path, x in live.items():
    y = new[path]
    require(x[:5] == y[:5] and x[6:11] == y[6:11], f"live trace mismatch at {path}")
    if x[5] != y[5]:
        require(x[7] == "C" and float(x[5]) == 608215055, "unexpected live bound change")
        changed += 1
print(f"Matched {len(live)} histories, {changed} changed final bounds")
for fate in ("D", "C", "B"):
    group = [p for p in live if live[p][7] == fate]
    a, b = (sum(float(tree[p][11]) for p in group)/3600 for tree in (new, live))
    print(f"{len(group)} {fate} nodes, {a:.2f} -> {b:.2f} CPU h")

def cut_phase(folder):
    table = (folder / "results.txt").read_text().split("Cut phase by level:")[1]
    rows = table.strip().split("\n\n")[0].splitlines()[1:]
    return {int(d): float(cpu) for d, _, _, cpu in map(str.split, rows)}

a, b = map(cut_phase, (RUNS / "tai60b-frozen", live_dir))
require(a.keys() == b.keys(), "cut levels differ")
for depths in (a.keys(), range(4, 9)):
    hours = [sum(t[i] for i in depths)/3600 for t in (a, b)]
    print(f"CP depths {min(depths)}-{max(depths)}, {hours[0]:.2f} -> {hours[1]:.2f} CPU h")

steps = (live_dir / "live.txt").read_text().splitlines()[3:]
probes = [s.split() for s in steps]
require([s[0] for s in probes] == ["100", "250", "500", "750", "1000", "total"], "step list")
for _, attempts, cutoff, exact, misses, visits, cpu, failed in probes:
    require(int(attempts) == int(cutoff) + int(exact) + int(misses), "probe counts")
    require(int(visits) <= int(attempts)*200000 and float(failed) <= float(cpu), "probe costs")
for column in range(1, 8):
    require(abs(sum(float(s[column]) for s in probes[:-1]) - float(probes[-1][column])) < 0.000005,
            "live totals disagree")
_, attempts, cutoff, exact, misses, visits, cpu, failed = probes[-1]
print(f"{attempts} attempts, {cutoff} cutoffs, {exact} exact, {misses} misses")
print(f"Live tests used {float(cpu):,.2f} CPU s including {float(failed):,.2f} on misses")

first = [p for p in live if len(p) == 1 and live[p][7] == "B"]
print(f"{len(first)} branching nodes at depth one, {sum(len(p)==2 for p in live)} grandchildren")
for p in sorted(first):
    hours = sum(float(x[11]) for q, x in live.items() if q[:1] == p)/3600
    print(f"  {p[0]} with {live[p][10]} children, {hours:.2f} CPU h including descendants")
