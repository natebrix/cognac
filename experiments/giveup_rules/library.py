"""Cut phases with their running best every 10 iterations (QAP_DNN_TRACE_HIST), from the bound lab's runs.

LIB maps a name to (instance, policy, trace paths). A phase is a dict: fate (C fathomed by the phase, B not),
depth, cit (phase iterations), short and left (shortfall to the cutoff after the first solve and after the
phase, in units of 0.1% of the cutoff), and gap(t): the shortfall at phase iteration t in the same units
(the running best, as the solver's stop() sees it: max(best, first-solve bound))."""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tracelib as T

H = os.path.dirname(os.path.abspath(__file__))
BL = os.path.join(H, "..", "bound_lab")

def _runs(pattern):
    return sorted(glob.glob(os.path.join(BL, pattern, "dnn.txt")))

# The policies: "handover" = the hand-over rule (cut.handover) with early entry (dnn.giveup_warm = 100), as
# sko49's recipe; "stall" = the stall rule (cut.stall 3 x cut.iters 200), before Nov 16. "sko49 recipe" is the
# bound lab's arm hoe2w, the recipe's give-up block exactly (handover 27:0:5, early entry, wc=1.4); "sko49
# handover" adds its arms hoe (27:0:16) and hoe2 (27:0:5 without wc; s232's stopped part-way).
LIB = {
    "sko49 recipe": ("sko49", "handover", _runs("wil50_policy/runs/s*_hoe2w")),
    "sko49 handover": ("sko49", "handover", _runs("wil50_policy/runs/s*_hoe*")),
    "sko49 stall": ("sko49", "stall", _runs("wil50_policy/runs/s1*_base") + _runs("wil50_policy/runs/s2*_base") +
                    _runs("wil50_policy/runs/s1*_wc14") + _runs("wil50_policy/runs/s2*_wc14")),
    "wil50 handover": ("wil50", "handover", _runs("wil50_policy/runs/a220_hoe*") + _runs("wil50_policy/runs/b83_hoe*")),
    "wil50 stall": ("wil50", "stall", _runs("wil50_policy/runs/a220_base") + _runs("wil50_policy/runs/b83_base")),
    "tho40 handover": ("tho40", "handover", _runs("tho40_search/runs/*_zallh*")),
}

class Phase:
    def __init__(self, e, src):
        u = 0.001 * abs(e["cutoff"])
        self.src, self.depth, self.fate, self.cit = src, e["depth"], e["fate"], e["cit"]
        self.short = e["short"] / u
        self.left = max(e["left"], 0.0) / u
        self.key = e["key"]
        # (iteration, shortfall) at each check, never above the first solve's
        self.h = [(it, min(self.short, (e["cutoff"] - b) / u)) for it, b in e["hist"]]

    def gap(self, t):
        g = self.short
        for it, x in self.h:
            if it > t:
                break
            g = x
        return g

    def profile(self, x):
        """the share of the phase's closure still to come at fraction x of its iterations"""
        span = self.short - self.left
        if span <= 1e-9:
            return 0.0
        return max(0.0, min(1.0, (self.gap(x * self.cit) - self.left) / span))

def load(names=None, dedup=True):
    """phases of the named libraries; dedup keeps one copy of a phase recorded identically in several arms"""
    out, seen = [], set()
    for name, (inst, pol, paths) in LIB.items():
        if names and name not in names:
            continue
        for p in paths:
            for e in T.dnn(p):
                if not (e["cut"] and e["hist"] and e["short"] > 0 and e["cit"] >= 50):
                    continue
                ph = Phase(e, "%s:%s" % (name, os.path.basename(os.path.dirname(p))))
                sig = (inst, e["key"], e["cit"], round(e["left"], 2))
                if dedup and sig in seen:
                    continue
                seen.add(sig)
                ph.inst, ph.policy = inst, pol
                out.append(ph)
    return out
