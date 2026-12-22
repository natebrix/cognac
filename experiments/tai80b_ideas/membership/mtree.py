"""A complete branch and bound with mask nodes (the membership tree), on the native bound
server. A node is an allowed-assignment mask plus the state its parent left (Y, Z, cut pool).
Children split one facility's allowed set at the next level of the location hierarchy.

  python3 mtree.py tai30b --split cell|bal|sl|flat [--rule wamb|amb] [--first 60 --cp 250]
                          [--max-nodes N] [--max-cpu S]

Hierarchies (mlib.Hierarchy): cell = clusters, then single locations; bal = clusters, then
balanced halves; sl = single-linkage binary splits from the top; flat = single locations at once
(a single-assignment column tree with this driver's rule: the control arm).

Facility rule wamb, from the node's marginals x (diagonal of the final Y; a diagnostic, used
only to choose): for each facility j whose allowed set has parts P_1..P_k at its next level,
w_t = mass of x[., j] on P_t (normalised), score = F_j * sum_{s<t} w_s w_t d(P_s, P_t), F_j the
facility's total flow and d the mean distance between the parts. Take the largest score.
amb: 1 - max_t w_t, ties by F_j. ff (fail first): the fewest effective children 1 / sum_t w_t^2,
ties by F_j. mfirst (membership first): a facility whose allowed set still spans two clusters
always goes before one inside a cluster; wamb among the former, ff among the latter.
mfirst-wamb: the same with wamb inside clusters too (a poor choice there: it picks the facility
whose cells are hardest to tell apart).

A node is fathomed only by its certified bound above the cutoff (optimum + 0.05, the value
alone, as bnbdrv -u optimum+1), by an empty mask (no perfect matching), or by listing the
permutations of a mask with at most four free lines."""
import argparse
import json
import sys
import time
import numpy as np
import mlib


