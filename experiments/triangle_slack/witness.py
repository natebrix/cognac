"""Direct zero-penalty witnesses on the Taillard cases, independent of search."""

from pathlib import Path
import csv

HERE = Path(__file__).resolve().parent
repo = HERE.parents[1]
with (HERE / "cases.csv").open() as f:
    for c in csv.DictReader(f):
        name = c["name"]
        if not name.startswith("tai") or not c["budgets"]:
            continue
        n, opt, *p = map(
            int, (repo / "QAPSOLN" / (c["instance"] + ".sln")).read_text().split()
        )
        p = [v - 1 for v in p]
        if name == "tai30b_off":
            p[26], p[29] = p[29], p[26]
        if name == "tai35b_f3":
            # First zero-cost tuple from the minimum-only run at cap 10000.
            # Assign objects in descending order within indistinguishable cells.
            p = [
                4,
                13,
                2,
                11,
                10,
                0,
                21,
                7,
                8,
                17,
                1,
                9,
                19,
                16,
                29,
                32,
                18,
                31,
                12,
                26,
                28,
                5,
                3,
                33,
                20,
                23,
                27,
                30,
                22,
                24,
                25,
                34,
                6,
                14,
                15,
            ]
        assert sorted(p) == list(range(n))
        if c["fixes"] != "-":
            for pair in c["fixes"].split(","):
                i, j = map(int, pair.split(":"))
                assert p[i] == j
        size, *a = map(
            int, (repo / "qaplib" / (c["instance"] + ".dat")).read_text().split()
        )
        assert size == n and len(a) == 2 * n * n
        obj = sum(
            a[i * n + j] * a[n * n + p[i] * n + p[j]]
            for i in range(n)
            for j in range(n)
        )
        fields = (HERE / "data" / (name + ".pool")).read_text().strip().split("/")
        assert fields[1] == "0"
        regions = [set(map(int, s.split(","))) for s in fields[3].split(";") if s]
        for term in fields[5].split(";"):
            if not term:
                continue
            t, r, _, mu, *ids = term.split(",")
            bits = [
                (p.index(int(j)) in regions[int(r)]) ^ (int(t) == i)
                for i, j in enumerate(ids)
            ]
            assert len(set(bits)) == 2 or float(mu) == 0
        print(
            name,
            "objective",
            obj,
            "excess over optimum",
            obj - opt,
            "weighted triangle slack 0",
        )
