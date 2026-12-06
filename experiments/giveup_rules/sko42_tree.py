"""sko42-261120b, the complete sko42 solve (539 CPU h) under the give-up settings sko49's recipe has
(dnn.giveup 300, dnn.giveup_warm 100, dnn.gu_zone 0, cut.handover 27:0:5, wc=1.4): its DNN trace and node trace
joined into one tree, for the scripts here.

  python3 -I sko42_tree.py            where the DNN CPU goes, by depth and by how each node ended
  python3 -I sko42_tree.py children   what a branched node's children cost, by the gap its phase left

Gaps are in units of 0.1% of the cutoff (15.81 on sko42, 23.39 on sko49)."""
import collections, os, statistics as S, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracelib as T

H = os.path.dirname(os.path.abspath(__file__))
RUN = os.path.join(H, "..", "..", "infra", "phase1", "runs", "sko42-261120b")
GBINS = [-1, 0.3, 0.6, 1.0, 1.5, 2.5, 4.0, 6.0, 10.0]

class Tree:
    def __init__(self, run=RUN):
        self.D = T.dnn(os.path.join(run, "dnn.txt.gz"))
        self.N = T.nodes(os.path.join(run, "nodes.txt.gz"))
        self.dk = {e["key"]: e for e in self.D}
        self.nk = {x["key"]: x for x in self.N}
        self.kids = collections.defaultdict(list)
        for x in self.N:
            if x["depth"] > 0:
                self.kids[frozenset(x["order"][:-1])].append(x)
        self.sub = {}
        for x in sorted(self.N, key=lambda x: -x["depth"]):
            self.sub[x["key"]] = x["cpu"] + sum(self.sub[k["key"]] for k in self.kids.get(x["key"], []))
        self.unit = 0.001 * abs(self.D[0]["cutoff"])
        self.total = sum(x["cpu"] for x in self.N)
        # phase CPU per iteration by depth (deeper levels pooled)
        it, cp = collections.Counter(), collections.Counter()
        for e in self.D:
            if e["cut"]:
                it[min(e["depth"], 7)] += e["cit"]; cp[min(e["depth"], 7)] += e["ccpu"]
        self.ms = {d: cp[d] / it[d] for d in it}
        self._childcost()

    def ms_at(self, d):
        return self.ms[min(max(d, min(self.ms)), 7)]

    def _childcost(self):
        """per-child subtree CPU of branched nodes, by depth (6 and deeper pooled) and the gap the phase left"""
        rows = collections.defaultdict(list)
        self.kids_mean = {}
        kc = collections.defaultdict(list)
        for e in self.D:
            if e["fate"] != "B" or e["depth"] < 2:
                continue
            ch = self.kids.get(e["key"], [])
            if not ch:
                continue
            d = min(e["depth"], 6)
            rows[d].append((e["left"] / self.unit, sum(self.sub[k["key"]] for k in ch) / len(ch)))
            kc[d].append(len(ch))
        self.kids_mean = {d: S.mean(v) for d, v in kc.items()}
        self.cc = {}
        for d, r in rows.items():
            pts = []
            for a, b in zip(GBINS, GBINS[1:]):
                s = [x for x in r if a <= x[0] < b]
                if len(s) >= 3:
                    pts.append((S.mean(x[0] for x in s), S.mean(x[1] for x in s)))
            self.cc[d] = pts

    def c(self, d, g):
        """per-child subtree CPU (s) under a branched node at depth d whose phase left gap g (cross-section)"""
        pts = self.cc[min(max(d, 2), 6)]
        if g <= pts[0][0]:
            return pts[0][1]
        for (g0, c0), (g1, c1) in zip(pts, pts[1:]):
            if g <= g1:
                return c0 + (c1 - c0) * (g - g0) / (g1 - g0)
        g0, c0 = pts[-2]; g1, c1 = pts[-1]
        return c1 + (c1 - c0) * (g - g1) / (g1 - g0)

