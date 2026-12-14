"""Evaluate all branch lines independently at h60m40 34:16."""
from collections import defaultdict
import csv
import gzip
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    with (HERE.parent/"heldout/cases.csv").open() as f:
        case = next(r for r in csv.DictReader(f) if r["tag"] == "h60m40")
    fixes = (case["parent"] + ",34:16").split(",")
    free = [sorted(set(range(60)) - {int(s.split(":")[side]) for s in fixes}) for side in (0, 1)]
    costs = defaultdict(dict)
    completed = {}
    with gzip.open(HERE/"all.csv.gz", "rt") as f:
        for r in csv.DictReader(f):
            mode = int(r["mode"])
            pair = tuple(free[i][int(r[k])] for i, k in enumerate(("row", "col")))
            if pair in costs[mode] or r["key"] != "h60m40.34-16" or r["cap"] != "20000":
                raise ValueError(r)
            if r["status"] != "limit":
                outcome = r["status"], r["value"]
                if completed.setdefault(pair, outcome) != outcome:
                    raise ValueError(r)
            costs[mode][pair] = (int(r["status"] == "limit"), int(r["nodes"]), float(r["cpu"]))
    print("mode  all open  CPU s   c10   c54   fewest open, then fewest visits")
    for mode, all_cells in sorted(costs.items()):
        if len(all_cells) != 1600:
            raise ValueError("Incomplete panel")
        counts = {}
        for side, label in enumerate("rc"):
            for i in free[side]:
                stats = [v for pair, v in all_cells.items() if pair[side] == i]
                counts[label+str(i)] = tuple(map(sum, zip(*stats)))
        opened, _, secs = map(sum, zip(*all_cells.values()))
        best = sorted(counts, key=lambda x: (counts[x][:2], x))[:5]
        lines = " ".join(f"{s}={counts[s][0]}" for s in best)
        print(f"{mode:4} {opened:9} {secs:6.2f} {counts['c10'][0]:5} {counts['c54'][0]:5}   {lines}")


if __name__ == "__main__":
    main()
