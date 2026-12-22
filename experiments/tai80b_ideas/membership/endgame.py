"""Question 1 (end game): the certified bound of the node that restricts every facility to
the cluster it occupies in the QAPLIB optimum (no single assignment fixed), and of nodes with
two facilities swapped between clusters.

  python3 endgame.py tai30b [--first 60 --cp 250 --rounds 4 --swaps 3]

The root runs FIRST + CP iterations. Each membership node then runs `rounds` solves of the same
mask in a chain (the first from the root's state, the next from the previous one's), FIRST
frozen-pool iterations and CP cut-phase iterations each, stopping when the certified bound
passes the cutoff (optimum + 0.05). For a swapped membership the best permutation found by a
pairwise-exchange descent inside the mask is printed as an upper bound on that node's optimum
(a diagnostic: only the certified lb could prune)."""
import argparse
import json
import numpy as np
import mlib


def descent(A, B, allowed, p):
    """Pairwise exchanges inside the mask until none improves. p[location] = facility."""
    n = len(p)
    p = p.copy()
    best = mlib.objective(A, B, p)
    improved = True
    while improved:
        improved = False
        for i in range(n):
            for k in range(i + 1, n):
                if allowed[i, p[k]] and allowed[k, p[i]]:
                    p[i], p[k] = p[k], p[i]
                    v = mlib.objective(A, B, p)
                    if v < best - 1e-9:
                        best, improved = v, True
                    else:
                        p[i], p[k] = p[k], p[i]
    return best, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--first", type=int, default=60)
    ap.add_argument("--cp", type=int, default=250)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--swaps", type=int, default=3)
    ap.add_argument("--rank", default="ub")
    ap.add_argument("--skip-optimal", action="store_true")
    a = ap.parse_args()
    A, B = mlib.read_instance(a.name)
    opt, p = mlib.read_solution(a.name)
    n = len(A)
    cutoff = opt + 0.05
    cl = mlib.clusters(A)
    lab = np.empty(n, int)
    for c, rows in enumerate(cl):
        lab[rows] = c
    loc = np.argsort(p)              # loc[facility] = its location in the optimum
    home = lab[loc]                  # the facility's cluster in the optimum
    inter = sum(A[i, k] * B[p[i], p[k]] for i in range(n) for k in range(n) if lab[i] != lab[k])
    print(f"{a.name}: optimum {opt}, clusters {[len(c) for c in cl]}, inter-cluster share {inter / opt:.4f}")
    srv = mlib.Server(a.name, cutoff, log=f"{mlib.WORK}/endgame_{a.name}.log")
    out = []
    r = srv.root(0, a.first, a.cp)
    x = r["x"]
    print(f"root lb {r['lb']:.1f} gap {100 * (opt - r['lb']) / opt:.3f}% iters {r['first_it'] + r['cut_it']} cpu {r['cpu']:.1f}")
    out.append(dict(kind="root", lb=r["lb"], cpu=r["cpu"]))

    def chain(tag, allowed, base_id, ub=None):
        parent, cpu, its = 0, 0.0, 0
        for k in range(a.rounds):
            r = srv.node(base_id + k, parent, a.first, a.cp, True, allowed)
            if parent != 0:
                srv.drop(parent)
            parent = base_id + k
            cpu += r["cpu"]
            its += r["first_it"] + r["cut_it"]
            print(f"  {tag} round {k + 1}: lb {r['lb']:.1f}  lb - cutoff {r['lb'] - cutoff:+.1f}  "
                  f"gap to optimum {100 * (opt - r['lb']) / opt:+.4f}%  iters {its} cpu {cpu:.1f}"
                  + (f"  best found in mask {ub:.0f} (lb/ub gap {100 * (ub - r['lb']) / ub:.4f}%)" if ub else ""), flush=True)
            out.append(dict(kind=tag, round=k + 1, lb=r["lb"], iters=its, cpu=cpu, ub=ub))
            if r["lb"] > cutoff:
                break
        srv.drop(parent)

    full = lab[:, None] == home[None, :]
    assert mlib.propagate(full) is not None and all(full[i, p[i]] for i in range(n))
    print(f"full optimal membership: {int(full.sum())} of {n * n} cells allowed")
    if not a.skip_optimal:
        chain("optimal-membership", full, 100)

    # wrong memberships: facilities a (home c) and b (home c') exchanged. --rank mass: the most
    # plausible by the root's marginals (mass of a in c' times mass of b in c). --rank ub (default):
    # the cheapest, by the best permutation a descent finds inside the swapped mask (from the
    # optimum with a and b exchanged), i.e. the wrong memberships hardest to refute
    W = np.array([[x[cl[c], j].sum() for c in range(len(cl))] for j in range(n)])
    cand = []
    for fa in range(n):
        for fb in range(fa + 1, n):
            if home[fa] != home[fb]:
                h2 = home.copy()
                h2[fa], h2[fb] = home[fb], home[fa]
                mask = lab[:, None] == h2[None, :]
                q = p.copy()
                q[loc[fa]], q[loc[fb]] = fb, fa
                cand.append([W[fa, home[fb]] * W[fb, home[fa]], mlib.objective(A, B, q), fa, fb, mask, q])
    if a.rank == "mass":
        cand.sort(key=lambda c: -c[0])
    else:
        cand.sort(key=lambda c: c[1])
        for c in cand[:4 * a.swaps]:
            c[1] = descent(A, B, c[4], c[5])[0]
        cand = sorted(cand[:4 * a.swaps], key=lambda c: c[1])
    for t, (score, ub, fa, fb, mask, q) in enumerate(cand[:a.swaps]):
        ub, _ = descent(A, B, mask, q)
        print(f"swap facilities {fa} (cluster {home[fa]}) and {fb} (cluster {home[fb]}), root mass product {score:.4f}")
        chain(f"swap-{fa}-{fb}", mask, 200 + 100 * t, ub)
    srv.close()
    json.dump(out, open(f"{mlib.WORK}/endgame_{a.name}_{a.rank}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
