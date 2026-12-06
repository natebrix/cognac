"""What stopping a phase earlier does to the node's children, the same node in two runs (the bound lab's arms).

  python3 -I within.py            every pair below: per branched node, its phase and what lies under it
  python3 -I within.py --summary  the pairs pooled by how much earlier the phase stopped

Each pair is one subtree searched twice from the same root, the arms differing in how a phase stops (and in
the keys named). For a node that ran a phase and branched in both (B/B), with the same children: the phase's
iterations and the gap it left (0.1% of the cutoff) in each, and the DNN iterations of everything under it
(first solves and phases of all its descendants). A node whose phase fathomed in one arm only is listed
apart: a lost fathom. The cross-section (sko42_tree.py children) says a child under a parent that left a
larger gap costs more; these pairs say how much of that is the phase and how much the node."""
import collections, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracelib as T

H = os.path.dirname(os.path.abspath(__file__))
BL = os.path.join(H, "..", "bound_lab")

# (instance, study/runs, arm A, arm B, what differs: B's phases stop earlier or at another rule)
PAIRS = [
    ("nug30", "nug30_phase/runs", "z030", "g2", "cut.giveup 100:5,300:2 from depth 2 in B (and dnn.gu_zone 0); else the same"),
    ("nug30", "nug30_phase/runs", "z030", "g1", "cut.giveup 100:5,300:2 at every depth in B"),
    ("sko49", "wil50_policy/runs", "s188_hoe", "s188_hoe2", "handover 27:0:16 against 27:0:5 (less patient)"),
    ("sko49", "wil50_policy/runs", "s188_base", "s188_hoe2", "stall rule against handover 27:0:5 and early entry"),
    ("sko49", "wil50_policy/runs", "s232_base", "s232_hoe2w", "stall rule against handover 27:0:5, early entry, wc=1.4"),
    ("sko49", "wil50_policy/runs", "s232_wc14", "s232_hoe2w", "stall rule against handover 27:0:5 and early entry, both wc=1.4"),
    ("wil50", "wil50_policy/runs", "a220_hoe", "a220_hoe2", "handover 32:0:250 against 32:0:25 (less patient)"),
    ("wil50", "wil50_policy/runs", "a220_base", "a220_hoe2", "stall rule against handover 32:0:25 and early entry"),
    ("wil50", "wil50_policy/runs", "b83_base", "b83_hoe2", "stall rule against handover 32:0:25 and early entry"),
    ("tho40", "tho40_search/runs", "w18_zall", "w18_zallhg", "stall rule against handover 20:2:3 and dnn.gu_zone 0"),
    ("tho40", "tho40_search/runs", "w18_zallhg", "w18_zallhge", "early entry added in B"),
    ("tho40", "tho40_search/runs", "w38_zall", "w38_zallhg", "stall rule against handover 20:2:3 and dnn.gu_zone 0"),
    ("tho40", "tho40_search/runs", "w30_zallhge", "w30_zallhw", "handover 20:2:3 against 20:0:0.22:1.5:100:3:1.25 with wc=2.88"),
]

def load(study, arm):
    p = os.path.join(BL, study, arm, "dnn.txt")
    if not os.path.exists(p):
        return None
    D = T.dnn(p)
    by = {e["key"]: e for e in D}
    under = {}
    for e in D:
        tot, nk = 0, 0
        for f in D:
            if f["depth"] > e["depth"] and e["key"] <= f["key"]:
                tot += f["iters"] + f["cit"]
                if f["depth"] == e["depth"] + 1:
                    nk += 1
        under[e["key"]] = (tot, nk)
    return by, under

def rows():
    out = []
    for inst, study, a, b, what in PAIRS:
        A = load(study, a); B = load(study, b)
        if not A or not B:
            continue
        (ba, ua), (bb, ub) = A, B
        u = 0.001 * abs(next(iter(ba.values()))["cutoff"])
        for k, e in ba.items():
            f = bb.get(k)
            if not f or not e["cut"] or not f["cut"]:
                continue
            if e["fate"] == "B" and f["fate"] == "B":
                if ua[k][1] != ub[k][1] or ua[k][1] == 0:
                    continue
                kind = "BB"
            elif e["fate"] != f["fate"] and "D" not in (e["fate"], f["fate"]):
                kind = "CB" if e["fate"] == "C" else "BC"
            else:
                continue
            out.append(dict(inst=inst, pair="%s/%s" % (a, b), what=what, depth=e["depth"], kind=kind,
                            itA=e["cit"], itB=f["cit"], leftA=max(e["left"], 0) / u, leftB=max(f["left"], 0) / u,
                            underA=ua[k][0], underB=ub[k][0], kids=max(ua[k][1], ub[k][1])))
    return out

