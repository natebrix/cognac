"""Stop rules replayed on recorded cut phases (QAP_DNN_TRACE_HIST: the running best every 10 iterations).

  python3 -I replay.py                 sko49's phases recorded under its recipe's give-up block (arm hoe2w)
  python3 -I replay.py --lib NAME,...  other libraries (library.py LIB)

The phases are the bound lab's sko49 subtrees s188 and s232 under arm hoe2w (bound_lab/wil50_policy): the
recipe's early entry, hand-over rule 27:0:5 and wc=1.4. Each rule is played on each history as the solver's stop() would
see it (latest/dnncut.C: checked every 10 iterations; the hand-over rule's rate over its last W iterations,
not before max(W, 200), and not before the best has moved for W). A rule that would run a phase past its
recorded end is censored there (its cost is a floor). Costs in iterations:
  a lost fathom (the phase fathomed, the rule stops it first): the node's children, m x 27 iterations
      (measured: 1,189-1,226 iterations under such a node's 44-45 children on s232, within.py), less the
      phase iterations not run;
  a branched phase stopped sooner: saves its iterations after the stop; its children cost
      [opt] the same (within.py), [pess] m x 5 (g_stop^2 - g_end^2) more (the recipe's own hand-over model,
      27 + 5 g^2 a child, g in 0.1% of the cutoff), [mid] 0.3 of [pess]."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import library

N = {"sko49": 49, "wil50": 50, "tho40": 40}
LOST_PER_CHILD = 27.0
LAMBDA = 0.3

def handover(n0, a, b, phi=1.5, W=200, P=2.0):
    def stop(ph, m):
        t0 = None
        for k, (it, g) in enumerate(ph.h):
            if t0 is None and g < ph.short - 1e-9:
                t0 = it
            if it < max(W, 200):
                continue
            if t0 is None:
                if it >= 400:
                    return it
                continue
            if it < t0 + W:
                continue
            g0 = ph.short
            for jt, gj in ph.h:
                if jt > it - W:
                    break
                g0 = gj
            rate = max(0.0, g0 - g) / W            # 0.1% units per iteration
            C = m * (n0 + a * g + b * max(g, 0.0) ** P)
            if phi * g > rate * C:
                return it
        return None
    return stop

def giveup(pairs, base):
    """cut.giveup T:G,... with the hand-over rule base: whichever stops first (stop() checks both every 10)"""
    def stop(ph, m):
        tg = None
        for it, g in ph.h:
            if any(it >= T and g > G for T, G in pairs):
                tg = it
                break
            if it >= max(T for T, _ in pairs):
                break
        tb = base(ph, m)
        return min(t for t in (tg, tb, 10 ** 9) if t is not None) if (tg or tb) else None
    return stop

def cost(ph, m, t):
    """(saved B iterations, lost fathoms, net lost-fathom cost, children's extra [pess]) for a stop at t"""
    if t is None or t >= ph.cit:
        return 0, 0, 0.0, 0.0
    if ph.fate == "C":
        return 0, 1, m * LOST_PER_CHILD - (ph.cit - t), 0.0
    g = ph.gap(t)
    return ph.cit - t, 0, 0.0, m * 5 * (g * g - ph.left * ph.left)

def main():
    names = ["sko49 recipe"]
    if "--lib" in sys.argv:
        names = sys.argv[sys.argv.index("--lib") + 1].split(",")
    P = library.load(names)
    base = handover(27, 0, 5)
    tot_it = sum(p.cit for p in P)
    print("%s: %d phases (%d fathomed, %d branched), %d phase iterations" % (
        ", ".join(names), len(P), sum(p.fate == "C" for p in P), sum(p.fate == "B" for p in P), tot_it))
    # check: the recipe's rule ends the branched phases where they ended
    same = sum(1 for p in P if p.fate == "B" and abs((base(p, N[p.inst] - p.depth) or p.cit) - p.cit) <= 10)
    print("check: handover 27:0:5 replayed stops %d of %d branched phases within 10 iterations of their recorded end" % (
        same, sum(p.fate == "B" for p in P)))
    print()
    rules = [("recorded (handover 27:0:5)", base)]
    for phi in (2.5, 4.0):
        rules.append(("handover 27:0:5, PHI %.1f" % phi, handover(27, 0, 5, phi)))
    rules.append(("handover 27:0:5, W 100", handover(27, 0, 5, 1.5, 100)))
    for n0 in (18, 15, 10, 5):
        rules.append(("handover %d:0:5" % n0, handover(n0, 0, 5)))
    rules.append(("handover 10:0:5 + cut.giveup 500:0.3", giveup([(500, 0.3)], handover(10, 0, 5))))
    for T, G in ((200, 1.0), (300, 0.5), (300, 0.75), (300, 1.0), (400, 0.3), (400, 0.5), (500, 0.3), (500, 0.5)):
        rules.append(("cut.giveup %d:%.2g + handover" % (T, G), giveup([(T, G)], base)))
    print("| rule | from depth | branched phases stopped sooner | their iterations saved | fathoms lost | their net cost (it) | net [opt] it | % of phase it | net [mid] | net [pess] |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for name, rule in rules:
        for dmin in (3, 4):
            sb = sv = lf = lc = ex = 0
            for p in P:
                if p.depth < dmin:
                    continue
                m = N[p.inst] - p.depth
                t = rule(p, m)
                s, l, c, e = cost(p, m, t)
                sb += s > 0; sv += s; lf += l; lc += c; ex += max(e, 0.0)
            opt = sv - lc
            print("| %s | %d | %d | %d | %d | %.0f | %+.0f | %+.1f%% | %+.0f | %+.0f |" % (
                name, dmin, sb, sv, lf, lc, opt, 100 * opt / tot_it, opt - LAMBDA * ex, opt - ex))
    print()
    print("Each phase at iterations 200, 300, 400 and 500 (gap in 0.1% of the cutoff; - after its end):")
    for p in sorted(P, key=lambda p: (p.fate, p.depth, p.cit)):
        print("  %s d%d %s %4d it, start %.2f end %.2f | %s" % (
            p.src.split(":")[1], p.depth, p.fate, p.cit, p.short, p.left,
            " ".join("%5.2f" % p.gap(T) if T < p.cit else "    -" for T in (200, 300, 400, 500))))

if __name__ == "__main__":
    main()
