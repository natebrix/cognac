"""Read archived records and recompute integer QAP objectives. No solver or network access."""
from decimal import Decimal
import gzip
import hashlib
import json
from math import ceil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def score(name):
    n, *data = map(int, (ROOT / "qaplib" / f"{name}.dat").read_text().split())
    m, value, *p = map(int, (ROOT / "QAPSOLN" / f"{name}.sln").read_text().split())
    if m != n or len(data) != 2*n*n or sorted(p) != list(range(1, n+1)):
        raise ValueError(f"Invalid instance or permutation for {name}")
    result = sum(data[n*i+j] * data[n*n+n*(x-1)+(y-1)]
                 for i, x in enumerate(p) for j, y in enumerate(p))
    if result != value:
        raise ValueError(f"{name} scored {result}, file reports {value}")
    return value


def history(run):
    path = ROOT / "experiments/bound_lab/tai80b_2d/runs" / run / "live.txt"
    return {int(it): (Decimal(lb), Decimal(t)) for _, it, lb, _, t in
            map(str.split, path.read_text().splitlines())}


def check_short():
    def fields(record):
        t = record.split()
        return dict(zip(t[::2], t[1::2]))

    data = json.loads((HERE / "short.json").read_text())
    old, new, path = (data[k] for k in ("control", "wide", "path"))
    if (old["node"].split()[:-1] != new["node"].split()[:-1] or
            any(old[k] != new[k] for k in ("frontier_sha256", "warm_sha256", "warm_bytes"))):
        raise ValueError("Short root outputs disagree")
    _, _, *perm = map(int, (ROOT / "QAPSOLN/tai80b.sln").read_text().split())
    i, j = map(int, path["node"].split()[2].split(":"))
    if perm[i] != j + 1 or new["node"].split()[9] != f"c{j}":
        raise ValueError("Wrong reference child")
    for row, m in ((new, 80), (path, 79)):
        r = fields(row["rc"])
        if (int(r["m"]) != m or r["ready"] != "1" or int(r["parent_nodes"]) != 25000
                or int(r["child_limited"]) != m or int(r["child_nodes"]) != m * 1000
                or int(r["excluded"]) or row["children"] != m or int(r["parent_leaves"])):
            raise ValueError(f"Unexpected short search at {m} free")
        cost = sum(float(r.get(k, 0)) for k in ("cpu", "frozen_cpu", "probe_cpu"))
        print(f"{m} free, {row['solver_cpu_s']:.2f} node CPU s including {cost:.2f} RC s")
    r = fields(path["rc"])
    if r["frozen_ready"] != "1" or r["ready10"] != "1" or r["frozen_hit"] != "0" or r["probe_hit"] != "0":
        raise ValueError("Expected two unsuccessful warm probes")
    base = float(r["base"])
    steps, remainder = divmod(int(r["bound"]) - ceil(base) - 100000, 50000)
    if remainder or steps < 0 or float(path["node"].split()[5]) != int(r["bound"]):
        raise ValueError("Bound inconsistent with completed stages")
    print(f"Warm child completed {1+steps} stages, gain {int(r['bound']) - base:,.2f}")


def main():
    regions = (HERE / "tai80b.comb7.txt").read_bytes()
    if hashlib.sha256(regions).hexdigest() != "700e9a714b0eaf2c71ea3434f037c5038bcd25cd13b78633cdc152f34d5d1fea":
        raise ValueError("Different comb7 file")
    with gzip.open(ROOT / "infra/phase1/runs/tai60b-261205/nodes.txt.gz", "rt") as f:
        lb60 = Decimal(next(row.split()[5] for row in f if row.startswith("node 0 - ")))
    comb, wide = history("root80"), history("l4t7")
    lb80 = max(lb for lb, _ in comb.values())
    gaps = []
    for name, lb in (("tai60b", lb60), ("tai80b", lb80)):
        value = score(name)
        gaps.append(value - lb)
        print(f"{name}  objective {value:,}  root {lb:,.4f}  gap {value-lb:,.4f} ({(value-lb)/value:.4%})")
    print(f"Absolute gap ratio {gaps[1]/gaps[0]:.3f}")
    print(f"First best at {min(i for i, (lb, _) in comb.items() if lb == lb80)} CP iterations")
    print(f"Through {max(comb):,} CP iterations, {comb[max(comb)][1]:,.1f} CPU s")
    print(f"At 500 CP iterations comb7 leads by {comb[500][0]-wide[500][0]:,.4f}")
    for m in (60, 80):
        size = 8 * ((m*m+1)**2 + m**4)
        print(f"{m} free, two RC arrays {size / 2**20:.2f} MiB")
    check_short()


if __name__ == "__main__":
    main()
