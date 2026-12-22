"""Replay a 0.05% gap test on the frozen probes recorded in a Phase 1 DNN export.

    python3 -I gap_report.py infra/phase1/exports/tai60b-frozen/dnn.txt.gz

Use the incoming cutoff and the ordinary frozen bound. A proof replaces the
reported first bound and the incumbent can change before the trace is written.
"""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import gzip
import math


@dataclass
class Counts:
    probes: int = 0
    hits: int = 0
    cpu: float = 0
    unknown: int = 0
    skipped: int = 0
    lost: int = 0
    skipped_cpu: float = 0

    def add(self, hit, cpu, skip):
        self.probes += 1
        self.hits += hit
        self.cpu += cpu
        if skip is None:
            self.unknown += 1
        elif skip:
            self.skipped += 1
            self.lost += hit
            self.skipped_cpu += cpu

    def row(self, label):
        return (f"{label:>5} {self.probes:8} {self.hits:7} {self.probes-self.hits:7} "
                f"{self.cpu:12.6f} {self.unknown:8} {self.skipped:8} {self.lost:8} {self.skipped_cpu:12.6f}")


def analyze(lines):
    depths = defaultdict(Counts)
    total = Counts()
    for number, line in enumerate(lines, 1):
        if "frozen_" not in line:
            continue
        head, _, rest = line.partition("|")
        first = rest.partition("|")[0].split()
        if not first or first[0] != "first" or not any(k.startswith("frozen_") for k in first):
            continue
        try:
            header = head.split()
            depth = int(header[header.index("depth") + 1])
            values = dict(zip(first[1::2], first[2::2]))
            hit = int(values["frozen_hit"])
            cpu = float(values["frozen_cpu"])
            best = float(values["frozen_best"])
            cutoff = float(values["frozen_cutoff"])
            ready = int(values["frozen_ready"])
            if (not 0 <= hit <= ready <= 1 or not math.isfinite(cpu) or cpu < 0
                    or int(values["frozen_it"]) <= 0 or int(values["frozen_visits"]) < 0
                    or (ready and not math.isfinite(float(values["frozen_gl"])))):
                raise ValueError("invalid probe fields")
        except (IndexError, KeyError, ValueError) as exc:
            raise ValueError(f"Invalid frozen probe on DNN line {number} ({exc})") from exc
        skip = None
        if math.isfinite(best) and math.isfinite(cutoff) and cutoff != 0:
            skip = cutoff - best > 0.0005 * abs(cutoff)
        depths[depth].add(hit, cpu, skip)
        total.add(hit, cpu, skip)
    return depths, total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="exported dnn.txt.gz")
    parser.add_argument("--if-present", action="store_true", help="emit nothing if no probes were recorded")
    args = parser.parse_args()
    try:
        with gzip.open(args.trace, "rt") as trace:
            depths, total = analyze(trace)
    except (OSError, EOFError, ValueError) as exc:
        parser.error(str(exc))
    if not total.probes:
        if not args.if_present:
            print("No frozen probes recorded. Older traces omit these fields.")
        return
    print("Frozen RC probes by depth. CPU seconds are included in the first DNN solve.")
    print("Retrospective rule skips cutoff - frozen_best > 0.05% of |cutoff| and keeps unknown gaps.")
    print("Lost counts observed proofs the rule would skip. Skipped CPU excludes any subsequent work.")
    print("depth   probes    hits  misses        cpu_s  unknown  skipped     lost    skipped_s")
    for depth in sorted(depths):
        print(depths[depth].row(depth))
    print(total.row("total"))


if __name__ == "__main__":
    main()
