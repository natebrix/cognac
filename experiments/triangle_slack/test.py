"""Independent check of the P1 triangle-slack oracle against direct enumeration.
The regions are row/column prefixes of a two-dimensional grid with random holes.
As these are two chains, consistent pairwise intersections and total sizes
determine every cross-cell cardinality by differencing. Thus the minimum should
match permutation enumeration exactly, up to integer rounding and the cap.
"""

from itertools import permutations
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from subprocess import check_output
import math, sys

rng = Random(472362)


def q(mu):
    return int(math.nextafter(math.nextafter(mu, 0.0) * 1_000_000, 0.0))


def case(m, i, tmp):
    slots = rng.sample(range(9), m)
    # Non-dense member and position labels.
    labels = rng.sample(range(64), m)
    regions = [
        {a for a in slots if axis(a) < t}
        for t in [1, 2]
        for axis in [lambda a: a // 3, lambda a: a % 3]
    ]
    regions = [s for s in regions if s and len(s) < m]
    rng.shuffle(regions)
    terms = []
    for n in range(40):
        w = rng.choice([0.0, rng.random() * 5.0, rng.random() * 0.2, 3.0])
        terms.append(
            (n % 4, rng.randrange(len(regions)), 0, w, *rng.sample(range(m), 3))
        )
    cap = rng.randrange(1, 30)
    k = rng.randrange(1, len(regions) + 1)
    with tmp.open("w") as out:
        out.write("P1/%d/%d/" % (i % 2, len(regions)))
        for s in regions:
            out.write(",".join(map(str, sorted(s))) + ";")
        out.write("/%d/" % len(terms))
        for t, r, b, w, a, j, l in terms:
            out.write(
                ",".join(map(str, [t, r, b, w, labels[a], labels[j], labels[l]])) + ";"
            )
    best = cap * 1_000_000
    cost = [
        (t, regions[r], q(w), a, j, l)
        for t, r, b, w, a, j, l in terms
        if w > 0 and r < k
    ]
    for perm in permutations(slots):
        total = 0
        for t, S, w, a, j, l in cost:
            x, y, z = (int(perm[b] in S) for b in (a, j, l))
            total += (
                w
                * (
                    x - x * y - x * z + y * z,
                    y - x * y - y * z + x * z,
                    z - x * z - y * z + x * y,
                    1 - x - y - z + x * y + x * z + y * z,
                )[t]
            )
            if total >= best:
                break
        best = min(best, total)
    txt = check_output([sys.argv[1], str(tmp), str(m), str(k), str(cap)], text=True)
    got = round(1_000_000 * float(txt.partition("lower bound ")[2].split()[0]))
    assert got == best, (m, i, k, got, best)
    return got


with TemporaryDirectory() as d:
    results = [
        case(m, i, Path(d) / "pool")
        for m in range(3, 9)
        for i in range(10 if m < 8 else 3)
    ]
    print(
        "All", len(results), "tests passed,", sum(r > 0 for r in results), "positive."
    )


# An independent test of the full low-slack completion search, with
# asymmetric objectives, partial fixes, non-chain regions and both sides.
def completion_case(m, side, folder):
    n = m + 2
    A, B = [
        [[rng.randrange(-7, 8) for _ in range(n)] for _ in range(n)] for _ in range(2)
    ]
    if rng.randrange(2):
        # Force the distance symmetry path, with directed, signed flows.
        dist = B if side else A
        for i in range(n):
            for j in range(i):
                dist[i][j] = dist[j][i]
    ids = rng.sample(range(n), n)
    cells = rng.sample(range(n), n)
    fixes = list(zip(ids[m:], cells[m:]))
    regions = [set(rng.sample(cells[:m], rng.randrange(1, m))) for _ in range(5)]
    terms = [
        (j % 4, rng.randrange(5), 0, rng.random() * 3, *rng.sample(ids[:m], 3))
        for j in range(16)
    ]
    k = rng.randrange(1, 6)
    cap = rng.randrange(1, 12)
    pool = folder / "pool"
    inst = folder / "qap.dat"
    with pool.open("w") as out:
        out.write("P1/%d/5/" % side)
        for s in regions:
            out.write(",".join(map(str, sorted(s))) + ";")
        out.write("/%d/" % len(terms))
        for t in terms:
            out.write(",".join(map(str, t)) + ";")
    with inst.open("w") as out:
        print(n, file=out)
        for matrix in [A, B]:
            for row in matrix:
                print(*row, file=out)

    def orient(i, j):
        return (i, j) if side else (j, i)

    spec = ",".join("%d:%d" % orient(i, j) for i, j in fixes)
    raw = check_output(
        [sys.argv[1], str(pool), str(m), str(k), str(cap), str(inst), spec], text=True
    )
    _, count, _, value, *_ = raw.splitlines()[-1].split()
    objs = []
    for perm in permutations(cells[:m]):
        p = dict(fixes + list(zip(ids, perm)))
        total = 0
        for t, r, _, w, i, j, l in terms:
            if r >= k:
                continue
            x, y, z = (int(p[b] in regions[r]) for b in (i, j, l))
            total += (
                q(w)
                * (
                    x - x * y - x * z + y * z,
                    y - x * y - y * z + x * z,
                    z - x * z - y * z + x * y,
                    1 - x - y - z + x * y + x * z + y * z,
                )[t]
            )
        if total < cap * 1000000:
            v = dict(orient(i, j) for i, j in p.items())
            objs.append(
                sum(A[i][j] * B[v[i]][v[j]] for i in range(n) for j in range(n))
            )
    assert int(count) == len(objs) and value == (str(min(objs)) if objs else "infinity")

    # Check a complete optimization (large target) and early GL pruning.
    for target in (10**12, rng.randrange(-100, 101)):
        for flags in ([], ["--within"]):
            out = check_output(
                [
                    sys.argv[1],
                    str(pool),
                    str(m),
                    str(k),
                    str(cap),
                    str(inst),
                    spec,
                    str(target),
                    "1",
                    "1",
                    *flags,
                ],
                text=True,
            )
            bound = float(out.splitlines()[-1].split()[3])
            optimum = min(objs, default=math.inf)
            assert min(optimum, target) <= bound <= optimum, (bound, optimum, target)


with TemporaryDirectory() as folder:
    for m in range(3, 8):
        for side in range(2):
            for _ in range(5):
                completion_case(m, side, Path(folder))
print("All 50 completion tests and 200 GL comparisons passed.")
