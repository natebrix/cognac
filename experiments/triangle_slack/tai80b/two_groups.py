"""Exact tai80b neighborhood with 64 fixed rows, using integer arithmetic."""
from itertools import combinations, permutations
import json
from math import factorial
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
G = np.arange(10)
H = np.arange(10, 16)
ROWS = np.r_[3:13, 74:80]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def load():
    n, *data = map(int, (ROOT / "qaplib/tai80b.dat").read_text().split())
    m, target, *p = map(int, (ROOT / "QAPSOLN/tai80b.sln").read_text().split())
    check(n == m == 80 and sorted(p) == list(range(1, 81)), "Bad reference")
    a, b = np.array(data, dtype=np.int64).reshape(2, n, n)
    # Even full directed sums of symmetrized terms fit comfortably in int64.
    check((a == a.T).all() and not a.diagonal().any(), "Expected symmetric distances")
    check(np.abs(a).max() <= 10000 and np.abs(b).max() <= 1000000, "Check integer range")
    p = np.array(p) - 1
    check((a * b[np.ix_(p, p)]).sum() == target, "Wrong objective")
    other = np.setdiff1d(np.arange(n), ROWS)
    places = p[ROWS]
    f = b + b.T
    fixed = (a[np.ix_(other, other)] * b[np.ix_(p[other], p[other])]).sum()
    linear = a[np.ix_(ROWS, other)] @ f[np.ix_(p[other], places)]
    dist = a[np.ix_(ROWS, ROWS)]
    flow = f[np.ix_(places, places)]
    check(fixed + linear.trace() + (dist*flow).sum()//2 == target, "Reduction mismatch")
    return target, places, fixed, linear, dist, flow, (a, b, p)


def check_witnesses(original, minima):
    a, b, p = original
    cases = json.loads(Path(__file__).with_name("crossings.json").read_text())
    check([case["fix"] for case in cases] == [f"6:{j}" for j in minima], "Missing crossing")
    for label, case in zip(minima, cases):
        check(case["restricted_cost"] == minima[label], "Cognac minimum disagrees")
        for key in ("restricted", "feasible"):
            perm = p.copy()
            for entry in case[key + "_changes"].split():
                i, j = map(int, entry.split(":"))
                if key == "restricted":
                    check(i in ROWS, "Moved a fixed row")
                perm[i] = j
            check(perm[6] == label and sorted(perm) == list(range(len(p))), "Bad witness")
            check((a * b[np.ix_(perm, perm)]).sum() == case[key + "_cost"], "Wrong full cost")


def lap(cost):
    """Batch of small square linear assignments by subset DP, last axes row, column."""
    size = cost.shape[-1]
    dp = [np.zeros(len(cost), dtype=np.int64)]
    for mask in range(1, 1 << size):
        row = mask.bit_count() - 1
        dp.append(np.minimum.reduce([dp[mask ^ (1 << j)] + cost[:, row, j]
                                    for j in range(size) if mask & (1 << j)]))
    return dp[-1]


def block_cost(linear, d, f, rows, others, labels, rest):
    # Each partner block has a specified set of labels. For the own block,
    # take out the current row and label before doing the opposite sorts.
    mask = ~np.eye(len(rows), dtype=bool)
    inside = d[np.ix_(rows, rows)][mask].reshape(len(rows), -1)
    cross = d[np.ix_(rows, others)]
    same = f[labels[:, :, None], labels[:, None, :]][:, mask].reshape(len(labels), len(rows), -1)
    across = f[labels[:, :, None], rest[:, None, :]]
    cost = 2 * linear[rows[None, :, None], labels[:, None, :]]
    for dist, flow in ((inside, same), (cross, across)):
        cost += np.sort(dist) @ np.sort(flow)[:, :, ::-1].swapaxes(1, 2)
    return lap(cost)


def partition_bounds(places, fixed, linear, d, f):
    y = np.array(list(combinations(range(16), 6)))
    x = np.array([sorted(set(range(16)) - set(row)) for row in y])
    cost = block_cost(linear, d, f, G, H, x, y) + block_cost(linear, d, f, H, G, y, x)
    bounds = fixed + (cost+1)//2
    check(np.array_equal(y[-1], H), "Wrong reference partition")
    print(f"{len(bounds)-1:,} other partitions, minimum lower bound {bounds[:-1].min():,}")
    for label in (49, 59, 63):
        absent = ~(places[y] == label).any(axis=1)
        print(f"Column {label} assigned to rows 3-12, lower bound {bounds[absent].min():,}")
    return np.hstack((x, y)), bounds


def candidates(group, other, linear, d, f, limit, pin=None):
    """Single-group excesses with the other group unchanged. pos maps label to row."""
    one = linear[np.ix_(group, group)] + d[np.ix_(group, other)] @ f[np.ix_(other, group)]
    initial = one.trace()
    pairs = list(combinations(range(len(group)), 2))
    initial += sum(d[group[i], group[j]] * f[group[i], group[j]] for i, j in pairs)
    free = [i for i in group if i != pin]
    seq = permutations(free)
    kept, costs = [], []
    for start in range(0, factorial(len(free)), 65536):
        size = min(65536, factorial(len(free)) - start)
        pos = np.fromiter(seq, dtype=(np.int16, len(free)), count=size)
        if pin is not None:
            pos = np.insert(pos, pin, pin, axis=1)
        excess = one[pos - group[0], np.arange(len(group))].sum(axis=1) - initial
        for i, j in pairs:
            excess += d[pos[:, i], pos[:, j]] * f[group[i], group[j]]
        kept.append(pos[excess <= limit])
        costs.append(excess[excess <= limit])
    return np.concatenate(kept), np.concatenate(costs)


def combine(linear, d, f, limit=None, pin=None):
    # When both labels move we must correct the sum of the two single-group changes.
    # Bound the absolute correction before discarding any individual permutation.
    corrections = {}
    for i in G:
        for j in H:
            corrections[i, j] = f[i, j]*(d[np.ix_(G, H)] - d[G, j, None] - d[i, H] + d[i, j])
    margin = sum(np.abs(m).max() for m in corrections.values())
    # Retain all 720 H permutations first so even a negative minimum is allowed.
    y, hy = candidates(H, G, linear, d, f, np.iinfo(np.int64).max)
    ceiling = np.iinfo(np.int64).max if limit is None else limit + margin - hy.min()
    x, gx = candidates(G, H, linear, d, f, ceiling, pin)
    if limit is None:
        # The joint optimum is at most min(gx) + min(hy) + margin.
        keep = gx <= gx.min() + 2*margin
        x, gx = x[keep], gx[keep]
    joint = gx[:, None] + hy
    for (i, j), table in corrections.items():
        joint += table[x[:, i, None], y[None, :, j-10]-10]
    return joint, x, y, gx, hy, margin


def forced_minimum(label, partitions, bounds, places, fixed, linear, d, f):
    # Put label at index 3 (original row 6) in each eligible reference ordering.
    # The sets stay fixed as we optimize both internal permutations with that pair pinned.
    pin = list(ROWS).index(6)
    best, visited = np.iinfo(np.int64).max, 0
    for k in np.argsort(bounds):
        if bounds[k] >= best:
            break
        order = partitions[k].copy()
        index = list(places[order]).index(label)
        if index not in G:
            continue
        order[index], order[pin] = order[pin], order[index]
        lin, flow = linear[:, order], f[np.ix_(order, order)]
        base = fixed + lin.trace() + (d*flow).sum()//2
        joint, x, y, *_ = combine(lin, d, flow, pin=pin)
        i, j = np.unravel_index(joint.argmin(), joint.shape)
        pos = np.r_[x[i], y[j]]
        direct = fixed + lin[pos, np.arange(16)].sum() + (d[np.ix_(pos, pos)]*flow).sum()//2
        check(pos[pin] == pin and direct == base + joint[i, j] and direct >= bounds[k],
              "Invalid forced solution")
        best = min(best, direct)
        visited += 1
    check(visited > 0, "Missing partition")
    print(f"6:{label} restricted minimum {best:,}, partitions searched {visited}")
    return best


def main():
    target, places, fixed, linear, d, f, original = load()
    partitions, bounds = partition_bounds(places, fixed, linear, d, f)
    check(bounds[:-1].min() > target + target//1000, "Need to enumerate more partitions")
    joint, x, y, gx, hy, margin = combine(linear, d, f, limit=target//1000)
    print(f"Maximum absolute interaction correction bounded by {margin:,}")
    check(joint.min() == 0, "Unexpected better solution in the restricted problem")
    image6 = places[np.argmax(x == 3, axis=1)]
    owner49 = ROWS[y[:, list(places[H]).index(49)]]
    owner20 = ROWS[x[:, list(places[G]).index(20)]]
    for k in (2000, 1000):
        a, b = np.nonzero(joint <= target//k)
        pairs = set(zip(image6[a], owner49[b]))
        print(f"Within {100/k:.2f}%, G alone {sum(gx <= target//k):,}, H alone {sum(hy <= target//k):,}, "
              f"joint {len(a):,}. Occupied r6 {len(set(image6[a]))}, c49 {len(set(owner49[b]))}, "
              f"c20 {len(set(owner20[a]))}, r6/c49 pairs {len(pairs)}")
        # Rescore a deterministic sample of the resulting full reduced assignments.
        for l in np.linspace(0, len(a)-1, 50, dtype=int):
            pos = np.r_[x[a[l]], y[b[l]]]
            direct = fixed + linear[pos, np.arange(16)].sum() + (d[np.ix_(pos, pos)]*f).sum()//2
            check(direct == target + joint[a[l], b[l]], "Joint witness mismatch")
    minima = {j: forced_minimum(j, partitions, bounds, places, fixed, linear, d, f)
              for j in (49, 59, 63)}
    check_witnesses(original, minima)


if __name__ == "__main__":
    main()
