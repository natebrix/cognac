"""Read archived records and recompute integer QAP objectives. No solver or network access."""
from decimal import Decimal
import gzip
import hashlib
import json
from math import ceil
from pathlib import Path
from zipfile import ZipFile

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


def fields(record):
    t = record.split()
    if len(t) % 2 or len(set(t[::2])) != len(t)//2:
        raise ValueError("Malformed trace fields")
    return dict(zip(t[::2], t[1::2]))


def check_short():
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


def check_full():
    """Audit the Mac records without the binary or the large checkpoint files."""
    with ZipFile(HERE / "full.zip") as z:
        base = HERE.relative_to(ROOT)
        hashes = {path: digest for digest, path in
                  map(str.split, z.read("inputs.sha256").decode().splitlines())}
        for path in (base / "pilot.py", base / "pilot.par", base / "tai80b.comb7.txt",
                     Path("qaplib/tai80b.dat"), Path("QAPSOLN/tai80b.sln")):
            if hashes[str(path)] != hashlib.sha256((ROOT / path).read_bytes()).hexdigest():
                raise ValueError(f"Changed pilot input {path}")
        policy = (HERE / "pilot.par").read_bytes()
        if (z.read("wide/pilot.par") != policy or z.read("control/pilot.par") !=
                policy.replace(b"cut.rc_max_free = 80", b"cut.rc_max_free = 60")):
            raise ValueError("Unexpected policy difference")
        control, root, path, sibling = (json.loads(z.read(k + ".json")) for k in
                                       ("control/root", "wide/root", "wide/path", "wide/sibling"))

    def trace(row):
        _, _, cut, _, hist = row["dnn"].split(" | ")
        samples = [s.split(":") for s in hist.split()[1:]]
        return fields(cut), {int(it): Decimal(lb) for it, lb in samples}

    c, h = trace(control)
    w, hw = trace(root)
    if (h != hw or sorted(h) != list(range(10, 3001, 10)) or "rc" in control or
            any(control[k] != root[k] for k in ("warm_sha256", "warm_bytes")) or
            any(c[k] != w[k] for k in ("iters", "active", "status")) or
            any(x["node"].split()[9:11] != ["r6", "80"] for x in (control, root))):
        raise ValueError("Inconsistent paired roots")
    r = fields(root["rc"])
    before, after = Decimal(r["base"]), Decimal(r["bound"])
    value = score("tai80b")
    if (round(before, 4) != h[3000] or h[3000] != Decimal(c["best"]) or
            after != ceil(before) + 100000 or after != Decimal(w["best"])):
        raise ValueError("Unexpected root stage")
    print(f"Full pilot, CP gain over last 500 iterations {h[3000]-h[2500]:,.2f}")
    print(f"RC gain {after-before:,.2f} closes {(after-before)/(value-before):.3%} of "
          f"the shortfall, gap {(value-before)/value:.5%} -> {(value-after)/value:.5%}")

    _, _, *perm = map(int, (ROOT / "QAPSOLN/tai80b.sln").read_text().split())
    if perm[6] != 1:
        raise ValueError("Wrong reference continuation")
    total = rc = 0.0
    for row, fix, children, iters, probes in (
            (root, "-", 80, 3000, ()), (path, "6:0", 79, 1000, (100, 250, 500, 750)),
            (sibling, "6:1", 0, 724, (100, 250, 500))):
        r, node = fields(row["rc"]), row["node"].split()
        cut, _ = trace(row)
        if (node[2] != fix or r["fixes"] != fix or int(cut["iters"]) != iters or
                row["children"] != children or row["objective"] is not None or
                row["settings"] != root["settings"] or Decimal(node[5]) != round(Decimal(r["bound"]), 4)):
            raise ValueError(f"Unexpected record for {fix}")
        if children:
            if (node[7] != "B" or int(node[10]) != children or r["ready"] != "1" or
                    int(r["parent_nodes"]) != 5000000 or int(r["child_limited"]) != children or
                    int(r["child_nodes"]) != children * 20000 or int(r["excluded"])):
                raise ValueError(f"Unexpected screening at {fix}")
        if probes:
            if (r["frozen_hit"] != "0" or r["frozen_visits"] != "100000" or r["probe_hit"] != "0" or
                    any(r[f"probe{k}"] != "200000" for k in probes) or
                    abs(sum(float(r[f"cpu{k}"]) for k in probes) - float(r["probe_cpu"])) > 0.000005):
                raise ValueError(f"Unexpected probes at {fix}")
        if row is path and (cut["gaveup"] != "1" or r["base"] != r["bound"]):
            raise ValueError("Expected open reference child")
        if row is sibling and (node[7] != "C" or Decimal(node[5]) <= Decimal(node[6])
                               or r["parent_nodes"] != "0"):
            raise ValueError("Expected scalar closure on sibling")
        cost = sum(float(r.get(k, 0)) for k in ("cpu", "probe_cpu", "frozen_cpu"))
        total += row["solver_cpu_s"]
        rc += cost
        print(f"{fix:>3}  {iters:4d} CP steps  {children:2d} kept  {row['solver_cpu_s']:8.2f} "
              f"CPU s including {cost:6.2f} RC s")
    print(f"Wide CPU {total:,.2f} s including {rc:,.2f} RC s ({rc/total:.2%})")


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
    check_full()


if __name__ == "__main__":
    main()
