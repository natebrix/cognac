"""Check the archived trial panels and print median total process CPU seconds."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import gzip
import statistics

HERE = Path(__file__).resolve().parent


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def table(name, size, modes, aggregate=False, repeats=3):
    print(name, "  mode  excluded  exact  limited  gained  lost  visits  CPU s")
    records = defaultdict(dict)
    finished = {}
    clock = defaultdict(Counter)
    with (gzip.open(HERE/name, "rt") if name.endswith(".gz") else (HERE/name).open()) as f:
        for r in csv.DictReader(f):
            mode, rep = int(r["mode"]), int(r["rep"])
            ident = r["key"], r.get("row"), r.get("col")
            key = mode, rep
            require(ident not in records[key], (key, ident))
            records[key][ident] = {k: v for k, v in r.items() if k not in ("cpu", "rep")}
            clock[mode][rep] += float(r["cpu"])
            if aggregate:
                require(sum(int(r[k]) for k in ("closed", "solved", "limited")) == int(r["m"])**2, r)
            else:
                require(r["status"] in ("closed", "limit", "solved"), r)
                require(r["status"] == "solved" or r["value"] == "0", r)
                if r["status"] == "limit":
                    require(int(r["nodes"]) == int(r.get("cap", 100000)), r)
                else:
                    value = r["status"], r["value"]
                    require(finished.setdefault(ident, value) == value, r)
    require(set(records) == {(i, j) for i in modes for j in range(repeats)}, name)
    base = records[0, 0]
    require(len(base) == size, name)
    for mode in modes:
        data = records[mode, 0]
        require(data.keys() == base.keys() and all(data == records[mode, i] for i in range(1, repeats)), mode)
        def total(field):
            return sum(int(r[field]) for r in data.values())
        if aggregate:
            counts = [total(k) for k in ("closed", "solved", "limited", "gained", "lost")]
        else:
            status = Counter(r["status"] for r in data.values())
            gain = sum(base[k]["status"] == "limit" and r["status"] != "limit" for k, r in data.items())
            loss = sum(base[k]["status"] != "limit" and r["status"] == "limit" for k, r in data.items())
            counts = [status["closed"], status["solved"], status["limit"], gain, loss]
        require(counts[2] == (sum(int(r["limited"]) for r in base.values()) if aggregate else
                sum(r["status"] == "limit" for r in base.values())) - counts[3] + counts[4], counts)
        print(f"{mode:>18}", *(f"{v:6}" for v in counts),
              f"{total('nodes'):10} {statistics.median(clock[mode].values()):7.3f}")


if __name__ == "__main__":
    table("parents.csv", 17, [0, 2, 4, 5, 6, 7])
    table("staged.csv", 17, [0, 2, 6, 7])
    table("mixed.csv", 17, [0, 10, 12, 16])
    table("screens.csv.gz", 600, [0, 1, 2, 4, 5, 6, 7])
    table("deeper.csv.gz", 600, [0, 2])
    table("long.csv.gz", 600, [0, 1, 2, 6], repeats=1)
    table("early.csv", 20, [0, 2, 3, 4, 5, 6, 7])
    table("fresh-lines.csv", 18, [0, 1, 2], aggregate=True)
    table("fresh-deeper.csv", 18, [0, 2], aggregate=True, repeats=1)
