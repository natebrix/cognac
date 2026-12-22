"""Verify the matched tai80b probes and test the ranking on one-swap neighbours."""
import csv
from dataclasses import dataclass
from hashlib import sha256
from math import sqrt
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from evidence import ROOT, fields, score
from peak import records


def check(ok, label):
    if not ok:
        raise ValueError(label)


def profiles(target, gap):
    """Minima over the original pool, then one swap from that same pool for every fix."""
    n, *data = map(int, (ROOT / "qaplib/tai80b.dat").read_text().split())
    a, b = np.array(data, dtype=np.int64).reshape(2, n, n)
    check(n == 80 and np.array_equal(a, a.T) and not a.diagonal().any(), "Distance matrix")
    flow = b + b.T
    p = np.loadtxt(HERE / "c7-pool.txt.gz", dtype=np.int64)
    check(p.shape == (14711, n) and (np.sort(p, axis=1) == np.arange(n)).all()
          and len(np.unique(p, axis=0)) == len(p), "Original witness pool")

    def excess(q):
        return (a * b[np.ix_(q, q)]).sum() - target

    e = np.array([excess(q) for q in p])
    check(e.min() == 0, "Reference objective")
    inv = p.argsort(axis=1)
    idx = np.arange(len(p))
    orders = {}
    for side in ("r6", "c7"):
        before, after = [], []
        for k in range(n):
            i, j = (6, k) if side == "r6" else (k, 7)
            before.append(e[p[:, i] == j].min())
            # Each permutation has j at row r. Move it to i. Terms involving
            # both swapped rows cancel because the distance is symmetric.
            r, y = inv[:, j], p[:, i]
            delta = (a[i] - a[r]) * (flow[j, p] - flow[y[:, None], p])
            delta[:, i] = delta[idx, r] = 0
            values = e + delta.sum(axis=1)
            t = values.argmin()
            q = p[t].copy()
            q[i], q[r[t]] = j, y[t]
            check(q[i] == j and excess(q) == values[t] <= before[-1], f"Swap {i}:{j}")
            after.append(values[t])
        orders[side] = sorted(range(n), key=before.__getitem__)
        for name, values in (("original", before), ("one swap", after)):
            v = np.array(values)
            print(f"{side} {name:8}   half gap {(v <= gap/2).sum():2}   full gap {(v <= gap).sum():2}"
                  f"   mean count to full gap {np.maximum(0, 1-v/gap).sum():.2f}")
    check(orders["r6"].index(1)+1 == 58, "Prior closed child rank")
    check(set(orders["c7"][:6]) == set(range(74, 80)) and
          set(orders["c7"][6:26]) == set(range(13, 33)), "Column 7 clusters")
    print("c7 rows 13-32, max internal distance", a[13:33, 13:33].max(),
          "min distance to outside", np.delete(a[13:33], np.s_[13:33], axis=1).min())
    return orders


@dataclass(frozen=True)
class Probe:
    rank: int
    side: str
    fix: str
    weight: int
    cpu: float
    gap: float
    cp: float
    rc: float
    reused: bool


