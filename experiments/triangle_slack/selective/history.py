"""Count narrow lines in the previous tai60b-live solve. These are proxy counts only."""
from collections import defaultdict
import gzip
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TRACE = ROOT / "infra/phase1/runs/tai60b-live/nodes.txt.gz"


def main():
    paths, children = {}, defaultdict(list)
    with gzip.open(TRACE, "rt") as src:
        for line in src:
            row = line.split()
            key = tuple(row[2].split(",")) if row[2] != "-" else ()
            if len(key) != int(row[1]) or key in paths or row[7] not in ("B", "C", "D"):
                raise ValueError(line)
            paths[key] = row
            if key:
                children[key[:-1]].append(row)
    if not children.keys() <= paths.keys():
        raise ValueError("Orphaned nodes")
    branches = {}
    for key, row in paths.items():
        if len(children[key]) != (int(row[10]) if row[7] == "B" else 0):
            raise ValueError(row)
        if row[7] == "B":
            branches[key] = 60 - len(key)
    print("tai60b-live historical node trace. Narrow means 1 to min(10, m//4) recorded children.")
    print("Direct child CPU only. A leaf is a child with no descendants.")
    print("free     branches  narrow  children  leaves   leaf h  branches below   branch h")
    for label, low, high in [("58-60",58,60), ("57",57,57), ("51-56",51,56),
                             ("41-50",41,50), ("40",40,40), ("all",0,60)]:
        keys = [k for k,m in branches.items() if low <= m <= high]
        narrow = [k for k in keys if 1 <= len(children[k]) <= min(10, branches[k]//4)]
        kids = [r for key in narrow for r in children[key]]
        leaf = [float(r[-1]) for r in kids if r[7] != "B"]
        branch = [float(r[-1]) for r in kids if r[7] == "B"]
        print(f"{label:7} {len(keys):9} {len(narrow):7} {len(kids):9} {len(leaf):7} "
              f"{sum(leaf)/3600:8.2f} {len(branch):15} {sum(branch)/3600:10.2f}")
    print("Narrow branches with exactly one child", sum(len(children[k]) == 1 for k in branches))


if __name__ == "__main__":
    main()
