"""Four-policy accounting for the 57-free early CP snapshots."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def report(path):
    with path.open() as f:
        calls = list(csv.DictReader(f))
    with (HERE.parents[1]/"joint/fresh/meta.csv").open() as f:
        meta = [r for r in csv.DictReader(f) if r["m"] == "57"]
    if {c["key"] for c in calls} != {r["key"] for r in meta}:
        raise ValueError("unexpected case selection")
    with (HERE.parents[1]/"tai60b/from_root/depth3.csv").open() as f:
        lines = {r["fixes"]: r["archived_line"] for r in csv.DictReader(f)}
    totals = {(kind, enabled): [0, 0, 0., 0.] for kind in ("staged", "split")
              for enabled in (0, 1)}
    print("case line parent retry      bound   screens retried   open      visits   parent s  screens s  with init s")
    for r in meta:
        key = r["key"]
        group = [x for x in calls if x["key"] == key]
        first = [x for x in group if x["kind"] == "screen"]
        retry = [x for x in group if x["kind"] == "retry"]
        m = int(r["m"])
        line = lines[r["fixes"]]
        fixed = {int(p.split(":")[0]) for p in r["fixes"].split(",")}
        pos = sorted(set(range(60)) - fixed).index(int(line[1:]))
        if any(x["original"] != line for x in group) or any(int(x["row"]) != pos for x in first+retry):
            raise ValueError("historical line mismatch")
        for x in group:
            cap = {"screen": 20000, "retry": 500000}.get(x["kind"], 5000000)
            if int(x["nodes"]) > cap or x["status"] == "limit" and int(x["nodes"]) != cap:
                raise ValueError("inconsistent visit budget")
        misses = {x["col"] for x in first if x["status"] == "limit"}
        expected = misses if len(misses) <= min(10,m//4) else set()
        if len(first) != m or {int(x["col"]) for x in first} != set(range(m)):
            raise ValueError("incomplete screen")
        if len(retry) != len(expected) or {x["col"] for x in retry} != expected:
            raise ValueError("incorrect retry gate")
        if len(group) != len(first) + len(retry) + 2:
            raise ValueError("extra calls")
        setup = sum(float(x["setup"] or 0) for x in group)
        for (kind, enabled), total in totals.items():
            parent, = [x for x in group if x["kind"] == kind]
            if not round(float(r["best"])) <= float(parent["value"]) <= int(parent["goal"]):
                raise ValueError("invalid parent bound")
            open_parent = parent["status"] == "limit"
            screen = first if open_parent else []
            extra = retry if open_parent and enabled else []
            final = {x["col"]: x["status"] for x in screen+extra}
            if "solved" in final.values():
                raise ValueError("need a witness policy")
            remaining = sum(v == "limit" for v in final.values())
            cpu = float(parent["cpu"])
            search = sum(float(x["cpu"]) for x in screen+extra)
            visits = sum(int(x["nodes"]) for x in [parent]+screen+extra)
            print(f"{key[:3]:4} {parent['original']:4} {kind:6} {enabled:5} {float(parent['value']):10.0f}"
                  f" {len(screen):9} {len(extra):7} {remaining:6} {visits:11} {cpu:10.3f}"
                  f" {search:10.3f} {setup+cpu+search:12.3f}")
            total[0] += remaining
            total[1] += visits
            total[2] += cpu+search
            total[3] += setup+cpu+search
    print("parent retry  open     visits   search s  with init s")
    for (kind, enabled), (opened, visits, search, full) in totals.items():
        print(f"{kind:6} {enabled:5} {opened:5} {visits:10} {search:10.3f} {full:12.3f}")


if __name__ == "__main__":
    report(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/"stress.csv")
