"""Check the two complete sko42-next solves and price live probes on ordered paths."""
from collections import Counter, defaultdict
from math import fsum
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from grid_screen import OPT, RUNS, by_depth, check, hours, load, progress

PREFIX = "sko42-next-"
WALK = ("miss", "cutoff", "exact")
STEPS = (100, 250, 500, 750, 1000)


def seconds(rows):
    return fsum(float(r["cpu_s"]) for r in rows)


def audit_probes(tree):
    folder = RUNS / (PREFIX + "adaptive")
    rows = progress(folder)
    # DNN export order excludes pops discarded before processing.
    paths = [None] + [p for p in tree if tree[p][4] != "-"]
    by_path = defaultdict(list)
    hits = {}
    for r in rows:
        idx = int(r["node"])
        check(0 < idx < len(paths), idx)
        p = paths[idx]
        outcome = r["outcome"]
        check(outcome in WALK + ("skip_cp", "skip_gl", "skip_record"), r)
        check(p not in hits and int(r["step"]) == STEPS[len(by_path[p])], r)
        check(int(r["depth"]) == len(p) and abs(float(tree[p][4])-float(r["frozen"])) < .000051, r)
        check(float(r["cutoff"]) == float(tree[p][6]) + 2 * (outcome == "exact"), r)
        check((r["ready"] == "1") == (outcome in WALK), r)
        v = int(r["visits"])
        if outcome in ("exact", "cutoff"):
            check(tree[p][7] == "C" and 0 <= v <= 2000000, r)
            hits[p] = r
        else:
            check(v == (2000000 if outcome == "miss" else 0), r)
        by_path[p].append(r)

    # Reconcile both sections of live.txt including work before a skip.
    totals = [s.split() for s in (folder / "live.txt").read_text().splitlines()
              if s.split() and (s.split()[0].isdigit() or s.startswith("total"))]
    check(len(totals) == 2 * (len(STEPS)+1), folder)
    for i, step in enumerate([*map(str, STEPS), "total"]):
        group = rows if step == "total" else [r for r in rows if r["step"] == step]
        walks = [r for r in group if r["outcome"] in WALK]
        misses = [r for r in walks if r["outcome"] == "miss"]
        skip = [r for r in group if r["outcome"] not in WALK]
        counts = Counter(r["outcome"] for r in group)
        u, v = totals[i], totals[i+len(STEPS)+1]
        check(u[0] == v[0] == step, step)
        check([len(walks), counts["cutoff"], counts["exact"], len(misses), sum(int(r["visits"]) for r in walks)]
              == list(map(int, u[1:6])), u)
        check([counts["skip_"+k] for k in ("cp", "gl", "record")] == list(map(int, v[1:4])), v)
        for part, val in zip((walks, misses, skip, group), (u[6], u[7], v[4], v[5])):
            check(abs(seconds(part)-float(val)) < .00001, (step, val))
    print(f"Checks {len(rows)} on {len(by_path)} paths  CPU s {seconds(rows):.3f}  "
          f"{dict(sorted(Counter(r['outcome'] for r in rows).items()))}")
    return by_path, hits


def strong(tree):
    # With even-valued objectives and 0.05 tolerance, recover the incumbent
    # visible when the line was chosen from the final logged cutoff.
    ans = set()
    for p, r in tree.items():
        if r[7] == "B" and len(p) <= 2:
            inc = float(r[6]) + 1.95
            if len(p) < 2 or (inc-float(r[5])) / (inc-float(tree[()][3])) >= .06:
                ans.add(p)
    return ans


