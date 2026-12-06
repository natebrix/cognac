"""Give-up rules for the cut phase, evaluated on the 8,213 phases of sko42-261120b (complete tree, no histories).

  python3 -I rules.py                 the grid of cut.giveup T:G rules (and caps), by the depth they start at
  python3 -I rules.py --lib NAME,...  impute from other phase libraries (library.py LIB; default: the
                                      handover-policy ones: sko49, wil50, tho40)
  python3 -I rules.py --check         leave-one-out check of the imputation on the library's own phases
  python3 -I rules.py --handover      the hand-over rule's variants (PHI, W, N0) and cut.giveup on top of it,
                                      played on each phase's imputed path (replay.py's rules)

The production trace has each phase's start gap, end gap, iterations and outcome, not its path. A phase's
gap at iteration T is imputed from the K library phases of the same outcome whose iteration counts are
nearest (library.py: histories every 10 iterations): gap(T) = left + (start - left) x their remaining share
of the closure at the same fraction T / iterations of the phase. The rule's outcome is averaged over the K.

cut.giveup T:G stops a phase at iteration T when its gap is still above G (the running best only rises, so
T is the only iteration it can stop at). Costs, in the run's CPU seconds:
  a phase that fathomed (C) stopped at T: a lost fathom. The node branches; its children cost
      kids(d) x c(d, gap at T), c the measured per-child subtree CPU under branched nodes (sko42_tree.py
      children); minus the phase CPU after T, which is not spent.
  a phase that did not (B) stopped at T: saves its phase CPU after T. Its children:
      [opt] cost what they cost (the within-node pairs, within.py: when the same parent's phase stops earlier
            with a larger gap, its children take the same iterations), or
      [pess] cost more by kids x (c(d, gap at T) - c(d, gap it left)): the cross-section, which also carries
            the harder nodes' own difficulty and so overstates it, or
      [mid] LAMBDA of [pess]'s extra: within.py measures lambda 0.18 on sko49's nodes, 0.32 on sko49's, wil50's
            and tho40's together, and -0.02 with nug30's (most of the pairs)."""
import math, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import library
from sko42_tree import Tree

K = 7
LAMBDA = 0.3
DEFAULT_LIB = ["sko49 handover", "wil50 handover", "tho40 handover"]   # (sko49 handover holds sko49 recipe)

class Imputer:
    def __init__(self, phases):
        self.by = collections.defaultdict(list)
        for p in phases:
            self.by[p.fate].append(p)

    def near(self, fate, cit, k=K, exclude=None):
        c = [p for p in self.by[fate] if p is not exclude]
        c.sort(key=lambda p: abs(math.log(p.cit) - math.log(cit)))
        return c[:k]

    def gaps(self, fate, cit, short, left, T, exclude=None):
        x = T / cit
        return [left + (short - left) * p.profile(x) for p in self.near(fate, cit, exclude=exclude)]

def evaluate(t, imp, pairs, dmin, dmax=99):
    """pairs: [(T, G)] in iterations and 0.1% units; returns totals in CPU h and counts"""
    r = collections.Counter()
    for e in t.D:
        if not e["cut"] or e["depth"] < dmin or e["depth"] > dmax:
            continue
        d = e["depth"]
        short, left = e["short"] / t.unit, max(e["left"], 0) / t.unit
        for T, G in pairs:
            if e["cit"] <= T:
                break
            gs = imp.gaps(e["fate"], e["cit"], short, left, T)
            stop = [g for g in gs if g > G]
            if not stop:
                continue
            w = len(stop) / len(gs)
            after = (e["cit"] - T) * t.ms_at(d)
            if e["fate"] == "C":
                kids = t.kids_mean[min(d, 6)]
                cost = sum(kids * t.c(d, g) for g in stop) / len(stop)
                r["lostC"] += w
                r["lost_cost"] += w * (cost - after)
            else:
                kids = len(t.kids.get(e["key"], [])) or t.kids_mean[min(d, 6)]
                extra = sum(max(0.0, kids * (t.c(d, g) - t.c(d, left))) for g in stop) / len(stop)
                r["stopB"] += w
                r["saveB"] += w * after
                r["extraB"] += w * extra
            break
    for k in ("lost_cost", "saveB", "extraB"):
        r[k] /= 3600
    return r

