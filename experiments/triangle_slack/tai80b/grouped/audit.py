"""Recompute the small-root readout from the recorded masks, bounds and traces."""
from collections import Counter
from math import isfinite
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def read(z, name):
    return [s.split() for s in z.read(name).decode().splitlines() if s.strip()]


def groups(z, n, run, ref, cutoff):
    base = f"n{n}/{run}"
    records = read(z, base + ".txt")
    result = {}
    for tag, line, budget, _, *ids in read(z, base):
        cells = {(line, i) if tag.startswith("row-") else (i, line) for i in ids}
        members = [x for x in records if x[:2] == ["member", tag]]
        assert len(members) == len(ids) == len(cells)
        assert {(x[2], x[3]) for x in members} == cells
        g, = (x for x in records if x[:2] == ["group", tag])
        assert g[2] == line and int(g[3]) == len(ids) and 0 < int(g[4]) <= int(budget)
        assert isfinite(float(g[5])) and int(g[7]) > 0 and float(g[8]) > 0
        for _, _, i, j, lb in members:
            assert isfinite(float(lb)) and float(lb) >= float(g[5])
            if ref[int(i)] == int(j):
                assert float(lb) <= cutoff
        assert sum(float(x[4]) > cutoff for x in members) == int(g[6])
        assert tag not in result
        result[tag] = g
    assert len(result) == sum(x[0] == "group" for x in records)
    return result


def nodes(z, line):
    rows = read(z, f"n30/{line}.node")
    data = {x[2]: x for x in rows}
    assert len(data) == len(rows)
    assert Counter(x[5] for x in read(z, f"n30/{line}.dnn")) == Counter(data.keys())
    assert all(x[:2] == ["node", "1"] and float(x[6]) == 637117113.05 for x in rows)
    print(line, Counter(x[7] for x in rows), "grandchildren",
          sum(int(x[10]) for x in rows if x[7] == "B"), "CPU s", round(cpu(rows), 6))
    return data


def cpu(rows):
    return sum(float(x[-1]) for x in rows)


def compare(z, probes):
    assert set(nodes(z, "r22")) == {f"22:{j}" for j in range(30)}
    for tag, j in [("2-geo", 19), ("3-geo", 12)]:
        baseline = nodes(z, f"c{j}")
        assert set(baseline) == {f"{i}:{j}" for i in range(30)}
        removed = {f"{x[2]}:{x[3]}" for x in read(z, "n30/combined200.txt")
                   if x[:2] == ["member", tag] and float(x[4]) > 637117113.05}
        assert all(baseline[key][7] in ("D", "C") for key in removed)
        control = {f"{x[2]}:{x[3]}" for x in read(z, "n30/combined200.txt")
                   if x[:2] == ["member", tag.replace("geo", "mass")]}
        counts = Counter(baseline[k][7] for k in removed)
        assert counts == Counter(baseline[k][7] for k in control)
        print("  overlap", len(removed & control), "same mix", counts)
        charge = float(probes[tag][-1])
        saved = cpu(baseline[k] for k in removed) - charge
        print("  removed", len(removed), "net CPU s", round(saved, 6),
              "saving %.2f%%" % (100 * saved / cpu(baseline.values())))
        if j == 19:
            kept = nodes(z, "c19kept")
            assert set(kept) == set(baseline) - removed
            assert all(x[:-1] == baseline[k][:-1] for k, x in kept.items())
            print("  retained replay plus probe", round(cpu(kept.values()) + charge, 6))


def main():
    with ZipFile(HERE / "small.zip") as z:
        times = [0., 0.]
        hits = [0, 0]
        improved = 0
        for n in (25, 30, 35):
            sol = HERE.parents[3] / "QAPSOLN" / f"tai{n}b.sln"
            size, best, *perm = map(int, sol.read_text().split())
            assert size == n and sorted(perm) == list(range(1, n + 1))
            ref = [i - 1 for i in perm]
            cutoff = best + .05
            assert float(read(z, f"n{n}/trace")[0][6]) == cutoff
            for run in ("groups", "row", "handoff", "combined", "combined200", "long", "extend"):
                if f"n{n}/{run}" not in z.namelist():
                    continue
                out = groups(z, n, run, ref, cutoff)
                if run == "handoff":
                    times[1] += cpu(out.values())
                if run == "combined200":
                    compare(z, out)
                print(n, run, "geo/mass", *(sum(int(v[6]) for k, v in out.items()
                                                  if k.endswith(s)) for s in ("geo", "mass")))
            children = [x for x in read(z, f"n{n}/handoff.txt") if x[0] == "child"]
            bounds = {}
            for _, tag, i, j, arm, _, lb, t in children:
                times[int(arm)] += float(t)
                hits[int(arm)] += float(lb) > cutoff
                bounds.setdefault((tag, i, j), {})[arm] = float(lb)
            assert len(children) == 2 * len(bounds)
            improved += sum(x["1"] > x["0"] for x in bounds.values())
        print("parent vs group", times, "hits", hits, "higher", improved)


if __name__ == "__main__":
    main()
