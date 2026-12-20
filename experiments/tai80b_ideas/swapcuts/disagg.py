"""Disaggregated interchange cuts: one linear row of Y per (fixed assignment, free cell).

Node with location r fixed to facility a. For a free location s and a free facility b,
every global optimum with b at s satisfies "exchanging the contents of r and s does not help":
    x_sb * 2 sum_j (D[r,j] - D[s,j]) (F[a,pi j] - F[b,pi j]) <= 0,
which is linear in the lifted matrix:
    v_sb(Y) = 2 sum_{j,l} (D[r,j] - D[s,j]) (F[a,l] - F[b,l]) Y[sb,jl] <= 0     (j != r, s)
(other fixed locations j enter through Y[sb,sb]). The location-side swap cut (r s) is
sum_b v_sb and the facility-side cut (a b) is sum_s v_sb: this family refines both.
Pricing: L_add = sum mu_sb G_sb with mu >= 0 (a general lifted term, not Koopmans-Beckmann;
needs ladd.patch and the binary swap_probe_l).

usage: disagg.py N FIXES STEPS [CP [SCALE]]
Each evaluation is one node solve of 60 + CP iterations from the parent's state.
"""
import json
import sys
import numpy as np
from swap import *


def rows(P, fixes):
    """For each fixed (r, a): Delta[s, j], Phi[b, l] and the constant c[s, b] from other fixes."""
    n = P.n
    p = dict(fixes)
    fr = [i for i in range(n) if i not in p]
    fc = [a for a in range(n) if a not in p.values()]
    out = []
    for r, a in fixes:
        delta = P.D[r][fr][None, :] - P.D[np.ix_(fr, fr)]          # [s, j]
        np.fill_diagonal(delta, 0)
        phi = P.F[a][fc][None, :] - P.F[np.ix_(fc, fc)]             # [b, l]
        const = np.zeros((len(fr), len(fc)))
        for r2, a2 in fixes:
            if r2 != r:
                const += 2 * np.outer(P.D[r, r2] - P.D[fr, r2], P.F[a, a2] - P.F[fc, a2])
        out.append((delta, phi, const))
    return out


def values(Y, fam):
    """v[t, s, b] for each fixed assignment t."""
    m = fam[0][0].shape[0]
    Y4 = Y[1:, 1:].reshape(m, m, m, m)
    x = np.diagonal(Y)[1:].reshape(m, m)
    return np.array([2 * np.einsum("sj,sbjl,bl->sb", d, Y4, f) + c * x for d, f, c in fam])


def lifted(mu, fam):
    """(sum |terms|, L_add) for multipliers mu[t, s, b]."""
    m = fam[0][0].shape[0]
    L = np.zeros((m*m + 1, m*m + 1))
    total = 0.0
    for w, (d, f, c) in zip(mu, fam):
        if not w.any():
            continue
        T = np.einsum("sb,sj,bl->sbjl", w, d, f).reshape(m*m, m*m)
        L[1:, 1:] += T + T.T
        total += 2 * np.abs(T).sum()
        L[np.arange(1, m*m + 1), np.arange(1, m*m + 1)] += (w * c).ravel()
        total += np.abs(w * c).sum()
    return total, L


if __name__ == "__main__":
    n = int(sys.argv[1])
    fixes = [tuple(map(int, x.split(":"))) for x in sys.argv[2].split(",")]
    steps = int(sys.argv[3])
    cp = int(sys.argv[4]) if len(sys.argv) > 4 else 250
    scale = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
    P = Probe(n, "swap_probe_l")
    pi = np.array(open(REPO / "QAPSOLN" / f"tai{n}b.sln").read().split()[2:], dtype=int) - 1
    onpath = all(pi[i] == a for i, a in fixes)
    fam = rows(P, fixes)
    p = dict(fixes)
    fr = [i for i in range(n) if i not in p]
    fc = [a for a in range(n) if a not in p.values()]
    # the optimum's lifted point restricted to the node's indices, to evaluate a term at pi*
    star = np.zeros(len(fr) * len(fc) + 1)
    star[0] = 1
    if onpath:
        for i, loc in enumerate(fr):
            star[1 + i * len(fc) + fc.index(pi[loc])] = 1
    base = P.solve(fixes, 60, cp, ydump=True)
    gap = P.cutoff - base["best"]
    v = values(base["Y"], fam)
    agg = violations(P, base, 0, perms_through(n, [r for r, _ in fixes]))
    print(f"tai{n}b {sys.argv[2]} onpath {onpath}: base {base['best']:.0f} gap {gap/1e6:.3f}M fathomed {base['fathomed']} | "
          f"rows {v.size}, violated {int((v > 0).sum())}, sum of positive v {np.maximum(v, 0).sum()/1e6:.3f}M, "
          f"largest {v.max()/1e6:.3f}M | aggregated location swaps: max {agg.max()/1e6:.3f}M, sum over b of v for that s "
          f"{v[0].sum(1).max()/1e6:.3f}M", flush=True)
    rec = {"instance": f"tai{n}b", "node": sys.argv[2], "cp": cp, "onpath": bool(onpath), "base": base["best"],
           "cutoff": P.cutoff, "rows": int(v.size), "violated": int((v > 0).sum()), "evals": []}
    mu = np.zeros_like(v)
    cur, cur_mu = base, mu.copy()
    for k in range(steps):
        if cur["fathomed"]:
            break
        v = values(cur["Y"], fam)
        d = np.where((v > 0) | (cur_mu > 0), v, 0.0)
        if onpath and k == 0:
            scale = min(scale, 1 / 16)    # control: the step sizes that worked elsewhere, same rows rule
        if not (d > 0).any():
            print("  no violated row")
            break
        mu = np.maximum(0, cur_mu + scale * (P.cutoff - cur["best"]) / (d ** 2).sum() * d)
        total, L = lifted(mu, fam)
        r = P.solve(fixes, 60, cp, ladd=(total, L), ydump=True)
        at_star = float(star @ L @ star) if onpath else float("nan")
        print(f"  step {k+1}: violated {int((v > 0).sum())} (max {v.max()/1e6:.3f}M) priced {int((mu > 0).sum())} "
              f"max mu {mu.max():.3g} | lb' {r['best']:.0f} gain {(r['best']-base['best'])/1e6:+.3f}M = "
              f"{100*(r['best']-base['best'])/gap:.0f}% of gap{' FATHOMED' if r['fathomed'] else ''} "
              f"iters {r['first_iters']+r['cut_iters']} | term at pi* {at_star:.0f}", flush=True)
        rec["evals"].append({"best": r["best"], "fathomed": r["fathomed"], "iters": r["first_iters"] + r["cut_iters"],
                             "priced": int((mu > 0).sum()), "cpu": r["cpu"]})
        if onpath:
            assert at_star <= 1e-6 and not r["fathomed"] and r["best"] <= P.opt + 1e-6, "the optimal node was cut off"
        if r["best"] > cur["best"] or onpath:
            cur, cur_mu = r, mu.copy()    # the control keeps stepping: its bound may only stay <= opt
        else:
            scale /= 4
    with open(Path(__file__).parent / "results" / "disagg.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    P.close()