class Path:
    """an imputed phase history: this phase's start and end, a library phase's shape"""
    def __init__(self, e, unit, p):
        self.short, self.left, self.cit, self.fate = e["short"] / unit, max(e["left"], 0) / unit, e["cit"], e["fate"]
        span = self.short - self.left
        self.h = [(it, self.left + span * p.profile(it / self.cit)) for it in range(10, self.cit + 1, 10)]

    def gap(self, t):
        g = self.short
        for it, x in self.h:
            if it > t:
                break
            g = x
        return g

def evaluate_rule(t, imp, rule, base, dmin):
    """a stop rule played on each phase's K imputed paths against the recorded rule (base) on the same path, so
    the imputation's own bias cancels: a branched phase saves base stop - rule stop; a fathomed one is lost
    when the rule stops it and the base rule does not. Costs as evaluate(); CPU h."""
    r = collections.Counter()
    for e in t.D:
        if not e["cut"] or e["depth"] < dmin or e["cit"] < 50:
            continue
        d = e["depth"]; m = 42 - d
        near = imp.near(e["fate"], e["cit"])
        for p in near:
            ph = Path(e, t.unit, p)
            tb = base(ph, m); tb = e["cit"] if tb is None else min(tb, e["cit"])
            tr = rule(ph, m); tr = e["cit"] if tr is None else min(tr, e["cit"])
            if tr >= tb:
                continue
            w = 1.0 / len(near)
            after = (tb - tr) * t.ms_at(d)
            g = ph.gap(tr)
            if e["fate"] == "C":
                if tb < e["cit"]:
                    continue
                r["lostC"] += w
                r["lost_cost"] += w * (t.kids_mean[min(d, 6)] * t.c(d, g) - after)
            else:
                kids = len(t.kids.get(e["key"], [])) or t.kids_mean[min(d, 6)]
                r["stopB"] += w
                r["saveB"] += w * after
                r["extraB"] += w * max(0.0, kids * (t.c(d, g) - t.c(d, ph.gap(tb))))
    for k in ("lost_cost", "saveB", "extraB"):
        r[k] /= 3600
    return r

