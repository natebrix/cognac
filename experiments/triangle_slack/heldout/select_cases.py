"""Select sibling pairs without consulting the reduced-cost results."""

import csv
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "warm"))
from collect import cases, rows


def select(name, sizes):
    trace = rows(name)
    pilot = [
        c["parent"] + "," + fix
        for c in cases().values()
        if c["instance"] == name
        for fix in c["children"].split(",")
    ]
    for m in sizes:
        groups = defaultdict(list)
        for key, r in trace.items():
            if int(r[1]) != int(name[3:5]) - m or r[7] != "B" or "-" in r[5:7]:
                continue
            parent, _, fix = key.rpartition(",")
            if any(
                p.startswith(parent + ",")
                or (p.count(",") == key.count(",") and p.endswith("," + fix))
                for p in pilot
            ):
                continue
            groups[parent].append((Decimal(r[6]) - Decimal(r[5]), fix))
        pool = [
            p
            for p, children in groups.items()
            if min(children)[0] < 100000 <= max(children)[0]
        ]
        p = min(pool, key=lambda k: (-len(groups[k]), k))
        lo, hi = min(groups[p]), max(groups[p])
        yield (
            f"h{name[3:5]}m{m}",
            name,
            p,
            lo[1] + "," + hi[1],
            len(groups[p]),
            lo[0],
            hi[0],
        )


if __name__ == "__main__":
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        ["tag", "instance", "parent", "children", "siblings", "near_gap", "far_gap"]
    )
    out.writerows(select("tai60b", (40, 45, 50)))
    out.writerows(select("tai50b", (42,)))
