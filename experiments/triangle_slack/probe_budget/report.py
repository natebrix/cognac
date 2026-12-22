"""Verify the archived live probes, replay visit policies and price the grid test."""
import csv
import gzip
import json
from pathlib import Path
import statistics
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
LATE = LAB.parent / "admm_loop/early_rc/late"
sys.path[:0] = map(str, (HERE, LATE, LAB / "tai80b"))
from budget import Carry, audit, check, ratio
from live_report import analyze, PROGRESS
from peak import records

BASE = 200000
MAX = 1000000


def observations(line):
    rows = []
    analyze([line], rows)
    return [dict(zip(PROGRESS, r, strict=True)) for r in rows]


def traces():
    cases = {"tai60b": {}, "tai40b": {}, "tai80b": {}, "sko49t": {}}
    for name, arm in [("quarter", "baseline"), ("threshold", "p25")]:
        with ZipFile(LAB / "selective" / name / "traces.zip") as z:
            for p in z.namelist():
                key, *rest = p.split("/")
                if key not in ("leaves", arm) or rest[-1] != "dnn":
                    continue
                lines = z.read(p).decode().splitlines()
                for i, line in enumerate(lines):
                    group = observations(line)
                    if group:
                        tag = "/".join(rest[:-1])
                        check(i == 0 and tag not in cases["tai60b"], p)
                        cases["tai60b"][tag] = group
    for line in (LATE / "records.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["live"]:
            t = r["node"].split()
            group = observations(r["dnn"])
            if not group:  # The first two pilots recorded live probes only in the RC trace.
                check(r["case"] in ("a55", "b55"), r["case"])
                group = observations(f'depth {t[1]} | first | cut 1 {r["rc"]} | cutoff {t[6]}')
            if r["case"] == "t40":
                # This legacy single-node replay improved the input incumbent.
                # Its DNN output has neither of the entry cutoff fields.
                for probe in group:
                    probe["cutoff"] = r["ub"] - 0.95
            cases["tai40b" if r["case"] == "t40" else "tai60b"][r["case"]] = group
    for j, r in records()[1].items():
        cases["tai80b"][str(j)] = observations(r["dnn"])
    lines = (HERE / "grid.dnn").read_text().splitlines()
    for t, line in zip((HERE / "grid.nodes").read_text().splitlines(), lines, strict=True):
        node = t.split()
        fixes = line.split("|")[0].split()[5:]
        check(sorted(node[2].split(",")) == sorted(fixes) and node[1] == "6", node)
        tag = "c" + node[2].split("46:")[1]
        group = observations(line)
        check([r["step"] for r in group] == [100, 250], tag)
        cases["sko49t"][tag] = group
    return cases


def replay(paths, samples):
    # Uniform controls and counterfactuals stop at the first demonstrated proof.
    for label in ("base", "skip250", "carry", "ratio2", "ratio3", "ratio4", "ratio5", "flat1m"):
        count = visits = 0
        hits = []
        for tag, rows in sorted(paths.items()):
            bank = Carry(BASE)
            first = rows[0]["cutoff"] - rows[0]["gl"]
            for row in rows:
                step = row["step"]
                cap = BASE
                if label == "skip250":
                    if step == 250:
                        continue
                    if step == 500:
                        cap *= 2
                if label == "carry":
                    cap = bank.offer(row["cutoff"], row["gl"])
                if label.startswith("ratio"):
                    cap = ratio(BASE, int(label[-1])*BASE, first, row["cutoff"] - row["gl"])
                if label == "flat1m":
                    cap = MAX
                outcome = samples[tag, step]
                used = int(outcome["visits"])
                visits += min(cap, used)
                count += 1
                if used <= cap and outcome["status"] == "excluded":
                    hits.append(f"{tag}@{step}")
                    break
        print(f"{label:8} {count:3} {visits:10}  {' '.join(hits) or '-'}")


def controls(cases):
    grid = cases["sko49t"]
    tai = {t: cases["tai60b"][t] for t in ("a24/31", "a24/48", "b24/31", "b24/48")}
    sources = {}
    with (LAB/"frontier_review/twins/probes.csv").open() as f:
        for r in csv.DictReader(f):
            if r["side"] == "own" and r["mode"] == "0":
                sources[r["src"]+"/"+r["col"], int(r["step"])] = r
    with (HERE/"order/samples.csv").open() as f:
        data = list(csv.DictReader(f))
    samples = {(r["case"], int(r["step"])): r for r in data}
    check(len(samples) == len(data) == 30, "snapshot count")
    for tag, rows in (tai | grid).items():
        for r in rows:
            key = (tag, r["step"])
            s = samples[key]
            v = int(s["visits"])
            check(s["status"] in ("limited", "excluded") and
                  (s["status"] != "limited" or v == MAX) and 0 < v <= MAX, key)
            check(r["visits"] == min(BASE, v) and
                  (r["outcome"] == "cutoff") == (s["status"] == "excluded" and v <= BASE), key)
            if tag in tai:
                check(s["sha256"] == sources[key]["sha256"], key)
    for name, paths in (("tai60b", tai), ("sko49t", grid)):
        print(f"\n{name}   checks   visits   proof steps")
        replay(paths, samples)
    print("\nSearch-order control at 200k on near-proofs")
    for (tag, step), s in samples.items():
        if s["status"] == "excluded" and int(s["visits"]) > BASE:
            print(f"{tag} step {step}  {s['visits']} visits  "
                  f"forward {float(s['f200']):.2%}  reverse {float(s['r200']):.2%}")
    return samples


def price(grid, samples):
    with (HERE / "walks.csv").open() as f:
        data = list(csv.DictReader(f))
    cost = {"base": 0., "ratio": 0., "flat1m": 0.}
    check(len(data) == 6 * len(grid), "walk count")
    print("\nStep 250 on sko49t, with both orders averaged")
    print("case   gap100   gap250  ratio cap     base    ratio   flat1m   walk CPU s")
    for tag, rows in sorted(grid.items()):
        start, now = [r["cutoff"]-r["gl"] for r in rows]
        cap = ratio(BASE, MAX, start, now)
        times = []
        for name, limit in zip(cost, (BASE, cap, MAX)):
            runs = [r for r in data if r["case"] == tag and r["arm"] == name]
            check(len(runs) == 2, tag)
            end = samples[tag, 250]
            for r in runs:
                check(int(r["cap"]) == limit and int(r["visits"]) == min(limit, int(end["visits"]))
                      and int(r["proved"]) == (tag == "c22" and name != "base"), r)
            times.append(statistics.mean(float(r["cpu_s"]) for r in runs))
            cost[name] += times[-1]
        print(f"{tag:4} {start:8.3f} {now:8.3f} {cap:10}", *(f"{v:8.3f}" for v in times))
    print("Total walk CPU s             ", *(f"{v:8.3f}" for v in cost.values()))
    after = {}
    for name, step in (("base", 278), ("ratio", 250)):
        where = HERE / "pair" / name
        dnn = (where / "dnn").read_text()
        rows = observations(dnn)
        check(all(r["gl"] == g["gl"] for r, g in zip(rows, grid["c22"], strict=True)), name)
        check(f"iters {step} " in dnn.split("|")[2] and
              rows[1]["visits"] == (BASE if name == "base" else 687753), name)
        node = (where / "nodes").read_text().split()
        check(node[2].endswith(",46:22") and node[7] == "C", name)
        log = (where / "times").read_text().splitlines()
        check(log[2] == f"trial step 250 cap {BASE if name == 'base' else MAX}", name)
        after[name] = float(log[-1].split()[-1]) - float(log[3].split()[-1])
        print(f"c22 {name} CP steps {step}, CPU after walk {after[name]:.4f} s")
    # The original controls had zero hits. An omitted attempt here simply
    # saves its full recorded probe CPU if the rest of CP is unchanged.
    check(all(r["outcome"] == "miss" for rows in grid.values() for r in rows), "grid control")
    total = sum(r["cpu_s"] for rows in grid.values() for r in rows)
    step = sum(rows[-1]["cpu_s"] for rows in grid.values())
    print(f"Exposure including setup, omitting step 250 {step:.3f} s, both steps {total:.3f} s")
    for name in ("ratio", "flat1m"):
        extra = cost[name] - cost["base"]
        print(f"{name} extra walk CPU {extra:.3f} s, net marginal CPU saved "
              f"{after['base'] - after['ratio'] - extra:.3f} s")


def entry_gap():
    def load(name):
        path = LAB.parents[1] / f"infra/phase1/runs/tai60b-{name}/nodes.txt.gz"
        with gzip.open(path, "rt") as trace:
            return {t[2]: t for t in map(str.split, trace)}
    control, live = load("frozen"), load("live")
    check(control.keys() == live.keys(), "unmatched nodes")
    print("tai60b CPU h at matched nodes with CP, excluding root")
    for gap in (0., .001):
        keys = [k for k, t in control.items() if int(t[1]) and t[5] != "-" and
                (float(t[6])-float(t[4])) / abs(float(t[6])) > gap]
        check(all(live[k][5] != "-" for k in keys), "unmatched CP")
        hours = [sum(float(arm[k][-1]) for k in keys)/3600 for arm in (control, live)]
        print(f"first DNN gap above {gap:.1%}  {len(keys)} nodes  frozen {hours[0]:.3f}"
              f"  live {hours[1]:.3f}  difference {hours[0]-hours[1]:.3f}")


def main():
    entry_gap()
    cases = traces()
    for name, data in cases.items():
        print()
        audit(data.values(), BASE, name)
    samples = controls(cases)
    price(cases["sko49t"], samples)


if __name__ == "__main__":
    main()
