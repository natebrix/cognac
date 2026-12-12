"""Check a residual-search executable by enumerating assignments of cells to objects.

Usage: python3 check_residual.py /path/to/executable
The artificial residuals need not lower-bound the independently drawn objectives.
"""

import json
import subprocess
import sys
from itertools import permutations
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory


def enumerate_costs(flow, distance, triangles, matrix):
    m = len(flow)
    for cells in permutations(range(m)):
        # A complete lifted permutation has a 1 at each of these positions.
        ones = [0] + [1 + u * m + i for i, u in enumerate(cells)]
        residual = sum(matrix[r][s] for r in ones for s in ones)
        for t, mask, a, b, c, weight in triangles:
            x, y, z = ((mask >> cells[i]) & 1 for i in (a, b, c))
            slack = (
                x - x * y - x * z + y * z,
                y - x * y - y * z + x * z,
                z - x * z - y * z + x * y,
                1 - x - y - z + x * y + y * z + x * z,
            )
            residual += weight * slack[t]
        cost = sum(
            flow[i][j] * distance[u][v]
            for i, u in enumerate(cells)
            for j, v in enumerate(cells)
        )
        yield residual, cost


def verify(binary):
    rng = Random(274651)
    counts = {"empty": 0, "all": 0, "partial": 0}
    improved = 0

    def check(label, flow, distance, triangles, matrix, offset, goal, boundary=None):
        nonlocal improved
        scores = list(enumerate_costs(flow, distance, triangles, matrix))
        limit = (goal - 1 - offset) * 256
        if boundary is not None:
            # Move an actual permutation to the boundary using only the constant.
            delta = limit - sorted(scores)[boundary][0]
            matrix[0][0] += delta
            scores = [(r + delta, c) for r, c in scores]
        survivors = [cost for score, cost in scores if score <= limit]
        expected = min([goal] + survivors)
        counts[
            "empty"
            if not survivors
            else "all"
            if len(survivors) == len(scores)
            else "partial"
        ] += 1
        improved += expected < goal
        rows = [
            (len(flow), offset, goal, len(triangles)),
            *flow,
            *distance,
            *triangles,
            *matrix,
        ]
        data = "".join(" ".join(map(str, row)) + "\n" for row in rows)
        run = subprocess.run(
            [binary],
            input=data,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        if run.returncode:
            raise RuntimeError(f"{label} exited {run.returncode}: {run.stderr}")
        actual = json.loads(run.stdout)["bound"]
        if actual != expected:
            raise AssertionError(
                f"{label}: got {actual}, expected {expected}, "
                f"{len(survivors)}/{len(scores)} survive\n{data}"
            )

    # A unique minimizing permutation different from its inverse. Moving its
    # score one tick across the cutoff must change the answer.
    cells = [1, 3, 0, 2]
    flow = [[(i + 1) * (i == j) for j in range(4)] for i in range(4)]
    dist = [[-(cells.index(i) + 1) * (i == j) for j in range(4)] for i in range(4)]
    for offset, goal in [(0, 1), (1, 1), (-100, -31), (-100, -30)]:
        check(
            f"constant {offset}, {goal}",
            flow,
            dist,
            [],
            [[0] * 17 for _ in range(17)],
            offset,
            goal,
        )
    r, s = 1 + 4 * cells[0], 1 + 4 * cells[2] + 2
    for u, v in [(0, 0), (0, r), (r, 0), (s, s), (r, s), (s, r)]:
        for delta in (-1, 0, 1):
            mat = [[0] * 17 for _ in range(17)]
            mat[u][v] = -512 + delta
            check(f"entry {u},{v}, {delta}", flow, dist, [], mat, 2, 1)
    for t in range(4):
        mask = 1 << cells[t]
        for complement in (0, 15):
            for delta in (-1, 0, 1):
                mat = [[0] * 17 for _ in range(17)]
                cuts = [
                    (t, mask ^ complement, 0, 1, 2, 256 + delta),
                    (t, mask, 0, 1, 2, 256),
                ]
                check(
                    f"triangle {t}, {complement}, {delta}", flow, dist, cuts, mat, -2, 1
                )

    def draw(n, span):
        return [[rng.randint(-span, span) for _ in range(n)] for _ in range(n)]

    for m in range(3, 8):
        for trial in range(16):
            flow, dist = draw(m, 9), draw(m, 13)
            if trial % 3 == 0:
                for i in range(m):
                    for j in range(i):
                        dist[i][j] = dist[j][i]
            mat = draw(m * m + 1, 0 if trial % 5 == 0 else 1537)
            cuts = [
                (
                    k % 4,
                    rng.randrange(1, (1 << m) - 1),
                    *rng.sample(range(m), 3),
                    rng.choice([0, 1, 256, rng.randrange(8192)]),
                )
                for k in range([0, 4, 17, 31][trial % 4])
            ]
            check(
                f"random {m}, {trial}",
                flow,
                dist,
                cuts,
                mat,
                rng.randint(-60, 60),
                rng.randint(-70, 120),
                [None, 0, -1, 2][trial // 4],
            )
    print(
        f"Passed {sum(counts.values())} exhaustive comparisons {counts}, "
        f"{improved} with bound below goal."
    )


def verify_max_size(binary):
    # The only affordable unary assignments form a 50-cycle and the same
    # cycle with its last two images swapped. Each inner LAP still costs zero.
    m = 50
    size = m * m + 1

    def label(obj, cell):
        return 1 + cell * m + obj

    rows = [["0"] * m for _ in range(2 * m)]
    rows[48][49] = "1"  # flow
    rows[m + 49][0] = "1"  # distance, so the swap wins if admitted
    header = "50 0 2 0\n" + "".join(" ".join(r) + "\n" for r in rows)
    unary = ["0"] + ["257"] * (size - 1)
    for i in range(m):
        unary[label(i, (i + 1) % m)] = "0"
    unary[label(48, 0)] = unary[label(49, 49)] = "0"
    matrix = ["0 " * size] * size
    matrix[0] = " ".join(unary) + "\n"
    # The cycle lands exactly on the 256-tick boundary. Both directions
    # must be charged to exclude the swap, which misses by a single tick.
    for a, b, reverse in [(49, 0, 128), (0, 49, 129)]:
        r, s = label(48, a), label(49, b)
        for u, v, w in [(r, s, 128), (s, r, reverse)]:
            row = ["0"] * size
            row[v] = str(w)
            matrix[u] = " ".join(row) + "\n"

    def check(payload, args, expected):
        out = subprocess.check_output(
            [binary, *args], input=header + payload, text=True, timeout=30
        )
        result = json.loads(out)
        if (result["gl"], result["bound"], result["leaves"]) != expected:
            raise AssertionError(f"m=50 {args}: {result}, expected {expected}")

    with TemporaryDirectory() as tmp:
        saved = Path(tmp) / "costs"
        check("".join(matrix), ["--save", saved], (0, 1, 1))
        check(saved.read_text(), ["--cached"], (0, 1, 1))
        check(saved.read_text(), ["--cached", "--outer"], (0, 0, 2))
    print("Passed m=50 boundary, cache replay and outer-only control.")


if __name__ == "__main__":
    executable = Path(sys.argv[1]).resolve()
    verify(executable)
    verify_max_size(executable)
