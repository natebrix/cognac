"""Replay a local visit allocation rule on a live_progress.csv file.

Only the current fresh GL bound, current cutoff and past observations enter
the decision. The trace can check for lost proofs, but the outcome of an
extension beyond the original visit limit is unknown without a replay.
"""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from itertools import groupby
import math


@dataclass
class Carry:
    base: int
    best_gap: float = math.inf
    reserve: int = 0

    def __post_init__(self):
        if self.base <= 0:
            raise ValueError("Expected positive base")

    def offer(self, cutoff, gl):
        """Return a visit limit, never a bound. Start fresh for each CP phase."""
        if gl is None or not math.isfinite(gl) or not math.isfinite(cutoff):
            return self.base
        gap = max(0., cutoff - gl)
        if gap < self.best_gap:
            extra, self.reserve = self.reserve, 0
            self.best_gap = gap
            return self.base + extra
        if gap == self.best_gap or self.best_gap == 0:
            return self.base
        save = int(self.base * (1 - self.best_gap / gap))
        save = min(save, self.base - 1, self.base - self.reserve)
        self.reserve += save
        return self.base - save


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def ratio(base, ceiling, first, now):
    """Use improvement relative to the first ready probe, with a hard ceiling."""
    check(0 < base <= ceiling, "Invalid visit limits")
    if first <= 0 or not (math.isfinite(first) and math.isfinite(now)):
        return base
    if now <= 0:
        return ceiling
    return int(min(ceiling, max(1, base * (first / now))))


def audit(traces, base, label, ceiling=None):
    by_step = {}
    nodes = 0
    for rows in traces:
        policy = Carry(base)
        initial = None
        previous = 0
        closed = False
        high = -math.inf
        count = 0
        prev_best = -math.inf
        for index, row in enumerate(rows, 1):
            step = int(row["step"])
            check(step > previous and not closed, row)
            previous = step
            ready = int(row["ready"])
            visits = int(row["visits"])
            check(ready in (0, 1) and row["outcome"] in ("cutoff", "exact", "miss"), row)
            closed = row["outcome"] in ("cutoff", "exact")
            check(0 <= visits <= base and (not closed or ready), row)
            if ready and not closed:
                check(visits == base, "Use a fixed-budget control and set --base to its cap")
            if ready:
                check(all(row[k] not in ("", None) for k in ("cutoff", "gl", "best")), row)
                gl, cutoff = float(row["gl"]), float(row["cutoff"])
                check(math.isfinite(gl) and math.isfinite(cutoff), row)
                if initial is None:
                    initial = cutoff - gl
                if ceiling is None:
                    limit = policy.offer(cutoff, gl)
                else:
                    limit = ratio(base, ceiling, initial, cutoff - gl)
            else:
                limit = base
            c = by_step.setdefault(step, Counter())
            c["probes"] += 1
            c["hit"] += closed
            c["exact"] += row["outcome"] == "exact"
            c["at_risk"] += closed and limit < visits
            c["reduced"] += limit < base
            c["raised"] += limit > base
            c["unobserved"] += ready and not closed and limit > base
            c["held"] += max(0, base - limit)
            c["offered"] += max(0, limit - base)
            if ready:
                c["weaker"] += gl < high
                c["opposite"] += gl < high and float(row["best"]) > prev_best
                high = max(gl, high)
                prev_best = float(row["best"])
            count += limit
            if ceiling is None:
                check(limit > 0 and count + policy.reserve <= base * index, row)
            else:
                check(0 < limit <= ceiling, row)
        nodes += bool(previous)
    rule = "carry" if ceiling is None else f"ratio up to {ceiling}"
    print(f"{label}  nodes {nodes}  base {base}  {rule}")
    cols = ("probes", "hit", "exact", "weaker", "opposite", "reduced", "raised", "at_risk",
            "unobserved", "held", "offered")
    print("step " + " ".join(f"{k:>8}" for k in cols))
    for step, c in [*sorted(by_step.items()), ("all", sum(by_step.values(), Counter()))]:
        print(f"{step:>4} " + " ".join(f"{c[k]:{max(8,len(k))}d}" for k in cols))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("progress", help="live_progress.csv from a fixed-budget control run")
    p.add_argument("--base", type=int, default=200000)
    p.add_argument("--ceiling", type=int, help="use the gap ratio up to this cap instead of carry")
    a = p.parse_args()
    with open(a.progress) as file:
        groups = groupby(csv.DictReader(file), key=lambda r: r["node"])
        audit((list(g) for _, g in groups), a.base, a.progress, a.ceiling)


if __name__ == "__main__":
    main()
