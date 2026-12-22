"""Enumerate a restricted neighborhood of each published permutation, without the solver."""
from collections import Counter
from math import factorial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def explore(name, row, radius=200):
    n, *data = map(int, (ROOT / "qaplib" / f"{name}.dat").read_text().split())
    m, value, *p = map(int, (ROOT / "QAPSOLN" / f"{name}.sln").read_text().split())
    p = [j - 1 for j in p]
    if m != n or sorted(p) != list(range(n)) or len(data) != 2*n*n:
        raise ValueError("Invalid reference or input")
    a, b = ([data[i*n:(i+1)*n] for i in range(start, start+n)] for start in (0, n))

    def score(q):
        return sum(a[i][j] * b[x][y] for i, x in enumerate(q) for j, y in enumerate(q))

    if score(p) != value:
        raise ValueError("Reference objective mismatch")
    near = sorted((i for i in range(n) if a[row][i] <= radius), key=a[row].__getitem__)
    far = sorted(set(range(n)) - set(near))
    if not 1 < len(near) <= 10 or near[0] != row:
        raise ValueError("Unexpected neighborhood size or order")
    places = tuple(p[i] for i in near)
    fixed = sum(a[i][j]*b[p[i]][p[j]] for i in far for j in far)
    # Charge each ordered pair once, even when the flow matrix is asymmetric.
    single = [{x: a[i][i]*b[x][x] + sum(a[i][j]*b[x][p[j]] + a[j][i]*b[p[j]][x]
                                        for j in far) for x in places} for i in near]
    best = {}
    chosen = []
    counts = [0, 0, 0]
    thresholds = [value + value//k for k in (2000, 1000, 500)]
    allocations = [Counter() for _ in thresholds]
    leaves = 0

    def visit(remaining, cost):
        nonlocal leaves
        depth = len(chosen)
        i = near[depth]
        for x in remaining:
            total = cost + single[depth][x]
            for j, y in zip(near, chosen):
                total += a[i][j]*b[x][y] + a[j][i]*b[y][x]
            chosen.append(x)
            if len(remaining) > 1:
                visit(remaining - {x}, total)
            else:
                leaves += 1
                for t, limit in enumerate(thresholds):
                    if total <= limit:
                        counts[t] += 1
                        allocations[t].update(zip(near, chosen))
                if chosen[0] not in best or total < best[chosen[0]][0]:
                    best[chosen[0]] = total, tuple(chosen)
            chosen.pop()

    visit(set(places), fixed)
    if leaves != factorial(len(near)) or set(best) != set(places):
        raise ValueError("Incomplete enumeration")
    print(f"{name}  rows {near}  {leaves:,} permutations")
    print("At most 0.05%, 0.10%, 0.20% above reference (including reference)", *counts)
    print("fix    swap delta    best delta   changed assignments")
    for x, (cost, assignments) in sorted(best.items(), key=lambda item: item[1]):
        q = p.copy()
        for i, y in zip(near, assignments):
            q[i] = y
        if sorted(q) != list(range(n)) or q[row] != x or score(q) != cost:
            raise ValueError("Invalid witness")
        swapped = p.copy()
        j = p.index(x)
        swapped[row], swapped[j] = p[j], p[row]
        changes = " ".join(f"{i}:{q[i]}" for i in near if p[i] != q[i])
        print(f"{row}:{x:<3} {score(swapped)-value:12,} {cost-value:13,}   {changes or '-'}")
    if name == "tai80b":
        q = p.copy()
        j = p.index(1)
        q[row], q[j] = q[j], q[row]
        print(f"First off-path child {row}:1, swap delta {score(q)-value:,}")
        print("Children occupied at 0.05%, 0.10%, 0.20% and split at 0.05% (child=count)")
        for side, indices in (("r", near), ("c", places)):
            for i in indices:
                splits = []
                for cells, count in zip(allocations, counts):
                    pairs = cells.items() if side == "r" else (((b, a), c) for (a, b), c in cells.items())
                    split = {b: c for (a, b), c in pairs if a == i}
                    if sum(split.values()) != count:
                        raise ValueError("Incomplete partition")
                    splits.append(split)
                detail = " ".join(f"{j}={c}" for j, c in sorted(splits[0].items()))
                print(f"{side}{i:<3}", *(f"{len(s):2}" for s in splits), " ", detail)


if __name__ == "__main__":
    explore("tai60b", 44)
    explore("tai80b", 6)
