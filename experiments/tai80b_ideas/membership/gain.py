"""Question 2 (gain per decision), along the optimal solution from the root.

  python3 gain.py tai30b [--first 60 --cp 250] [--siblings 2]

Chains: facilities in decreasing total flow; after k = 1, 2, 4, 8, ... of them are (mem)
restricted to their cluster in the optimum or (fix) fixed at their location in the optimum.
Each chain node starts from the previous chain node's state (Y, Z, cut pool), FIRST frozen-pool
iterations and CP cut-phase iterations: the policy of a tree path. These nodes hold the optimum,
so their bounds stay below the cutoff; the question is how fast they rise.

Siblings: for the first facilities of that order, from the root: the K cluster nodes of the
facility and every single-location child, same caps. Is a group node as strong as its
weakest cell?"""
import argparse
import json
import numpy as np
import mlib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--first", type=int, default=60)
    ap.add_argument("--cp", type=int, default=250)
    ap.add_argument("--siblings", type=int, default=2)
    ap.add_argument("--no-chain", action="store_true")
    a = ap.parse_args()
    A, B = mlib.read_instance(a.name)
    opt, p = mlib.read_solution(a.name)
    n = len(A)
    cutoff = opt + 0.05
    cl = mlib.clusters(A)
    lab = np.empty(n, int)
    for c, rows in enumerate(cl):
        lab[rows] = c
    loc = np.argsort(p)
    home = lab[loc]
    order = np.argsort(-(B.sum(0) + B.sum(1)), kind="stable")
    srv = mlib.Server(a.name, cutoff, log=f"{mlib.WORK}/gain_{a.name}.log")
    out = dict(name=a.name, chain=[], siblings=[])
    r = srv.root(0, a.first, a.cp)
    root_lb = r["lb"]
    print(f"{a.name}: optimum {opt} root lb {root_lb:.1f} gap {opt - root_lb:.0f} ({100 * (opt - root_lb) / opt:.3f}%)")
    ks = [k for k in (1, 2, 4, 8, 16, 32, 64) if k < n] + [n]
    if not a.no_chain:
        for arm in ("mem", "fix"):
            allowed = np.ones((n, n), bool)
            parent, done, cpu = 0, 0, 0.0
            for t, k in enumerate(ks):
                for j in order[done:k]:
                    rows = cl[home[j]] if arm == "mem" else [loc[j]]
                    allowed = mlib.restrict(allowed, j, rows)
                done = k
                free, _ = mlib.free_lines(allowed)
                if len(free) <= 4:
                    break
                nid = (1000 if arm == "mem" else 2000) + t
                r = srv.node(nid, parent, a.first, a.cp, True, allowed)
                if parent:
                    srv.drop(parent)
                parent = nid
                cpu += r["cpu"]
                closed = 100 * (r["lb"] - root_lb) / (opt - root_lb)
                print(f"  {arm} k={k:2d}: free {r['m']:2d} allowed cells {int(allowed.sum()):4d} lb {r['lb']:.1f} "
                      f"gap {100 * (opt - r['lb']) / opt:.4f}% root gap closed {closed:.1f}% chain cpu {cpu:.1f}", flush=True)
                out["chain"].append(dict(arm=arm, k=k, m=r["m"], lb=r["lb"], closed=closed, cpu=cpu))
            if parent:
                srv.drop(parent)
    full = np.ones((n, n), bool)
    for j in order[:a.siblings]:
        j = int(j)
        print(f"facility {j} (optimum: location {loc[j]}, cluster {home[j]})")
        cells = {}
        cpu_cells = 0.0
        for i in range(n):
            r = srv.node(5000 + i, 0, a.first, a.cp, False, mlib.restrict(full, j, [i]))
            cells[i] = r["lb"]
            cpu_cells += r["cpu"]
        for c, rows in enumerate(cl):
            r = srv.node(6000 + c, 0, a.first, a.cp, False, mlib.restrict(full, j, rows))
            low = min(cells[i] for i in rows)
            nf = sum(cells[i] > cutoff for i in rows)
            print(f"  cluster {c} ({len(rows)} cells): group lb - cutoff {r['lb'] - cutoff:+.0f} "
                  f"weakest cell {low - cutoff:+.0f}  cells fathomed {nf}/{len(rows)}  group iters "
                  f"{r['first_it'] + r['cut_it']} cpu {r['cpu']:.1f}", flush=True)
            out["siblings"].append(dict(fac=j, cluster=c, size=len(rows), group=r["lb"], weakest=low,
                                        cells_fathomed=nf, group_cpu=r["cpu"], cells={int(i): cells[i] for i in rows}))
        print(f"  all {n} cells: cpu {cpu_cells:.1f}")
        out["siblings"][-1]["all_cells_cpu"] = cpu_cells
    srv.close()
    json.dump(out, open(f"{mlib.WORK}/gain_{a.name}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
