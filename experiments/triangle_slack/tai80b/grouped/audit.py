"""Recompute the root readouts from the recorded masks, bounds and traces."""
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


def wide_root():
    """Compare the matched Mac masks. Only the hashes and records travel here."""
    import gzip
    import json
    from itertools import islice

    with ZipFile(HERE.parent / "full.zip") as z:
        root = json.loads(z.read("wide/root.json"))
    data = json.loads((HERE / "c25.json").read_text())
    plan = data["plan"]
    assert plan["warm"] == root["warm_sha256"] and plan["state"] == root["frontier_sha256"]
    assert plan["revision"] == "b50b6aad880860f97ee15fbe44139088661f36be"
    # Source used by the Mac replay at 3f099b47, before non-root support.
    assert plan["code"] == "77e13d7a2be102e5bce2c6164a329ec8672793b6243ab9a08347cc197fc7395c"
    base, cutoff = map(float, root["node"].split()[5:7])
    assert plan["column"] == 25 and plan["iterations"] == 200 and cutoff == plan["cutoff"]
    assert plan["groups"]["geo"] == list(range(3, 13)) + list(range(33, 43))
    bounds = {}
    for tag in ("geo", "mass"):
        rec = data["records"][tag]
        lines = [s.split() for s in rec["output"].splitlines()]
        g, = (s for s in lines if s[0] == "group")
        assert g[1:5] == [tag, "25", "20", "200"] and g[6:8] == ["0", "11669"]
        lb = float(g[5])
        m = [x for x in lines if x[0] == "member"]
        assert len(m) == 20 and all(x[1] == tag and x[3] == "25" for x in m)
        b = bounds[tag] = {int(x[2]): float(x[4]) for x in m}
        assert len(b) == 20 and sorted(b) == plan["groups"][tag]
        assert all(0 <= i < 80 and lb <= v <= cutoff for i, v in b.items())
        print("c25", tag, "CPU", g[8], "gain", lb-base, "gap", cutoff-lb,
              "recovered %.2f%%" % (100*(lb-base)/(cutoff-base)), "best gap", cutoff-max(b.values()))
    common = bounds["geo"].keys() & bounds["mass"].keys()
    delta = [bounds["geo"][i] - bounds["mass"][i] for i in common]
    print("c25 shared", sorted(common), "member gain range", min(delta), max(delta))

    # An explicit feasible assignment for one of the control's members.
    with gzip.open(HERE.parent / "c7-pool.txt.gz", "rt") as f:
        p = list(map(int, next(islice(f, 10556, None)).split()))
    assert sorted(p) == list(range(80)) and p[13] == 25 and 29 in bounds["mass"]
    p[13], p[29] = p[29], p[13]
    x = list(map(int, (HERE.parents[3] / "qaplib/tai80b.dat").read_text().split()))
    assert sum(x[1+80*i+j] * x[6401+80*p[i]+p[j]] for i in range(80) for j in range(80)) == 819232383


def tight_root():
    """Reconstruct the four screens before looking at the child outcomes."""
    import sys
    sys.path.insert(0, str(HERE))
    from design import clusters, diag

    d = HERE / "tai40b"
    with ZipFile(HERE.parents[1] / "child_witness/tai40b-warm-root.zip") as z:
        state = read(z, "tai40b-warm-root/root.state")
        y = diag(z.read(next(name for name in z.namelist() if "/warm/" in name)), 40)
    active = [int(x[28]) for x in state if x[0] == "node"]
    assert len(set(active)) == len(active) == 13
    order = sorted(active, key=lambda j: (y[23, j], j))
    x = list(map(int, (HERE.parents[3] / "qaplib/tai40b.dat").read_text().split()))
    blocks = clusters([x[1+i*40:41+i*40] for i in range(40)])
    geo = [j for j in order if 23 not in max(blocks, key=lambda b: sum(y[i, j] for i in b))]
    draws = {"geo": geo, "mass": order[:len(geo)], "half": order[:6], "rest": order[:-1]}
    requests = [s.split() for s in (d / "arms.txt").read_text().splitlines()]
    assert requests == [[f"row-{k}", "23", "200", "0", *map(str, sorted(v))] for k, v in draws.items()]
    cutoff = 637250948.05
    geo_trial = {}
    for file, arms in [("probes.txt", draws), ("serial.txt", {"geo": geo})]:
        lines = [s.split() for s in (d / file).read_text().splitlines()]
        for k, ids in arms.items():
            tag = "row-" + k
            g, = (x for x in lines if x[:2] == ["group", tag])
            m = [x for x in lines if x[:2] == ["member", tag]]
            assert sorted(int(x[3]) for x in m if x[2] == "23") == sorted(ids)
            assert g[2:4] == ["23", str(len(ids))] and 0 < int(g[4]) <= 200 and g[7] == "3346"
            assert sum(float(x[4]) > cutoff for x in m) == int(g[6]) == (4 if k == "geo" else 0)
            assert (float(g[5]) > cutoff) == (k == "geo")
            if k == "geo":
                geo_trial[file] = g
            print(file, tag, "steps", g[4], "slack", float(g[5])-cutoff, "CPU", g[8])
    nodes = [s.split() for s in (d / "direct.node").read_text().splitlines()]
    assert sorted(x[2] for x in nodes) == sorted(f"23:{j}" for j in geo)
    assert all(x[7] == "D" and float(x[6]) == cutoff for x in nodes)
    assert geo_trial["probes.txt"][:-1] == geo_trial["serial.txt"][:-1]
    cost = float(geo_trial["serial.txt"][8])
    saved = cpu(nodes) - cost
    print("r23 direct CPU", cpu(nodes), "saved CPU", saved, "%.2f%%" % (100*saved/cpu(nodes)))


def main():
    wide_root()
    tight_root()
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
