"""Check feasible completions independently in the original QAPLIB ordering."""

import argparse
import csv
import gzip
from pathlib import Path

import numpy as np

from collect import HERE, ROOT, cases


def recompute_gl(matrix, m):
    """Separate check of the integer lower bound, without saving potentials."""
    from scipy.optimize import linear_sum_assignment

    def value(a):
        p = linear_sum_assignment(a)
        return int(a[p].sum())

    outer = np.zeros((m, m), dtype=np.int64)
    for i in range(m):
        for j in range(m):
            r = 1 + i * m + j
            costs = matrix[r, 1:].reshape(m, m)
            inner = np.delete(np.delete(costs, i, axis=0), j, axis=1)
            outer[i, j] = matrix[0, r] + matrix[r, 0] + matrix[r, r] + value(inner)
    return int(matrix[0, 0]) + value(outer)


def verify(args, tag, fix):
    c = cases()[tag]
    name = c["instance"]
    raw = np.fromfile(ROOT / "qaplib" / (name + ".dat"), dtype=np.int64, sep=" ")
    n = int(raw[0])
    d, f = raw[1:].reshape(2, n, n)
    _, opt, *sol = map(int, (ROOT / "QAPSOLN" / (name + ".sln")).read_text().split())
    sol = np.array(sol) - 1
    assert (d * f[np.ix_(sol, sol)]).sum() == opt
    perm = np.full(n, -1, dtype=int)
    for pair in (c["parent"] + "," + fix).split(","):
        cell, obj = map(int, pair.split(":"))
        perm[cell] = obj
    cells = np.where(perm < 0)[0]
    objs = np.setdiff1d(np.arange(n), perm)
    m = len(cells)
    on = all(obj == -1 or obj == sol[i] for i, obj in enumerate(perm))
    log = (
        (args.data / (tag + ".log"))
        .read_text()
        .split("CHILD-SPEC " + fix + "\n")[1]
        .split("CHILD-SPEC ")[0]
    )
    if "RESIDUAL " not in log:
        return
    prefix = tag + "." + fix.replace(":", "-") + ".pool"
    with gzip.open(args.data / (prefix + ".rc.gz"), "rt") as z:
        vals = np.fromstring(z.read(), sep=" ", dtype=np.int64)
    goal, shift, gl = map(int, vals[:3])
    limit = 256 * (goal - 1 - shift) - gl
    unary = vals[3 : 3 + m * m]
    assert unary.min() >= 0
    pair = np.zeros((m * m, m * m), dtype=np.int64)
    pos = 3 + m * m
    labels = np.where(unary <= limit)[0]
    for x in labels:
        keep = labels[
            (labels > x)
            & (labels // m != x // m)
            & (labels % m != x % m)
            & (unary[labels] + unary[x] <= limit)
        ]
        pair[x, keep] = pair[keep, x] = vals[pos : pos + len(keep)]
        pos += len(keep)
    assert pos == len(vals) and pair.min() >= 0
    full = None
    if args.raw:
        full = np.fromfile(args.data / (prefix + ".residual"), dtype="<i8").reshape(
            m * m + 1, m * m + 1
        )
        assert recompute_gl(full, m) == gl
        # Check the pointwise inequality on deterministic random completions.
        rng = np.random.default_rng(321)
        for _ in range(128):
            order = rng.permutation(m)
            trial = perm.copy()
            trial[cells] = objs[order]
            used = np.r_[0, 1 + m * np.arange(m) + order]
            cost = (d * f[np.ix_(trial, trial)]).sum()
            assert shift * 256 + full[np.ix_(used, used)].sum() <= 256 * cost

    # Skip full targets that exhausted the time limit. The completed
    # intermediate stage has a separate transposition check.
    if args.compare:
        with args.compare.open() as table:
            rows = [
                r
                for r in csv.DictReader(table)
                if r["case"] == tag and r["fix"] == fix and r["mode"] == "both"
            ]
        assert len(rows) == 1
        if rows[0]["outcome"] == "timeout":
            print(tag, fix, "full target timed out, skipping enumeration")
            return
    # Branch on cells instead of objects. Apply no sum-of-minima bound.
    count = 0
    best = goal
    found = False
    visits = 0

    def search(free, avail, prices, budget):
        nonlocal count, best, found, visits
        visits += 1
        if visits > 1000000:
            raise RuntimeError(
                "independent enumeration over one million visits; use transpose.py for large targets"
            )
        if not free:
            count += 1
            found |= np.array_equal(perm, sol)
            cost = int((d * f[np.ix_(perm, perm)]).sum())
            best = min(best, cost)
            if full is not None:
                used = np.r_[
                    0, 1 + m * np.arange(m) + np.searchsorted(objs, perm[cells])
                ]
                total = int(full[np.ix_(used, used)].sum())
                assert (
                    total == gl + limit - budget and 256 * cost >= 256 * shift + total
                )
            return
        # Choose a cell with the fewest affordable unassigned objects.
        grid = prices.reshape(m, m)
        feasible = (grid <= budget) & avail[:, None]
        counts = feasible.sum(axis=0)
        cell = min(free, key=lambda i: counts[i])
        for i in np.flatnonzero(feasible[:, cell]):
            sel = i * m + cell
            perm[cells[cell]] = objs[i]
            avail[i] = False
            search(free - {cell}, avail, prices + pair[sel], budget - prices[sel])
            avail[i] = True

    search(set(range(m)), np.ones(m, dtype=bool), unary, limit)
    assert on == found
    if on:
        assert best == opt
    if args.compare:
        assert int(rows[0]["bound"]) == best and int(rows[0]["leaves"]) == count
    print(
        tag,
        fix,
        "visits",
        visits,
        "leaves",
        count,
        "bound",
        best,
        "known_permutation",
        found,
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tags", nargs="*")
    parser.add_argument(
        "--compare",
        type=Path,
        help="compare independent leaf counts and bounds against a completed residual results CSV",
    )
    parser.add_argument("--raw", action="store_true")
    parser.add_argument("--data", type=Path, default=HERE / "data")
    args = parser.parse_args()
    for tag in args.tags or cases():
        for fix in cases()[tag]["children"].split(","):
            verify(args, tag, fix)
