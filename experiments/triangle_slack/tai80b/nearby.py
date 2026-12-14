"""Check the Mac replays, project restricted witnesses and bound unrestricted swaps."""
from collections import Counter
from decimal import Decimal
import gzip
from itertools import combinations
import json
from math import ceil
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evidence import ROOT, fields, score
from two_groups import ROWS, check, combine, load, partition_bounds


def replay(target):
    with ZipFile(HERE / "full.zip") as full, ZipFile(HERE / "nearby.zip") as new:
        for name in ("pilot.par", "root.json", "inputs.sha256"):
            prior = name if name == "inputs.sha256" else "wide/" + name
            check(new.read(name) == full.read(prior), f"Changed {name}")
        root = json.loads(new.read("root.json"))
        records = {0: json.loads(full.read("wide/path.json"))}
        records.update({j: json.loads(new.read(f"6-{j}.json")) for j in (37, 51, 33, 19)})

    lines, cpu = {}, Counter()
    print("fix    next      first LB       CP 500    CP 750-1000 gain    exit LB      gap    CPU s    RC s")
    for j, data in records.items():
        fix = f"6:{j}"
        t, r = data["node"].split(), fields(data["rc"])
        _, first, cut, _, hist = data["dnn"].split(" | ")
        c = fields(cut)
        h = {int(k): Decimal(v) for k, v in (s.split(":") for s in hist.split()[1:])}
        check(data["settings"] == root["settings"] and data["objective"] is None and
              t[:3] == ["node", "1", fix] and r["fixes"] == fix and t[7] == "B" and
              Decimal(t[6]) == target + Decimal(".05") and t[9] in ("r11", "r9") and
              t[10] == "79" and data["children"] == 79, f"Unexpected replay {fix}")
        lines[j] = int(t[9][1:])
        if j:
            check(sorted(data["survivors"]) == sorted(f"{lines[j]}:{k}" for k in range(80) if k != j),
                  f"Incomplete frontier {fix}")
        check("iters 110 " in first and "warm 1 " in first and c["gaveup"] == "1" and
              c["iters"] == "1000" and sorted(h) == list(range(10, 1001, 10)) and
              round(Decimal(r["base"]), 4) == h[1000], f"Unexpected CP history {fix}")
        expected = dict(m=79, ready=1, parent_nodes=5000000, parent_leaves=0, child_nodes=79*20000,
                        child_leaves=0, child_limited=79, excluded=0, frozen_visits=100000,
                        frozen_hit=0, probe_hit=0, probe10=0, probe50=0)
        for step in (100, 250, 500, 750):
            expected.update({f"ready{step}": 1, f"probe{step}": 200000, f"leaves{step}": 0})
        check(all(int(r[k]) == v for k, v in expected.items()), f"Unexpected RC search {fix}")
        lb = Decimal(t[5])
        check(lb == Decimal(c["best"]) == round(Decimal(r["bound"]), 4) and
              lb in (h[1000], ceil(Decimal(r["base"])) + 100000), f"Unexpected RC stage {fix}")
        times = {k: float(r[k]) for k in ("cpu", "probe_cpu", "frozen_cpu")}
        print(f"{fix:<6} {t[9]:<4} {float(t[4]):12.0f} {h[500]:12.0f} {h[1000]-h[750]:14.0f}"
              f" {lb:14.0f} {target-lb:9.0f} {data['solver_cpu_s']:8.2f} {sum(times.values()):7.2f}")
        if j:
            cpu.update(times)
    total = sum(data["solver_cpu_s"] for j, data in records.items() if j)
    rc = sum(cpu.values())
    print(f"Four new nodes, {total:.3f} solver CPU s, RC {rc:.3f} s ({rc/total:.3%})")
    print(f"Frozen {cpu['frozen_cpu']:.3f}, live {cpu['probe_cpu']:.3f}, "
          f"exit and screening {cpu['cpu']:.3f} s. All 316 survived.")
    return lines


def swap(a, b, i, j, x, y):
    """Exact extrema of the objective change when i:x,j:y become i:y,j:x."""
    n = len(a)
    rows, cols = np.delete(np.arange(n), [i, j]), np.delete(np.arange(n), [x, y])
    flow = b + b.T
    u, v = (a[i] - a[j])[rows], (flow[y] - flow[x])[cols]
    bounds = []
    for order in (np.argsort(v)[::-1], np.argsort(v)):
        p = np.empty(n, dtype=int)
        p[i], p[j] = x, y
        p[rows[np.argsort(u)]] = cols[order]
        q = p.copy()
        q[i], q[j] = y, x
        diff = (a * (b[np.ix_(q, q)] - b[np.ix_(p, p)])).sum()
        check(diff == np.sort(u) @ v[order], "Swap mismatch on full objective")
        bounds.append(int(diff))
    return bounds


