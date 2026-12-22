"""Handover opportunities in archived complete searches; run from repo root.
Percentages are historical CPU attributed to strict descendants of at
least one near-miss node, counted once. This ignores the cost of finding
a certificate and the effect of incumbent changes. It uses each node's
best recorded cut bound and historical cutoff. It is an optimistic screen,
not a runtime prediction or a measured benefit."""

from pathlib import Path
import gzip

for name in ("sko42-261209-sbd2", "tai50b-261211-cp", "tai60b-261205"):
    with gzip.open(Path("infra/phase1/runs") / name / "nodes.txt.gz", "rt") as f:
        data = [l.split() for l in f if l.startswith("node ")]
    by_nodes = {tuple(x[2].split(",")) if x[2] != "-" else (): x for x in data}
    assert len(by_nodes) == len(data)
    cut = {
        k: float(x[6]) - float(x[5])
        for k, x in by_nodes.items()
        if x[7] == "B" and x[5] != "-" and x[6] != "-"
    }
    tot = sum(float(x[11]) for x in data)
    print(
        name,
        len(cut),
        "branches with recorded cut bound;",
        len(data),
        "rows;",
        round(tot, 3),
        "CPU s",
    )
    ancestor = [
        (
            min(
                (cut.get(k[:i], float("inf")) for i in range(len(k))),
                default=float("inf"),
            ),
            float(v[11]),
        )
        for k, v in by_nodes.items()
    ]
    for T in (1, 2, 3, 5, 10) if name.startswith("sko") else (1000, 10000, 100000):
        near = sum(c < T for c in cut.values())
        print(
            "T",
            T,
            "eligible",
            near,
            "descendants",
            sum(d < T for d, cpu in ancestor),
            "% CPU",
            round(100 * sum(cpu for d, cpu in ancestor if d < T) / tot, 3),
        )
