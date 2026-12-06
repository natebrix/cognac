"""sko49-est-261204's done part (2,295 CPU h of the 65,871 estimated): where the CPU went, by depth and by how
each node ended, from its node trace (no DNN trace was kept, so first solve and phase are not apart).

  python3 -I sko49_split.py

Outcomes in the node trace: D fathomed by the DNN first solve, C by the cut phase, B branched (Q, by QPB, has
no DNN CPU of note). Gaps in 0.1% of the cutoff (23.39 units)."""
import collections, os, statistics as S, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracelib as T

H = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(H, "..", "..", "infra", "phase1", "runs", "sko49-est-261204")
GBINS = [-1, 0.3, 0.6, 1.0, 1.5, 2.5, 4.0, 6.0, 10.0]

def main():
    N = T.nodes(os.path.join(RUN, "nodes.txt.gz"))
    unit = 0.001 * abs(N[0]["cutoff"])
    tot = sum(x["cpu"] for x in N) / 3600
    print("sko49-est-261204, done part: %d nodes, %.1f CPU h" % (len(N), tot))
    print()
    print("| depth | nodes | CPU h | B nodes | B h | C nodes | C h | D nodes | D h | other h | B share | mean s a node: B, C, D |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    allc = collections.Counter(); alln = collections.Counter()
    for d in range(0, 12):
        s = [x for x in N if x["depth"] == d]
        if not s:
            continue
        n = collections.Counter(x["outcome"] for x in s)
        h = collections.Counter()
        for x in s:
            h[x["outcome"]] += x["cpu"] / 3600
        for k in h:
            allc[k] += h[k]; alln[k] += n[k]
        dh = sum(h.values())
        oth = dh - h["B"] - h["C"] - h["D"]
        mean = lambda k: "%.0f" % (3600 * h[k] / n[k]) if n[k] else "-"
        print("| %d | %d | %.1f | %d | %.1f | %d | %.1f | %d | %.1f | %.1f | %.0f%% | %s, %s, %s |" % (
            d, len(s), dh, n["B"], h["B"], n["C"], h["C"], n["D"], h["D"], oth, 100 * h["B"] / dh, mean("B"), mean("C"), mean("D")))
    print("| all | %d | %.1f | %d | %.1f (%.0f%%) | %d | %.1f (%.0f%%) | %d | %.1f (%.0f%%) | | | |" % (
        len(N), tot, alln["B"], allc["B"], 100 * allc["B"] / tot, alln["C"], allc["C"], 100 * allc["C"] / tot,
        alln["D"], allc["D"], 100 * allc["D"] / tot))
    # children of branched nodes, by the gap the node's bound left (its cut-phase best, else its DNN bound)
    kids = collections.defaultdict(list)
    for x in N:
        if x["depth"] > 0:
            kids[frozenset(x["order"][:-1])].append(x)
    print()
    print("Branched nodes whose children are all in the done part: per child, its own CPU (s), by the gap the node left")
    print()
    print("| depth | gap left | B nodes | node's own CPU s (mean) | children each | child's own CPU s (mean) | children fathomed (D or C) | by their first solve (D) |")
    print("|---|---|---|---|---|---|---|---|")
    for d in range(2, 8):
        r = []
        for x in N:
            if x["depth"] != d or x["outcome"] != "B" or not kids.get(x["key"]) or len(kids[x["key"]]) < x["kids"]:
                continue
            b = x["cut"] if x["cut"] is not None else x["dnn"]
            if b is None:
                continue
            r.append(((x["cutoff"] - b) / unit, x["cpu"], kids[x["key"]]))
        for a, b in zip(GBINS, GBINS[1:]):
            s = [y for y in r if a <= y[0] < b]
            if len(s) < 3:
                continue
            ch = [k for y in s for k in y[2]]
            print("| %d | %s | %d | %.0f | %.1f | %.1f | %.3f | %.3f |" % (
                d, "%.1f-%.1f" % (max(a, 0), b) if a >= 0 else "< %.1f" % b, len(s), S.mean(y[1] for y in s),
                len(ch) / len(s), S.mean(k["cpu"] for k in ch), sum(1 for k in ch if k["outcome"] in "DC") / len(ch),
                sum(1 for k in ch if k["outcome"] == "D") / len(ch)))

if __name__ == "__main__":
    main()