def historical():
    """Compare nodes in two completed tai60b subtrees with matching extra fixes."""
    target = score("tai60b")
    cutoff = Decimal(target) + Decimal(".05")
    n, *data = map(int, (ROOT / "qaplib/tai60b.dat").read_text().split())
    a, b = np.array(data, dtype=np.int64).reshape(2, n, n)
    check((a == a.T).all() and not a.diagonal().any(), "Expected symmetric distances")
    u = a[44] - a[43]
    f = b + b.T
    v = f[58] - f[45]
    pair = {"44:45,43:58": {}, "44:58,43:45": {}}
    cpu = 0
    with gzip.open(ROOT / "infra/phase1/runs/tai60b-live/nodes.txt.gz", "rt") as stream:
        for t in map(str.split, stream):
            if not t or t[0] != "node":
                continue
            cpu += float(t[11])
            fixes = t[2].split(",")
            prefix = ",".join(fixes[:2])
            if prefix in pair:
                key = tuple(sorted(tuple(map(int, s.split(":"))) for s in fixes[2:]))
                check(key not in pair[prefix], "Repeated node")
                pair[prefix][key] = t

    left, right = pair.values()
    matched = left.keys() & right.keys()
    print(f"\ntai60b-live, {cpu/3600:.2f} node CPU h, {len(matched)} pairs with identical extra fixes")
    for prefix, tree in pair.items():
        total = sum(float(t[11]) for t in tree.values())
        common = sum(float(tree[k][11]) for k in matched)
        print(f"{prefix} {len(tree)} nodes, {total/3600:.2f} CPU h, matched {common/3600:.2f} h")

    both = [k for k in matched if left[k][7] == right[k][7] == "B"]
    print(f"{len(both)} branched on both sides, {sum(left[k][9] == right[k][9] for k in both)} on the same line")
    passed_pairs = set()
    for sign, (prefix, tree) in zip((1, -1), pair.items()):
        eligible = passed = 0
        for key in matched:
            best = max(Decimal(s) for s in tree[key][3:6] if s != "-")
            # Strict diagnostic against the original cutoff, with room for trace rounding.
            fixed = sum(u[i]*v[j] for i, j in key)
            rows = np.delete(u, [44, 43] + [i for i, _ in key])
            cols = np.delete(v, [45, 58] + [j for _, j in key])
            minimum = sign*fixed + np.sort(sign*rows) @ np.sort(cols)[::-1]
            check(minimum < 0, "A transfer can improve the scalar bound here")
            if best <= cutoff + Decimal(".001"):
                continue
            eligible += 1
            if best + int(minimum) > cutoff + Decimal(".001"):
                check(left[key][7] == right[key][7] == "D", "New transfer beyond first solve")
                passed_pairs.add(key)
                passed += 1
        print(f"From {prefix}, scalar transfer above initial cutoff {passed}/{eligible}")
    print(f"Passes cover {len(passed_pairs)} distinct pairs, all closed on the first solve")


def main():
    target, places, fixed, linear, d, f, (a, b, ref) = load()
    lines = replay(target)
    print("\nRestricted enumeration at +0.05%, 64 assignments fixed")
    limit = target // 2000
    _, lower = partition_bounds(places, fixed, linear, d, f)
    check(lower[:-1].min() > target + limit, "Need other partitions")
    joint, x, *_ = combine(linear, d, f, limit)
    # x maps labels to rows of the first group. Count every second-group completion.
    indices, _ = np.nonzero(joint <= limit)
    p = places[np.argsort(x[indices], axis=1)]
    root = p[:, list(ROWS).index(6)]
    check(set(root) == set(lines), "Missing replay")
    counts = {}
    for col, row in lines.items():
        found = Counter(p[root == col, list(ROWS).index(row)].tolist())
        counts[col] = found
        print(f"6:{col} ({sum(found.values())})", *(f"{row}:{k}={v}" for k, v in found.most_common()))
    print(f"{len(p)} permutations, {sum(map(len, counts.values()))} occupied grandchildren")
    print("\nUnrestricted delta, second minus first. Counts still refer to restricted permutations.")
    for x, y in combinations(lines, 2):
        j = lines[x]
        if j == lines[y]:
            lo, hi = swap(a, b, 6, j, x, y)
            count = counts[x][y] + counts[y][x]
            print(f"6:{x}, {j}:{y} -> 6:{y}, {j}:{x}   [{lo:+,}, {hi:+,}]   {count}/{len(p)}")
    q = ref.copy()
    q[6], q[11] = ref[11], ref[6]
    print(f"Swapping 6 and 11 in the reference costs {(a*b[np.ix_(q,q)]).sum()-target:+,}")


if __name__ == "__main__":
    main()
    historical()
