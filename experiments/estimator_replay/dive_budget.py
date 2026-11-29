"""What an estimate within a given error costs, by dive design, on finished trees (Nov 29).

Strata: the branched nodes at depth k (from the tree's root). For each stratum and design, N dives,
each paid in full (estimate.C keeps no memo: a dive bounds every node on its path, and survivor
dives every child of those nodes, again whenever a dive passes). From the dives: each stratum's
standard deviation s_h of a dive's CPU estimate and its mean cost c_h. Under Neyman's allocation at
fixed cost the variance of the total for a budget B of dive CPU is (sum_h s_h sqrt(c_h))^2 / B, so
the budget for a relative standard error e is B = (sum_h s_h sqrt(c_h))^2 / (e T)^2, T the strata's
true CPU. Printed as a share of the whole tree's CPU, for e = 0.25 (two standard errors within about
a factor of 1.6), with the mean of the dives' estimates over the truth (unbiased: near 1 given enough
dives; far below 1 when the tail was never sampled, and then s_h is too small as well).
    python3 -I dive_budget.py TRACE --k 1 --dives 2000 --designs knuth:1.5,surv:x0.4,surv:a0.03,surv:o
"""
import argparse, math, os, random, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("trace")
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--dives", type=int, default=2000)
    ap.add_argument("--designs", default="knuth:1.5,surv:x0.4,surv:a0.03,surv:o")
    ap.add_argument("--err", type=float, default=0.25)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    T = replay.Tree(replay.load_shards(a.trace) if os.path.isdir(a.trace) else replay.load_trace(a.trace))
    k = a.k + T.depth[T.root]
    strata = [i for i in range(len(T.depth)) if T.depth[i] == k and T.branched[i]]
    C = T.C[T.root]
    print(f"## {a.trace}: {C / 3600:,.1f} CPU h; {len(strata)} strata at depth {k} holding {sum(T.C[s] for s in strata) / C:.0%} of it")
    print(f"| design | mean est / true | budget for {a.err:.0%} rel. SE, share of the tree | mean cost of a dive, CPU h | dives in that budget | deepest dive |")
    print("|---|---|---|---|---|---|")
    rng = random.Random(a.seed)
    for dq in a.designs.split(","):
        mode, qs = dq.split(":")
        q = ("o",) if qs == "o" else ((qs[0], float(qs[1:])) if qs[:1] in ("x", "a") else float(qs))
        S = 0.0; est = tru = 0.0; deep = 0; costs = []
        for s in strata:
            xs, cs = [], []
            for _ in range(a.dives):
                if mode == "knuth":
                    _, ec, cost, last = replay.dive(T, s, 1.0, "knuth", q, rng, set())
                else:
                    _, ec, cost, last = replay.dive(T, s, 1.0, "surv", q, rng, set())
                    # the stratum's own children are its setup (bounded once), not the dive's
                    cost -= T.cpu[s] + sum(T.cpu[j] for j in T.kids[s])
                xs.append(ec); cs.append(max(cost, 1.0)); deep = max(deep, last)
            m = statistics.fmean(xs); sd = statistics.pstdev(xs); c = statistics.fmean(cs)
            S += sd * math.sqrt(c); est += m; tru += T.C[s]; costs.append(c)
        B = S * S / (a.err * tru) ** 2
        mc = statistics.fmean(costs)
        print(f"| {dq} | {est / tru:.2f} | {B / C:.3f} | {mc / 3600:.3f} | {B / mc:,.0f} | {deep} |", flush=True)


if __name__ == "__main__":
    main()
