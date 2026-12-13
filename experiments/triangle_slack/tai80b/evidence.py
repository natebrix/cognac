"""Read archived records and recompute integer QAP objectives. No solver or network access."""
from decimal import Decimal
import gzip
import hashlib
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


if __name__ == "__main__":
    main()
