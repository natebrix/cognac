"""Audit the paired CPU accounting and replay integer gates on the archived observations."""
from collections import defaultdict
import csv
import gzip
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def first_pct(n, m):
    return (100*n + m-1)//m


def stats(archive, node):
    lines = archive.read(node+"/stats").decode().splitlines()
    cpu, = [float(s.split()[1]) for s in lines if s.startswith("times ")]
    return cpu


def matched(folder, old, new):
    with (folder/"leaves.csv").open() as f:
        leaves = list(csv.DictReader(f))
    with ZipFile(folder/"traces.zip") as z:
        for case in sorted({r["case"] for r in leaves}):
            before, after = [arm+"/"+case for arm in (old, new)]
            x, y = [z.read(node+"/rc").decode().split() for node in (before, after)]
            a, b = [dict(zip(t[::2], t[1::2], strict=True)) for t in (x,y)]
            for key in ("fixes", "base", "bound", "children", "m", "parent_nodes", "parent_leaves"):
                require(a[key] == b[key], (case, key))
            require(a["retry_count"] == "0" and a["m"] == a["children"] == "57", case)
            for result in (a,b):
                for key in ("child_invalid", "child_solved", "retry_invalid", "retry_solved"):
                    require(result[key] == "0", (case, key))
            for k in ("nodes", "leaves"):
                extra = b["retry_visits" if k == "nodes" else "retry_leaves"]
                require(int(b["child_"+k])-int(extra) == int(a["child_"+k]), case)
            costs = {}
            removed = []
            for r in leaves:
                if r["case"] != case:
                    continue
                fix = r["fixes"]
                path = f"leaves/{case}/"+fix.split(":")[-1]
                trace = z.read(path+"/nodes").decode().split()
                require(fix not in costs and fix.startswith(a["fixes"]+",22:") and
                        trace[2] == fix and trace[7] == r["outcome"] in ("C","D"), fix)
                costs[fix] = stats(z, path)
                require(abs(costs[fix]-float(r["cpu_s"])) < 1e-6, fix)
                flag = r["kept_by_"+new]
                require(flag in ("0","1"), fix)
                if flag == "0":
                    removed.append(costs[fix])
            n = len(costs)
            require(n == int(a["child_limited"]) == int(b["retry_count"]) and
                    len(removed) == int(b["retry_excluded"]) == n-int(b["child_limited"]), case)
            retry = float(b["retry_cpu"])
            parent_change = stats(z, after)-stats(z, before)
            baseline = stats(z, before)+sum(costs.values())
            gross = sum(removed)
            net = gross-parent_change
            # Double just the retry component. Charge it even if parent noise
            # would make the observed increase smaller than the timed search.
            stress = gross-max(retry, parent_change)-retry
            threshold = first_pct(n, int(a["m"]))
            print(f"{case} {n:2}/57 {threshold:3}% {len(removed):4} {retry:7.2f} {parent_change:9.2f}"
                  f" {gross:9.2f} {net:9.2f} {stress:9.2f} {stress-max(removed, default=0):10.2f}")
            yield threshold, baseline, net, stress


def paired():
    print("Paired CPU seconds. Stress keeps adverse parent noise and doubles retry CPU.")
    print("Drop also removes the most expensive omitted child from the savings.")
    print("case  limit  min%  out   retry   Δparent    avoided       net    stress       drop")
    lines = list(matched(HERE.parent/"quarter", "baseline", "quarter"))
    lines.extend(matched(HERE, "p25", "p40"))
    print("\nGate replay on four selected subtrees, absolute cap off")
    print(" min%   total s    saved s   stressed saving s")
    total = sum(x for _,x,_,_ in lines)
    for pct in sorted({0} | {p for p,*_ in lines}):
        saved = sum(y for p,_,y,_ in lines if p <= pct)
        stress = sum(z for p,_,_,z in lines if p <= pct)
        print(f"{pct:4}% {total-saved:9.2f} {saved:10.2f} {stress:19.2f}")


def historical_costs():
    archive = HERE.parents[3]/"infra/phase1/runs/tai60b-retry/nodes.txt.gz"
    with gzip.open(archive, "rt") as f:
        prior = {r[2]: (r[7], float(r[11])) for r in map(str.split, f)}
    print("\nCloud reference only, measuring the same child paths on the previous hosts")
    with (HERE/"leaves.csv").open() as f:
        rows = list(csv.DictReader(f))
    for case in sorted({r["case"] for r in rows}):
        costs = {r["fixes"]: prior[r["fixes"]] for r in rows if r["case"] == case}
        prefix = next(iter(costs)).rsplit(",",1)[0]+","
        require(costs.keys() == {p for p in prior if p.startswith(prefix)}, case)
        gone = [costs[r["fixes"]] for r in rows if r["case"] == case and r["kept_by_p40"] == "0"]
        print(f"{case}  omitted {len(gone)}  DNN {sum(k == 'D' for k,_ in gone)}"
              f"  absent CPU s {sum(t for _,t in gone):.3f}  all leaves s {sum(t for _,t in costs.values()):.3f}")


def exposure():
    run = subprocess.check_output([sys.executable, "-IB", HERE.parent/"full_solve.py", "--lines"],
                                  text=True)
    groups = defaultdict(list)
    for r in csv.DictReader(run.splitlines()):
        n, m = int(r["live_children"]), int(r["free"])
        if n > 10:
            require(n == int(r["retry_children"]), r)
            groups[first_pct(n,m)].append(r)
    print("\nCloud tai60b, more than ten surviving children. Each row is a marginal group.")
    print("Counts proxy the number of limits. Immediate leaf CPU measures exposure only.")
    print(" min%   lines  children    leaves    CPU h")
    for p, rows in sorted(groups.items()):
        n = sum(int(r["retry_children"]) for r in rows)
        leaves = sum(int(r["remaining_leaves"]) for r in rows)
        hours = sum(float(r["remaining_leaf_retry_cpu_s"]) for r in rows)/3600
        print(f"{p:4}% {len(rows):7} {n:9} {leaves:9} {hours:8.3f}")


def stress_panel():
    def read(path):
        with path.open() as data:
            return {(r["key"], r["kind"], r["row"], r["col"]): r for r in csv.DictReader(data)
                    if r["kind"] in ("screen", "retry")}
    old = read(HERE.parent/"validation/stress.csv")
    data = read(HERE/"stress.csv")
    require(len(old) == 114, "incomplete archive")
    expected = set(old)
    for pos, r in old.items():
        require(all(data[pos][k] == v for k,v in r.items() if k != "cpu"), pos)
        if r["status"] == "limit":
            expected.add((pos[0], "retry", *pos[2:]))
    require(expected == data.keys(), "retry mismatch")
    print("\nEarly CP stress, 57 free, all limits retried. Search CPU only.")
    for case in sorted({pos[0] for pos in old}):
        rows = [r for (key,kind,*_),r in data.items() if key == case and kind == "retry"]
        counts = [sum(r["status"] == t for r in rows) for t in ("closed", "solved", "limit")]
        require(len(rows) == sum(counts), case)
        print(f"{case}  {len(rows)}/57  excluded {counts[0]}  solved {counts[1]}"
              f"  limited {counts[2]}  retry s {sum(float(r['cpu']) for r in rows):.2f}")


if __name__ == "__main__":
    paired()
    historical_costs()
    exposure()
    stress_panel()