def handover_grid(t, imp):
    from replay import handover, giveup
    total = t.total / 3600
    base = handover(27, 0, 5)
    print("sko42-261120b: %.1f CPU h; each rule against the recorded hand-over rule 27:0:5 on the same imputed paths" % total)
    print()
    print("| rule | from depth | B phases stopped sooner | B phase CPU saved h | fathoms lost | their net cost h | net [opt] h | % of the run | net [mid] h | % | net [pess] h | % |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    rules = [("handover 27:0:5, PHI %.1f" % phi, handover(27, 0, 5, phi)) for phi in (2.0, 2.5, 4.0)]
    rules.append(("handover 27:0:5, W 100", handover(27, 0, 5, 1.5, 100)))
    for n0 in (18, 15, 10, 5):
        rules.append(("handover %d:0:5" % n0, handover(n0, 0, 5)))
    rules.append(("handover 27:0:1", handover(27, 0, 1)))
    for T, G in ((300, 0.5), (400, 0.5), (500, 0.3), (500, 0.5)):
        rules.append(("cut.giveup %d:%.2g + handover" % (T, G), giveup([(T, G)], base)))
    rules.append(("handover PHI 2.5 + cut.giveup 500:0.3", giveup([(500, 0.3)], handover(27, 0, 5, 2.5))))
    rules.append(("handover 10:0:5 + cut.giveup 500:0.3", giveup([(500, 0.3)], handover(10, 0, 5))))
    for name, rule in rules:
        for dmin in (3, 4, 5):
            r = evaluate_rule(t, imp, rule, base, dmin)
            opt = r["saveB"] - r["lost_cost"]
            mid = opt - LAMBDA * r["extraB"]
            pess = opt - r["extraB"]
            print("| %s | %d | %.0f | %.1f | %.1f | %.1f | %+.1f | %+.1f%% | %+.1f | %+.1f%% | %+.1f | %+.1f%% |" % (
                name, dmin, r["stopB"], r["saveB"], r["lostC"], r["lost_cost"], opt, 100 * opt / total, mid, 100 * mid / total,
                pess, 100 * pess / total))

def grid(t, imp):
    total = t.total / 3600
    phase_h = sum(e["ccpu"] for e in t.D) / 3600
    print("sko42-261120b: %.1f CPU h, of which cut phases %.1f h; %d phases fathomed, %d did not" % (
        total, phase_h, sum(1 for e in t.D if e["fate"] == "C"), sum(1 for e in t.D if e["fate"] == "B")))
    print("gaps in 0.1%% of the cutoff (sko42 %.2f units, sko49 23.39); K = %d library phases per imputation" % (t.unit, K))
    print()
    print("| rule | from depth | B phases stopped | B phase CPU saved h | fathoms lost | their net cost h | net [opt] h | % of the run | net [mid] h | % | net [pess] h | % |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    rules = []
    for T in (200, 300, 400, 600):
        rules.append(("cap %d (cut.giveup %d:0)" % (T, T), [(T, 0.0)]))
    for T in (150, 200, 300, 400, 500):
        for G in (0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0):
            rules.append(("cut.giveup %d:%.2g" % (T, G), [(T, G)]))
    rules.append(("cut.giveup 200:2,300:1", [(200, 2.0), (300, 1.0)]))
    rules.append(("cut.giveup 200:1.5,400:0.75", [(200, 1.5), (400, 0.75)]))
    rules.append(("cut.giveup 300:1,500:0.5", [(300, 1.0), (500, 0.5)]))
    for name, pairs in rules:
        for dmin in (3, 4):
            r = evaluate(t, imp, pairs, dmin)
            opt = r["saveB"] - r["lost_cost"]
            mid = opt - LAMBDA * r["extraB"]
            pess = opt - r["extraB"]
            print("| %s | %d | %.0f | %.1f | %.0f | %.1f | %+.1f | %+.1f%% | %+.1f | %+.1f%% | %+.1f | %+.1f%% |" % (
                name, dmin, r["stopB"], r["saveB"], r["lostC"], r["lost_cost"], opt, 100 * opt / total, mid, 100 * mid / total,
                pess, 100 * pess / total))

def check(phases):
    """leave-one-out: impute each library phase's gap at T from the others, against its recorded gap"""
    imp = Imputer(phases)
    print("leave-one-out imputation of the gap at T on the library's phases (0.1% units): median |error|, and how often")
    print("the imputed and the recorded gap fall on the same side of G")
    for T in (200, 300, 400):
        for G in (0.5, 1.0, 2.0):
            err, same, n = [], 0, 0
            for p in phases:
                if p.cit <= T:
                    continue
                gs = imp.gaps(p.fate, p.cit, p.short, p.left, T, exclude=p)
                true = p.gap(T)
                err.append(abs(sum(gs) / len(gs) - true))
                same += sum(1 for g in gs if (g > G) == (true > G)) / len(gs)
                n += 1
            err.sort()
            print("  T %d G %.1f: %d phases, median |error| %.2f, same side %.0f%%" % (T, G, n, err[len(err) // 2] if err else float("nan"), 100 * same / max(n, 1)))

if __name__ == "__main__":
    names = DEFAULT_LIB
    if "--lib" in sys.argv:
        names = sys.argv[sys.argv.index("--lib") + 1].split(",")
    phases = library.load(names)
    print("library: %s: %d phases (%d fathomed)" % (", ".join(names), len(phases), sum(1 for p in phases if p.fate == "C")))
    if "--check" in sys.argv:
        check(phases)
        sys.exit(0)
    if "--handover" in sys.argv:
        handover_grid(Tree(), Imputer(phases))
    else:
        grid(Tree(), Imputer(phases))