def audit(z, order, target, root, old):
    plan = json.loads(z.read("plan.json"))
    with ZipFile(HERE / "full.zip") as full:
        hashes = {line.split()[1]: line.split()[0] for line in full.read("inputs.sha256").decode().splitlines()}
        check(plan["binary_sha256"] == hashes["latest/bnbdrv"]
              and plan["revision"] == full.read("revision.txt").decode().strip()
              and z.read("pilot.par") == full.read("wide/pilot.par"), "Pilot inputs")
    check(root == json.loads(z.read("root.json")) and plan["settings"] == root["settings"]
          and plan["target"] == target+1 and plan["warm_sha256"] == root["warm_sha256"]
          and plan["root_sha256"] == root["frontier_sha256"], "Parent")
    prior = {"6:0": old[0], "6:37": old[37], "6:49": old[49]}
    check(plan["reuse"] == sorted(prior), "Archived children")
    draw = []
    for lo, hi in ((1, 6), (7, 20), (21, 80)):
        ranks = sorted(range(lo, hi+1), key=lambda k: sha256(f"tai80b-root-v1/{k}".encode()).digest())
        for k in ranks[:2]:
            draw.append([k, order["r6"][k-1], order["c7"][k-1], (hi-lo+1)//2])
    check(draw == plan["draw"], "Original rank draw")
    table = list(csv.DictReader(z.read("comparison.csv").decode().splitlines()))
    rows = {row["fix"]: row for row in table}
    check(len(rows) == len(table) == 12 and z.testzip() is None, "Archive integrity")
    for rank, col, row, weight in sorted(draw):
        for side, fix in (("r6", f"6:{col}"), ("c7", f"{row}:7")):
            data = json.loads(z.read("children/" + fix.replace(":", "-") + ".json"))
            if fix in prior:
                check(data == prior[fix], "Reused record " + fix)
            t, rc = data["node"].split(), fields(data["rc"])
            header, first, cp, result, hist = data["dnn"].split(" | ")
            f, c = fields(first.removeprefix("first ")), fields(cp)
            h = {int(i): float(v) for i, v in (x.split(":") for x in hist.split()[1:])}
            m, line = fields(data["metrics"]), rows[fix]
            check(t[:3] == ["node", "1", fix] and fields(header)["fixes"] == rc["fixes"] == fix
                  and data["settings"] == plan["settings"] and data["objective"] is None
                  and float(t[6]) == float(fields(result)["cutoff"]) == target+.05 and m["rc"] == "0", fix)
            check(t[7] == "B" and t[10] == "79" and data["children"] == 79 and t[9].startswith("r"), fix)
            if fix != "6:0":  # The first pilot saved only a count and a digest for this frontier.
                check(sorted(data["survivors"]) == sorted(f"{t[9][1:]}:{j}" for j in range(80)
                      if j != int(fix.split(":")[1])), "Frontier " + fix)
            check(f["warm"] == f["pool"] == c["gaveup"] == "1" and f["iters"] == "110"
                  and c["iters"] == "1000" and list(h) == list(range(10, 1001, 10))
                  and h[1000] == round(float(rc["base"]), 4)
                  and float(t[5]) == float(c["best"]) == round(float(rc["bound"]), 4), "Bounds " + fix)
            check(rc["parent_nodes"] == "5000000" and rc["child_limited"] == "79"
                  and rc["child_nodes"] == "1580000" and rc["frozen_visits"] == "100000"
                  and all(rc[f"probe{k}"] == "200000" for k in (100, 250, 500, 750))
                  and all(rc[k] == "0" for k in ("frozen_hit", "probe_hit", "excluded",
                          "parent_leaves", "child_leaves", "child_invalid")), "RC " + fix)
            cpu = float(m["process_s"])
            check(list(line.values()) == list(map(str, [rank, side, fix, weight,
                  "archive" if fix in prior else "local", m["process_s"], data["solver_cpu_s"],
                  m["wall_s"], t[7], t[9], t[10], *t[3:6]])), "CSV " + fix)
            rc_cpu = sum(float(rc[k]) for k in ("cpu", "probe_cpu", "frozen_cpu"))
            yield Probe(rank, side, fix, weight, cpu, target+.05-float(t[5]),
                        float(c["cpu"]), rc_cpu, fix in prior)


def main():
    target = score("tai80b")
    root, old = records()
    order = profiles(target, target-int(float(root["node"].split()[5])))
    path = HERE / "c7.zip"
    check(sha256(path.read_bytes()).hexdigest() ==
          "462866ce03d31147d75b6dd7121cef226b695f80777e34fe2fb84705e9951d35", "Mac archive")
    with ZipFile(path) as z:
        results = list(audit(z, order, target, root, old))
    print("rank  line  fix    weight   process_s    CP_s    RC_s     exit gap")
    for r in results:
        print(f"{r.rank:4}  {r.side}    {r.fix:<5}  {r.weight:4}  {r.cpu:11.2f}"
              f" {r.cp:7.2f} {r.rc:7.2f} {r.gap:12,.0f}")
    print(f"New process CPU {sum(r.cpu for r in results if not r.reused)/3600:.3f} h")
    cpu = sum(r.cpu for r in results)
    print(f"Process {cpu:.2f} s, CP {sum(r.cp for r in results):.2f} s, RC {sum(r.rc for r in results):.2f} s")
    fresh = {r.rank for r in results} - {r.rank for r in results if r.reused}
    for side in ("r6", "c7"):
        sample = [r for r in results if r.side == side]
        total = sum(r.weight*r.cpu for r in sample)
        print(f"{side}  weighted process CPU {total/3600:.3f} h, observed grandchildren {len(sample)*79}")
        print(f"  fresh pairs only {sum(r.cpu for r in sample if r.rank in fresh):.2f} s")
        for label, selected in (("all", sample), ("omit rank 25", [r for r in sample if r.rank != 25])):
            gap = sum(r.weight*r.gap for r in selected)/sum(r.weight for r in selected)
            print(f"  {label:12} weighted mean exit gap {gap:,.0f}")

    # Paired differences within each band, treating the draw as simple random
    # sampling without replacement. One degree of freedom per band.
    for metric, divisor in (("cpu", 3600), ("gap", 80)):
        variance = 0.
        for w in (3, 7, 30):
            band = [r for r in results if r.weight == w]
            diffs = [getattr(c, metric)-getattr(r, metric) for r in band for c in band
                     if r.side == "r6" and c.side == "c7" and r.rank == c.rank]
            variance += w*w*(1-1/w)*(diffs[0]-diffs[1])**2
        print(f"Approximate paired SE ({metric}) {sqrt(variance)/divisor:,.3f}")


if __name__ == "__main__":
    main()