def choose(hier, allowed, x, A, B, rule):
    D = (A + A.T) / 2
    F = B.sum(0) + B.sum(1)
    top = mlib.clusters(A)
    lab = {i: c for c, rows in enumerate(top) for i in rows}
    best = None
    for j in np.where(allowed.sum(0) > 1)[0]:
        parts = hier.split(np.where(allowed[:, j])[0])
        w = np.array([max(0.0, x[p, j].sum()) for p in parts])
        w = w / w.sum() if w.sum() > 0 else np.full(len(parts), 1.0 / len(parts))
        spread = 0.0
        for a in range(len(parts)):
            for b in range(a + 1, len(parts)):
                spread += w[a] * w[b] * D[np.ix_(parts[a], parts[b])].mean()
        cross = len({lab[p[0]] for p in parts}) > 1
        failfirst = (-1.0 / (w ** 2).sum(), F[j])       # fewest effective children, then most flow
        if rule == "amb":
            score = (1 - w.max(), F[j])
        elif rule == "ff":
            score = failfirst
        elif rule == "mfirst":
            # every cluster decision (by wamb) before any decision inside a cluster (fail first)
            score = (1, F[j] * spread, F[j]) if cross else (0,) + failfirst
        elif rule == "mfirst-wamb":
            score = (int(cross), F[j] * spread, F[j])
        else:
            score = (F[j] * spread, F[j])
        if best is None or score > best[0]:
            best = (score, int(j), parts)
    return best[1], best[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--split", default="cell")
    ap.add_argument("--rule", default="wamb")
    ap.add_argument("--first", type=int, default=60)
    ap.add_argument("--cp", type=int, default=250)
    ap.add_argument("--max-nodes", type=int, default=10 ** 9)
    ap.add_argument("--max-cpu", type=float, default=1e18)
    ap.add_argument("--out", default=None)
    ap.add_argument("--start", default=None, help="start from a node saved by shave.py --save (state and mask)")
    ap.add_argument("--start-cpu", type=float, default=0.0, help="CPU already spent reaching that node")
    a = ap.parse_args()
    A, B = mlib.read_instance(a.name)
    opt, _ = mlib.read_solution(a.name)     # only the value is used
    cutoff = opt + 0.05
    n = len(A)
    if a.split == "flat":
        hier = mlib.Hierarchy(A, "cell")
        hier.top = [[i] for i in range(n)]
    elif a.split == "sl":
        hier = mlib.Hierarchy(A, "sl")
        hier.top = [list(range(n))]          # binary from the top
    else:
        hier = mlib.Hierarchy(A, a.split)
    out = a.out or f"{mlib.WORK}/tree_{a.name}_{a.split}_{a.rule}{'_shaved' if a.start else ''}.jsonl"
    log = open(out, "w")
    srv = mlib.Server(a.name, cutoff)
    t0 = time.time()

    def record(**kw):
        log.write(json.dumps(kw) + "\n")
        log.flush()

    if a.start:
        # the saved node, solved once more with its mask (this also gives the marginals)
        allowed = np.load(a.start + ".mask.npy")
        srv.load(10 ** 6, a.start)
        r = srv.node(0, 10 ** 6, a.first, a.cp, True, allowed)
        srv.drop(10 ** 6)
        r["cpu"] += a.start_cpu
    else:
        r = srv.root(0, a.first, a.cp)
        allowed = np.ones((n, n), bool)
    tot = dict(nodes=1, branched=0, fathomed=0, infeasible=0, exact=0, cpu=r["cpu"], iters=r["first_it"] + r["cut_it"])
    record(id=0, parent=-1, depth=0, m=r["m"], lb=r["lb"], first_lb=r["first_lb"], iters=r["first_it"] + r["cut_it"],
           cpu=r["cpu"], fate="open" if r["lb"] <= cutoff else "fathomed")
    stack = [(0, allowed, r["x"], 0, r["lb"])] if r["lb"] <= cutoff else []
    next_id, found = 1, None
    stopped = False
    while stack:
        if tot["nodes"] >= a.max_nodes or tot["cpu"] >= a.max_cpu:
            stopped = True
            break
        nid, allowed, x, depth, plb = stack.pop()
        xfull = x.copy()
        for i in range(n):
            if allowed[i].sum() == 1:
                xfull[i, np.argmax(allowed[i])] = 1.0
        j, parts = choose(hier, allowed, xfull, A, B, a.rule)
        tot["branched"] += 1
        kids = []
        for part in parts:
            child = mlib.restrict(allowed, j, part)
            cid, next_id = next_id, next_id + 1
            base = dict(id=cid, parent=nid, depth=depth + 1, fac=j, part=len(part))
            if child is None:
                tot["infeasible"] += 1
                record(**base, fate="infeasible")
                continue
            rows, _ = mlib.free_lines(child)
            if len(rows) <= 4:
                v, perm = mlib.enumerate_exact(A, B, child)
                tot["exact"] += 1
                tot["nodes"] += 1
                if v <= cutoff:
                    found = (v, [int(q) for q in perm])
                record(**base, m=len(rows), lb=v, fate="exact")
                continue
            r = srv.node(cid, nid, a.first, a.cp, True, child)
            tot["nodes"] += 1
            tot["cpu"] += r["cpu"]
            tot["iters"] += r["first_it"] + r["cut_it"]
            lb = max(plb, r["lb"])        # a child's mask is inside its parent's
            fath = lb > cutoff
            record(**base, m=r["m"], lb=lb, own_lb=r["lb"], first_lb=r["first_lb"], iters=r["first_it"] + r["cut_it"],
                   cpu=r["cpu"], retried=r["retried"], fate="fathomed" if fath else "open")
            if fath:
                tot["fathomed"] += 1
                srv.drop(cid)
            else:
                kids.append((lb, cid, child, r["x"], depth + 1))
        srv.drop(nid)
        # depth first, the child with the highest bound next (fewest states held)
        for lb, cid, child, cx, d in sorted(kids, key=lambda k: k[0]):
            stack.append((cid, child, cx, d, lb))
        if tot["branched"] % 10 == 0:
            print(f"nodes {tot['nodes']} branched {tot['branched']} open {len(stack)} cpu {tot['cpu']:.0f}",
                  file=sys.stderr, flush=True)
    srv.close()
    tot.update(open=len(stack), stopped=stopped, wall=time.time() - t0, found=found, cutoff=cutoff,
               split=a.split, rule=a.rule, first=a.first, cp=a.cp, name=a.name)
    record(summary=tot)
    print(json.dumps(tot))


if __name__ == "__main__":
    main()
