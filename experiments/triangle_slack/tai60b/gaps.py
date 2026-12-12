"""Where does historical CP get close to the cutoff? No simulated RC decisions."""
import collections
import gzip
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parents[3] / "infra/phase1/runs/tai60b-261205/nodes.txt.gz"


def measure(nodes, threshold):
    # A matching node still paid its own CP cost. Attribute only strict
    # descendants, once, to the first qualifying node on each path.
    first = {}
    hits = collections.Counter()
    cpu = collections.Counter()
    descendants = 0
    for path, cost, gap in nodes:
        depth = len(path)
        ancestor = first[path[:-1]] if path else None
        if ancestor is not None:
            cpu[ancestor] += cost / 3600
            descendants += 1
        elif gap is not None and 0 <= gap < threshold:
            hits[depth] += 1
            ancestor = depth
        first[path] = ancestor
    return sum(hits.values()), descendants, sum(cpu.values()), cpu.most_common(3)


if __name__ == "__main__":
    nodes = []
    with gzip.open(ARCHIVE, "rt") as f:
        for row in map(str.split, f):
            if not row or row[0] != "node":
                continue
            path = tuple(row[2].split(",")) if row[2] != "-" else ()
            gap = None
            if row[7] == "B" and row[5] != "-":
                gap = float(row[6]) - float(row[5])
            nodes.append((path, float(row[11]), gap))
    nodes.sort(key=lambda x: len(x[0]))
    print("gap_below,first_branches,descendant_nodes,descendant_cpu_h,top_three_depths")
    for size in (50000, 100000, 150000, 200000, 250000):
        count, n, hours, largest = measure(nodes, size)
        print(size, count, n, round(hours, 2), " ".join(str(d) for d, _ in largest), sep=",")
