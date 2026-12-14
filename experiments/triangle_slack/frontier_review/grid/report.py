"""Check the original warm study and summarize paired RC calls and terminal leaves."""
import csv
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1]/"sko49"
sys.path.insert(0, str(SOURCE))
from readout import read


def require(ok, message):
    if not ok:
        raise ValueError(message)


def report(folder, traces, name, reference):
    tag = name+"-auto"
    actual = read(traces, tag)
    for key in ("fixes", "m", "cutoff", "first_iters", "cp_iters", "first_lb", "cut_lb",
                "status", "line", "children", "excluded", "children_kept", "child_visits",
                "exit_scale", "frozen_hit", "probe_hit"):
        require(str(actual[key]) == reference[key], (name, key, actual[key], reference[key]))
    with (folder/(name+".csv")).open() as file:
        rows = list(csv.DictReader(file))
    free = set(range(49)) - {int(f.split(":")[0]) for f in actual["fixes"].split(",")}
    col = int(actual["line"][1:])
    require(len(rows) == 86 and len(free) == 43 and actual["line"] == "c"+str(col), name)
    records = {(int(r["row"]), r["method"]):r for r in rows}
    require(len(records) == len(rows), "duplicate cells")
    for r in rows:
        require(r["case"] == name and int(r["col"]) == col and int(r["row"]) in free and
                r["status"] in ("limited", "excluded") and 0 <= int(r["leaves"]) <= int(r["visits"]) <= 20000
                and (r["status"] != "limited" or int(r["visits"]) == 20000), r)
    print(f"{name}  {actual['line']}  shortfall {float(actual['cutoff']) - float(actual['cut_lb']):.4f}"
          f"  CP iterations {actual['cp_iters']}")
    costs = {}
    for method in ("screen","both"):
        arm = [records[r,method] for r in sorted(free)]
        visits = sum(int(r["visits"]) for r in arm)
        excluded = sum(r["status"] == "excluded" for r in arm)
        if method == "screen":
            require(visits == int(reference["child_visits"]) and
                    excluded == int(reference["excluded"]), "baseline changed")
        first, second = (sum(float(r[k]) for r in arm) for k in ("first_s", "second_s"))
        costs[method] = (first+second)/2
        print(f"  {method:6}  {excluded:2}/43 excluded  {visits:7} visits  "
              f"first {first:.3f} s  second {second:.3f} s  mean {costs[method]:.3f} s")
    omitted = []
    for i in sorted(free):
        a, b = records[i,"screen"], records[i,"both"]
        require(not a["outcome"] and not a["child_s"], a)
        if a["status"] == b["status"]:
            require(not b["outcome"] and not b["child_s"], b)
            continue
        require(a["status"] == "limited" and b["outcome"] in ("C","D"), b)
        tokens = (traces/f"{name}-{i}-{col}.nodes").read_text().split()
        require(tokens[2] == actual["fixes"]+f",{i}:{col}" and tokens[7] == b["outcome"]
                and abs(float(tokens[11])-float(b["child_s"])) < 0.01, b)
        omitted.append(float(b["child_s"]))
        print(f"  omitted {i:2}:{col}  {b['outcome']}  {b['child_s']} s")
    change = costs["both"]-costs["screen"]
    saved = sum(omitted)-change
    print(f"  avoided {sum(omitted):.3f} s  screen change {change:+.3f} s  net saved {saved:+.3f} s")
    return saved


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    work = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/"data"
    with (SOURCE/"results.csv").open() as f:
        prior = {r["tag"]:r for r in csv.DictReader(f)}
    traces = zipfile.Path(work/"traces.zip") if (work/"traces.zip").exists() else work
    total = sum(report(work, traces, name, prior[name+"-auto"]) for name in ("c35","c7"))
    print(f"Both warm nodes, net marginal CPU saved {total:+.3f} s")