def where(t):
    print("sko42-261120b: %d DNN nodes, node-trace CPU %.1f h (DNN first solves and phases %.1f h)" % (
        len(t.D), t.total / 3600, sum(e["cpu"] + e["ccpu"] for e in t.D) / 3600))
    print()
    print("| depth | nodes | D | C | B | B: first solve h | B: phase h | C: first solve h | C: phase h | D h | B share of the depth's CPU | B phase it (median) | B gap after the first solve, after the phase (median, 0.1%) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    tot = collections.Counter()
    for d in range(1, 10):
        s = [e for e in t.D if (e["depth"] == d if d < 9 else e["depth"] >= 9)]
        if not s:
            continue
        n = collections.Counter(e["fate"] for e in s)
        h = lambda f, k: sum(e[k] for e in s if e["fate"] == f) / 3600
        b = [e for e in s if e["fate"] == "B"]
        allh = sum(e["cpu"] + e["ccpu"] for e in s) / 3600
        for k, v in (("Bf", h("B", "cpu")), ("Bp", h("B", "ccpu")), ("Cf", h("C", "cpu")), ("Cp", h("C", "ccpu")), ("D", h("D", "cpu"))):
            tot[k] += v
        print("| %s | %d | %d | %d | %d | %.1f | %.1f | %.1f | %.1f | %.1f | %.0f%% | %s | %s |" % (
            d if d < 9 else "9+", len(s), n["D"], n["C"], n["B"], h("B", "cpu"), h("B", "ccpu"), h("C", "cpu"), h("C", "ccpu"),
            h("D", "cpu"), 100 * (h("B", "cpu") + h("B", "ccpu")) / allh,
            "%.0f" % S.median(e["cit"] for e in b) if b else "-",
            "%.2f, %.2f" % (S.median(e["short"] for e in b) / t.unit, S.median(e["left"] for e in b) / t.unit) if b else "-"))
    all_ = sum(tot.values())
    print("| all | | | | | %.1f (%.0f%%) | %.1f (%.0f%%) | %.1f (%.0f%%) | %.1f (%.0f%%) | %.1f (%.0f%%) | | | |" % tuple(
        x for k in ("Bf", "Bp", "Cf", "Cp", "D") for x in (tot[k], 100 * tot[k] / all_)))
    print()
    print("CPU per DNN iteration (ms), first solve against phase, by depth:")
    for d in range(2, 9):
        s = [e for e in t.D if e["depth"] == d]
        fi = sum(e["iters"] for e in s); fc = sum(e["cpu"] for e in s)
        ci = sum(e["cit"] for e in s); cc = sum(e["ccpu"] for e in s)
        print("  depth %d: first solve %.0f, phase %.0f" % (d, 1000 * fc / fi, 1000 * cc / ci if ci else float("nan")))
    print()
    print("Phases by the gap the first solve left (0.1% of the cutoff): how many, the share that fathomed, their CPU h")
    sb = [0, 1, 2, 3, 4, 6, 99]
    print("| depth | " + " | ".join("%g-%g" % (a, b) if b < 99 else "> %g" % a for a, b in zip(sb, sb[1:])) + " |")
    print("|---|" + "---|" * (len(sb) - 1))
    for d in range(2, 8):
        cells = []
        for a, b in zip(sb, sb[1:]):
            r = [e for e in t.D if e["cut"] and (e["depth"] == d if d < 7 else e["depth"] >= 7) and a <= e["short"] / t.unit < b]
            cells.append("%d, %.0f%%, %.1f h" % (len(r), 100 * sum(e["fate"] == "C" for e in r) / len(r), sum(e["ccpu"] for e in r) / 3600) if r else "-")
        print("| %s | %s |" % (d if d < 7 else "7+", " | ".join(cells)))
    print()
    w = [e for e in t.D if e["warm"] and e["status"] == "hopeless"]
    at110 = sum(1 for e in w if e["iters"] == 110)
    print("warm first solves that gave up: %d, at iteration 110 (the first check the rule can fire after 100): %d" % (len(w), at110))
    late = [e for e in t.D if e["warm"] and e["fate"] == "D" and e["iters"] > 110]
    print("warm first solves that fathomed after iteration 110: %d of %d fathomed" % (len(late), sum(1 for e in t.D if e["fate"] == "D")))
    for K in (50, 70, 90):
        bc = sum(e["cpu"] * max(0, e["iters"] - K) / e["iters"] for e in t.D if e["warm"] and e["fate"] in "BC") / 3600
        risk = [e for e in t.D if e["warm"] and e["fate"] == "D" and e["iters"] > K]
        print("  dnn.giveup_warm %d: B and C first-solve CPU past it %.1f h; first-solve fathoms after it (at risk) %d" % (K, bc, len(risk)))

def children(t):
    print("Per child of a branched node (B): its subtree's CPU (s) by the gap the node's phase left (0.1% of the cutoff)")
    print()
    print("| depth | gap left | B nodes | children each | per child: subtree CPU mean | median | own first solve | children fathomed by their first solve | parent's phase it (mean) | parent's phase CPU s |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for d in range(2, 8):
        s = [e for e in t.D if e["depth"] == d and e["fate"] == "B" and t.kids.get(e["key"])]
        for a, b in zip(GBINS, GBINS[1:]):
            r = [e for e in s if a <= e["left"] / t.unit < b]
            if not r:
                continue
            pc = [sum(t.sub[k["key"]] for k in t.kids[e["key"]]) / len(t.kids[e["key"]]) for e in r]
            pf = [sum(t.dk[k["key"]]["cpu"] for k in t.kids[e["key"]] if k["key"] in t.dk) / len(t.kids[e["key"]]) for e in r]
            fd = sum(1 for e in r for k in t.kids[e["key"]] if k["key"] in t.dk and t.dk[k["key"]]["fate"] == "D")
            nk = sum(len(t.kids[e["key"]]) for e in r)
            print("| %d | %s | %d | %.1f | %.1f | %.1f | %.1f | %.3f | %.0f | %.0f |" % (
                d, "%.1f-%.1f" % (max(a, 0), b) if a >= 0 else "< %.1f" % b, len(r), nk / len(r), S.mean(pc), S.median(pc), S.mean(pf), fd / nk,
                S.mean(e["cit"] for e in r), S.mean(e["ccpu"] for e in r)))

if __name__ == "__main__":
    t = Tree()
    if len(sys.argv) > 1 and sys.argv[1] == "children":
        children(t)
    else:
        where(t)
