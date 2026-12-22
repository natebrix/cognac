"""Check forced rows and columns against the original lifted permutation costs."""

import json
import subprocess
import sys
from itertools import permutations
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory


def check(binary, cache, m, line, matrix, goal, shift, flow, dist, constant, unary):
    def flat(a):
        return " ".join(str(x) for row in a for x in row) + "\n"

    def run(payload, *args):
        text = (
            f"{m} {shift} {goal} 0\n"
            + flat(flow)
            + flat(dist)
            + payload
            + f"{constant}\n"
            + flat(unary)
        )
        output = subprocess.check_output(
            [binary, "--line", line, *args], input=text, text=True, timeout=10
        )
        return [json.loads(s) for s in output.splitlines()]

    rows = run(flat(matrix), "--save", cache)
    assert rows == run(cache.read_text(), "--cached")
    assert len(rows) == m
    idx = int(line[1:])
    for k, row in enumerate(rows):
        cell, obj = (idx, k) if line[0] == "r" else (k, idx)
        assert (row["cell"], row["object"]) == (cell, obj)
    return rows


def verify(binary, cache):
    def zeros(n):
        return [[0] * n for _ in range(n)]

    # Cycle (1,2,3,0) costs exactly 256 ticks. Swapping the first two
    # images costs 257. Forcing object 0 to cell 0 displaces object 3.
    a = zeros(17)
    for i, options in enumerate([{0, 1, 2}, {1, 2}, {3}, {0}]):
        for j in range(4):
            if j not in options:
                a[0][1 + 4 * j + i] = 257
    for x in (5, 9):
        a[x][15], a[15][x] = 128, 128 + (x == 9)
    for constant, cycle in [(1, "open"), (2, "search")]:
        for line, expected in [
            ("c0", ["outer_lap", cycle, "pair_lap", "outer"]),
            ("r1", [cycle, "search", "outer", "outer"]),
        ]:
            rows = check(
                binary, cache, 4, line, a, 2, 0, zeros(4), zeros(4), constant, zeros(4)
            )
            assert [r["decision"] for r in rows] == expected, rows

    # Test both orientations, signed costs, a fixed contribution and the
    # linear term from earlier fixes. Count all surviving leaves directly.
    rng = Random(29013)

    def draw(n, scale):
        return [[rng.randint(-scale, scale) for _ in range(n)] for _ in range(n)]

    for m in range(2, 7):
        for trial in range(4):
            flow, dist, unary = draw(m, 4), draw(m, 3), draw(m, 7)
            a = draw(m * m + 1, 151)
            goal, shift, constant = (rng.randint(-5, 5) for _ in range(3))
            p = rng.sample(range(m), m)
            used = [0] + [1 + cell * m + i for i, cell in enumerate(p)]
            cap = (goal - 1 - shift) * 256
            a[0][0] += cap - sum(a[x][y] for x in used for y in used)
            line = "rc"[trial % 2] + str(rng.randrange(m))
            rows = check(
                binary, cache, m, line, a, goal, shift, flow, dist, constant, unary
            )
            idx = int(line[1:])
            survivors = [[] for _ in rows]
            for p in permutations(range(m)):
                used = [0] + [1 + cell * m + i for i, cell in enumerate(p)]
                if sum(a[x][y] for x in used for y in used) > cap:
                    continue
                cost = constant + sum(unary[i][j] for i, j in enumerate(p))
                cost += sum(
                    flow[i][j] * dist[x][y]
                    for i, x in enumerate(p)
                    for j, y in enumerate(p)
                )
                survivors[p.index(idx) if line[0] == "r" else p[idx]].append(cost)
            for row, costs in zip(rows, survivors):
                assert row["leaves"] == len(costs)
                assert row["decision"] != "limit"
                assert (row["decision"] == "open") == any(c < goal for c in costs)

    # Each of the first eight children has 8! leaves. Hitting the cap
    # proves nothing, and the last child must still get its own test.
    a = zeros(82)
    a[0][81] = 257
    rows = check(binary, cache, 9, "c8", a, 2, 0, zeros(9), zeros(9), 2, zeros(9))
    assert [(r["decision"], r["nodes"]) for r in rows] == [("limit", 20000)] * 8 + [
        ("outer", 0)
    ]
    print("Passed 25 raw and cached line checks, including 20 exhaustive comparisons.")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to keep verification enabled.")
    with TemporaryDirectory() as tmp:
        verify(sys.argv[1], Path(tmp) / "cache")
