"""Membership shaving: decide cluster memberships at one node by refuting the alternatives,
keep the refuted cells as a persistent mask, and re-bound the node with it. No branching.

  python3 shave.py tai30b [--probe 40 --first 60 --cp 250 --patience 8 --max-rounds 8]

Round: for every facility whose allowed set still spans two or more clusters, and every such
cluster except the one holding most of its marginal mass, in increasing order of that mass:
bound the node "facility j somewhere in cluster c" from the current node's state (frozen
pool, PROBE iterations, no cut phase). A certified bound above the cutoff removes the cells
(c, j) from the mask for good; the mask is propagated (all-different filtering) at once and
used by the later probes. `patience` misses in a row end the round. Then the node is solved
again with the mask (FIRST + CP iterations, warm), and the next round starts from that state.
Stops when a round removes nothing or every facility is inside one cluster.

Every removal rests on a certified bound of a relaxation that contains every permutation of
the current mask with facility j in cluster c, so the mask keeps every permutation below the
cutoff (optimum + 0.05). The known optimum is used only for the cutoff value and a final check."""
import argparse
import json
import numpy as np
import mlib


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--probe", type=int, default=40)
    ap.add_argument("--first", type=int, default=60)
    ap.add_argument("--cp", type=int, default=250)
    ap.add_argument("--patience", type=int, default=8)
    ap.add_argument("--max-rounds", type=int, default=8)
    ap.add_argument("--frac", type=float, default=0.1)
    ap.add_argument("--save", default=None, help="save the final node state (mnode save) under this path")
    a = ap.parse_args()
    A, B = mlib.read_instance(a.name)
    opt, p = mlib.read_solution(a.name)
    n = len(A)
    cutoff = opt + 0.05
    cl = mlib.clusters(A, a.frac)
    srv = mlib.Server(a.name, cutoff, log=f"{mlib.WORK}/shave_{a.name}.log")
    out = dict(name=a.name, clusters=[len(c) for c in cl], rounds=[])
    r = srv.root(0, a.first, a.cp)
    lb, x, cur, nid = r["lb"], r["x"], 0, 1
    allowed = np.ones((n, n), bool)
    total_cpu = r["cpu"]
    print(f"{a.name}: clusters {[len(c) for c in cl]}, root lb {lb:.1f} gap {100 * (opt - lb) / opt:.3f}% cpu {r['cpu']:.1f}", flush=True)
    for rnd in range(1, a.max_rounds + 1):
        xf = x.copy()
        for i in range(n):
            if allowed[i].sum() == 1:
                xf[i, np.argmax(allowed[i])] = 1.0
        cand = []
        for j in range(n):
            live = [c for c, rows in enumerate(cl) if allowed[rows, j].any()]
            if len(live) < 2:
                continue
            mass = {c: max(0.0, xf[cl[c], j].sum()) for c in live}
            home = max(live, key=lambda c: mass[c])
            cand += [(mass[c], j, c) for c in live if c != home]
        cand.sort()
        probes = hits = misses = 0
        cpu = its = 0.0
        for mass, j, c in cand:
            rows = [i for i in cl[c] if allowed[i, j]]
            if not rows:
                continue            # already removed by propagation
            child = mlib.restrict(allowed, j, rows)
            refuted = child is None
            if not refuted:
                free, _ = mlib.free_lines(child)
                if len(free) <= 4:
                    refuted = mlib.enumerate_exact(A, B, child)[0] > cutoff
                else:
                    r = srv.node(nid, cur, a.probe, 0, False, child)
                    nid += 1
                    probes += 1
                    cpu += r["cpu"]
                    its += r["first_it"]
                    refuted = r["lb"] > cutoff
            if refuted:
                hits += 1
                misses = 0
                allowed[rows, j] = False
                allowed = mlib.propagate(allowed)
                assert allowed is not None
            else:
                misses += 1
                if misses >= a.patience:
                    break
        decided = sum(len([c for c, rows in enumerate(cl) if allowed[rows, j].any()]) == 1 for j in range(n))
        line = dict(round=rnd, candidates=len(cand), probes=probes, removed=hits, probe_cpu=cpu, probe_iters=its,
                    allowed=int(allowed.sum()), decided=decided)
        if hits:
            free, _ = mlib.free_lines(allowed)
            if len(free) <= 4:
                print("  the mask leaves at most four free lines: enumerate")
                break
            r = srv.node(nid, cur, a.first, a.cp, True, allowed)
            srv.drop(cur)
            cur, nid = nid, nid + 1
            lb, x = max(lb, r["lb"]), r["x"]
            line.update(resolve_cpu=r["cpu"], lb=lb, gap_pct=100 * (opt - lb) / opt, m=r["m"])
            total_cpu += r["cpu"]
        total_cpu += cpu
        out["rounds"].append(line)
        print(f"  round {rnd}: {len(cand)} open (facility, cluster) alternatives, {probes} probed ({its:.0f} iters, {cpu:.1f} cpu s), "
              f"{hits} refuted; facilities decided {decided}/{n}; allowed cells {int(allowed.sum())}/{n * n}; "
              f"node lb {lb:.1f} gap {100 * (opt - lb) / opt:.4f}%; total cpu {total_cpu:.1f}", flush=True)
        if not hits or decided == n:
            break
    assert all(allowed[i, p[i]] for i in range(n)), "the optimum left the mask"
    out.update(total_cpu=total_cpu, lb=lb, gap_pct=100 * (opt - lb) / opt, allowed=int(allowed.sum()))
    if a.save:
        srv.save(cur, a.save)
        np.save(a.save + ".mask.npy", allowed)
    srv.close()
    json.dump(out, open(f"{mlib.WORK}/shave_{a.name}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
