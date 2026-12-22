"""CPU on immediate children of wide lines below the root. From repo root."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from group_history import read

# Actual recorded gap on the tai40b root, applied at every depth.
anchor = (637250948.05 - 636181853.6554) / 637250948.05


def report(name):
    nodes, children = read(name)
    total = sum(float(r[-1]) for r in nodes.values())
    parents = [p for p, r in nodes.items() if p and r[7] == "B"]
    def gap(p):
        r = nodes[p]
        assert r[5] != "-"
        return 1 - float(r[5]) / float(r[6])
    def width(p):
        return len(children[p])
    def row(label, paths):
        if not paths:
            return
        kids = [v for p in paths for v in children[p].values()]
        def time(outcomes):
            return sum(float(v[-1]) for v in kids if v[7] in outcomes) / 3600
        cpu = sum(float(v[-1]) for v in kids)
        print(f"{label:16s} {len(paths):3d} {len(kids):4d} "
              f"{min(map(width, paths)):2d}-{max(map(width, paths)):2d} "
              f"{100*min(map(gap, paths)):.3f}-{100*max(map(gap, paths)):.3f}% "
              f"{cpu/3600:7.3f} {100*cpu/total:5.1f}% "
              f"{time('D'):6.3f} {time('C'):6.3f} {time('B'):6.3f}",
              " ".join(f"{sum(x[7] == k for x in kids):4d}" for k in "DCB"))
    print(f"{name}   {total/3600:.3f} node CPU h   gap limit {100*anchor:.5f}%")
    print("population       par kids  width gap range      CPU h  share    D h    C h    B h    D    C    B")
    row("below root", parents)
    row("width >= 4", [p for p in parents if width(p)>=4])
    cohort = [p for p in parents if width(p)>=4 and gap(p)<=anchor]
    row("also tight", cohort)
    for axis in "rc":
        row("  axis "+axis, [p for p in cohort if nodes[p][9].startswith(axis)])
    for lo,hi in ((1,2),(3,4),(5,7),(8,59)):
        row(f"  depth {lo}-{hi}", [p for p in cohort if lo<=len(p)<=hi])
    row("  also >=13", [p for p in cohort if width(p)>=13])
    row("  also 4-12", [p for p in cohort if width(p)<13])
    row("  gap <= 0.1%", [p for p in cohort if gap(p)<=0.001])


if __name__ == "__main__":
    for n in ("tai60b-next-base", "tai60b-next-sweeps", "tai60b-frozen", "tai50b-261211-cp"):
        if n != "tai60b-next-base":
            print()
        report(n)