def main(summary):
    R = rows()
    if not summary:
        cur = None
        for r in R:
            if r["pair"] != cur:
                cur = r["pair"]
                print("\n%s %s: %s" % (r["inst"], cur, r["what"]))
                print("  depth kind | phase it A, B | gap left A, B | iterations under it A, B (B/A) | children")
            print("  d%d %s | %5d %5d | %5.2f %5.2f | %7d %7d (%.2f) | %d" % (
                r["depth"], r["kind"], r["itA"], r["itB"], r["leftA"], r["leftB"], r["underA"], r["underB"],
                r["underB"] / max(r["underA"], 1), r["kids"]))
        print()
    # pooled: B/B nodes whose phase stopped earlier in B by at least 100 iterations
    print("Branched in both, the phase at least 100 iterations shorter in one arm: the arm with the shorter phase")
    print("against the longer, pooled by the extra gap it left (0.1% of the cutoff)")
    print()
    print("| extra gap left | nodes | phase it saved (sum) | iterations under them, longer phase | shorter phase | ratio | instances |")
    print("|---|---|---|---|---|---|---|")
    bb = []
    for r in R:
        if r["kind"] != "BB" or abs(r["itA"] - r["itB"]) < 100:
            continue
        if r["itB"] < r["itA"]:
            bb.append((r["leftB"] - r["leftA"], r["itA"] - r["itB"], r["underA"], r["underB"], r["inst"]))
        else:
            bb.append((r["leftA"] - r["leftB"], r["itB"] - r["itA"], r["underB"], r["underA"], r["inst"]))
    for lo, hi in ((-9, 0.1), (0.1, 0.3), (0.3, 0.6), (0.6, 1.2), (1.2, 99)):
        s = [x for x in bb if lo <= x[0] < hi]
        if not s:
            continue
        print("| %s | %d | %d | %d | %d | %.2f | %s |" % (
            "< 0.1" if lo < 0 else ("%.1f-%.1f" % (lo, hi) if hi < 99 else "> %.1f" % lo), len(s), sum(x[1] for x in s),
            sum(x[2] for x in s), sum(x[3] for x in s), sum(x[3] for x in s) / max(1, sum(x[2] for x in s)),
            ", ".join("%s %d" % (k, v) for k, v in sorted(collections.Counter(x[4] for x in s).items()))))
    # the cross-section's prediction for the same nodes: children's cost scales as c(d, gap left)
    from sko42_tree import Tree
    t = Tree()
    print()
    print("The cross-section (sko42's per-child subtree CPU by the gap a branched node's phase left, depth for depth)")
    print("against the same nodes: lambda = the measured change under the shorter phases / the change it predicts")
    for name, keep in (("all", lambda r: True), ("without nug30", lambda r: r["inst"] != "nug30"),
                       ("sko49 only", lambda r: r["inst"] == "sko49")):
        meas = pred = base = 0.0
        n = 0
        for r in R:
            if r["kind"] != "BB" or abs(r["itA"] - r["itB"]) < 100 or not keep(r):
                continue
            (gs, gl, us, ul) = (r["leftB"], r["leftA"], r["underB"], r["underA"]) if r["itB"] < r["itA"] else (r["leftA"], r["leftB"], r["underA"], r["underB"])
            meas += us - ul
            pred += ul * (t.c(r["depth"], gs) / t.c(r["depth"], gl) - 1)
            base += ul
            n += 1
        print("  %s: %d nodes, predicted %+.0f%%, measured %+.0f%%, lambda %.2f" % (
            name, n, 100 * pred / base, 100 * meas / base, meas / pred if pred else float("nan")))
    print()
    lost = [r for r in R if r["kind"] in ("CB", "BC")]
    print("Fathomed in one arm only (C/B): %d nodes" % len(lost))
    for r in lost:
        c_it, b_it = (r["itA"], r["itB"]) if r["kind"] == "CB" else (r["itB"], r["itA"])
        c_under, b_under = (r["underA"], r["underB"]) if r["kind"] == "CB" else (r["underB"], r["underA"])
        if summary and r["inst"] == "nug30":
            continue
        print("  %s %s d%d: fathomed after %d phase it; the other arm's phase stopped at %d, %.2f short, and %d iterations"
              " went under it (%d children, %.0f a child)" % (r["inst"], r["pair"], r["depth"], c_it, b_it,
              r["leftA"] if r["kind"] == "BC" else r["leftB"], b_under, r["kids"], b_under / max(r["kids"], 1)))
    nl = [r for r in lost if r["inst"] == "nug30"]
    if summary and nl:
        it_c = [r["itA"] if r["kind"] == "CB" else r["itB"] for r in nl]
        und = [(r["underB"] if r["kind"] == "CB" else r["underA"]) / max(r["kids"], 1) for r in nl]
        print("  nug30 (z030 against g1, g2): %d, fathomed after %d phase iterations at the median, the branched copy's"
              " children %.0f iterations each at the median" % (len(nl), sorted(it_c)[len(it_c) // 2], sorted(und)[len(und) // 2]))

if __name__ == "__main__":
    main("--summary" in sys.argv)