def main():
    a, x, ref, _ = load("off", prefix=PREFIX)
    b, y, alt, _ = load("adaptive", prefix=PREFIX)
    speed = by_depth.factor(alt, ref)
    print(f"Solver CPU {y-x:+.4f} h ({y/x-1:+.2%})  DNN d3-6 factor {speed:.5f}"
          f"  adjusted {y/speed:.4f} h ({y/speed/x-1:+.2%})")
    for ds in (range(2, 5), range(5, 8)):
        f = sum(alt[5][d][1] * ref[5][d][0] / alt[5][d][0] for d in ds) / sum(ref[5][d][1] for d in ds)
        print(f"  Sensitivity d{ds[0]}-{ds[-1]} factor {f:.5f}  adjusted change {y/f/x-1:+.2%}")
    common = a.keys() & b.keys()
    leaves = {p for p in common if 3 <= len(p) <= 6 and a[p][7] == "D" and a[p][:-1] == b[p][:-1]}
    print(f"Matching DNN leaves d3-6 {len(leaves)}  CPU h {hours(a, leaves):.4f} -> {hours(b, leaves):.4f}")
    print(f"Common paths {len(common)}  different final cutoffs {sum(a[p][6]!=b[p][6] for p in common)}")
    for label, tree in (("off", a), ("adaptive", b)):
        only = tree.keys() - common
        print(f"{label:8} max depth {max(map(len, tree))}  unique paths {len(only)}  CPU h {hours(tree, only):.4f}")

    batches, hits = audit_probes(b)
    winner, = [p for p, r in hits.items() if r["outcome"] == "exact"]
    enum, = [p for p in a if a[p][7] == "E"]
    tail = {p for p in a if len(p) > len(winner) and p[:len(winner)] == winner}
    check(float(b[winner][5]) == OPT and enum[:len(winner)] == winner, winner)
    check(not tail & b.keys() and len(tail) == len(enum)-len(winner), winner)
    print(f"Exact at depth {len(winner)} step {hits[winner]['step']} visits {hits[winner]['visits']}"
          f"  search CPU s {hits[winner]['cpu_s']}  control enumeration depth {len(enum)}"
          f"  omitted descendants {len(tail)} costing {hours(a, tail):.4f} h")

    walked = {p for p, batch in batches.items() if any(r["outcome"] in WALK for r in batch)}
    matched = {p for p in common & walked if a[p][3:5] == b[p][3:5]
               and float(a[p][6]) == float(batches[p][0]["cutoff"])}
    print("\nOrdered paths with walks         n    off h   adaptive h   delta h   adjusted delta h")
    def report(label, group):
        u, v = hours(a, group), hours(b, group)
        print(f"{label:28} {len(group):5} {u:8.4f} {v:12.4f} {v-u:+9.4f} {v/speed-u:+18.4f}")

    report("Common, eventual hit", common & hits.keys())
    report("Common, no hit", (common & walked) - hits.keys())
    report("Matched bounds and cutoff", matched)
    for lo, hi in ((2, 4), (5, 10)):
        report(f"  matched depths {lo}-{hi}", {p for p in matched if lo <= len(p) <= hi})

    print("\nSplit actual walks at half the allowed GL shortfall")
    print("depth   gap %       walks  hits   exact   CPU s   miss s   control B/C/absent on hits")
    for shallow in (True, False):
        for wide in (False, True):
            rows, won = [], []
            for p in walked:
                if (len(p) < 5) != shallow:
                    continue
                for r in batches[p]:
                    if r["outcome"] not in WALK:
                        continue
                    cutoff = float(r["cutoff"])
                    if ((cutoff - float(r["gl"])) > .0005 * cutoff) == wide:
                        rows.append(r)
                        if r["outcome"] != "miss":
                            won.append(p)
            counts = Counter(a[p][7] if p in a else "-" for p in won)
            missed = [r for r in rows if r["outcome"] == "miss"]
            print(f"{'2-4' if shallow else '5+':6} {'>0.05' if wide else '<=0.05':10} {len(rows):5}"
                  f" {len(won):5} {int(winner in won):7} {seconds(rows):7.1f} {seconds(missed):8.1f}"
                  f"   {counts['B']}/{counts['C']}/{counts['-']}")
            if shallow and wide:
                check(set(won) <= matched, won)
                report("  wider d2-4 hit paths", won)

    tai = [r for r in progress(RUNS / "tai60b-next-adaptive")
           if r["outcome"] in WALK and int(r["depth"]) < 5
           and float(r["cutoff"]) - float(r["gl"]) > .0005 * float(r["cutoff"])]
    print(f"tai60b before depth 5, gap >0.05%  walks {len(tai)}  hits {sum(r['outcome'] != 'miss' for r in tai)}")

    both = {p for p in common if a[p][7] == b[p][7] == "B"}
    changed = {p for p in both if a[p][9] != b[p][9]}
    sa, sb = strong(a), strong(b)
    check(sa ^ sb == changed, changed)
    for label, calls in (("off", sa), ("adaptive", sb)):
        results = (RUNS / (PREFIX + label) / "results.txt").read_text()
        check(f"strong branch: {len(calls)} nodes," in results, label)
    print(f"\nShared branches {len(both)}  changed lines {len(changed)}"
          f"  inferred strong calls {len(sa)} -> {len(sb)}")
    for p in sorted(changed):
        for label, tree in (("off", a), ("adaptive", b)):
            r = tree[p]
            inc = float(r[6]) + 1.95
            gap = (inc-float(r[5]))/(inc-float(tree[()][3]))
            subtree = [q for q in tree if q[:len(p)] == p]
            print(f"{label:8} {r[2]}  inc {inc:.0f}  gap {gap:.4%}  {r[9]}  {r[10]} children"
                  f"  parent s {float(r[11]):.2f}  subtree {len(subtree)} records {hours(tree,subtree):.4f} h")


if __name__ == "__main__":
    main()
