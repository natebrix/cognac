"""Summarize live reduced-cost probes by CP iteration in a Phase 1 DNN export."""
import argparse
import csv
from dataclasses import dataclass
import gzip
import math
import sys


STEPS = (100, 250, 500, 750, 1000)


@dataclass
class Counts:
    attempts: int = 0
    cutoff: int = 0
    exact: int = 0
    visits: int = 0
    cpu: float = 0
    miss_cpu: float = 0

    def add(self, hit, updated, visits, cpu):
        self.attempts += 1
        self.cutoff += hit and not updated
        self.exact += hit and updated
        self.visits += visits
        self.cpu += cpu
        if not hit:
            self.miss_cpu += cpu

    def row(self, label):
        misses = self.attempts - self.cutoff - self.exact
        return (f"{label:>5} {self.attempts:9} {self.cutoff:11} {self.exact:10} {misses:7}"
                f" {self.visits:12} {self.cpu:12.6f} {self.miss_cpu:12.6f}")


PROGRESS = ("node", "depth", "step", "cutoff", "frozen", "best", "gl", "gl_loss",
            "ready", "visits", "leaves", "cpu_s", "outcome")


def optional(value, convert=float):
    # Older exports lack some fields. Failed certificates can print -inf.
    if value is not None:
        n = convert(value)
        if math.isfinite(n):
            return n


def analyze(lines, progress=None):
    steps = {step: Counts() for step in STEPS}
    total = Counts()
    for number, line in enumerate(lines, 1):
        if "probe" not in line and "ready" not in line:
            continue
        parts = line.split("|", 3)
        if len(parts) < 3:
            continue
        words = parts[2].split()
        fields = dict(zip(words[::2], words[1::2]))
        # probe10 and probe50 may be placeholders. An attempted check has a
        # ready flag even if its certificate failed and no visits were made.
        tried = [step for step in STEPS if f"ready{step}" in fields]
        if not tried:
            continue
        try:
            hit = int(fields["probe_hit"])
            updated = int(fields.get("probe_updated", 0))
            if (len(words) != len(fields)*2 or fields["cut"] != "1" or hit not in (0, tried[-1])
                    or updated not in (0, 1) or (updated and not hit)):
                raise ValueError("inconsistent live probe outcome")
            if progress is not None:
                # The final cutoff may include a new incumbent. All live checks
                # used the same entry cutoff as the earlier frozen check.
                header = parts[0].split("fixes", 1)[0].split()
                depth = dict(zip(header[::2], header[1::2])).get("depth")
                first = parts[1].split()[1:]
                frozen = dict(zip(first[::2], first[1::2])).get("frozen_cutoff")
                cutoff = fields.get("probe_cutoff", frozen)
                if cutoff is None and not updated and len(parts) == 4:
                    end = parts[3].split("|", 1)[0].split()
                    cutoff = dict(zip(end[::2], end[1::2])).get("cutoff")
            for step in tried:
                ready = int(fields[f"ready{step}"])
                visits = int(fields[f"probe{step}"])
                cpu = float(fields[f"cpu{step}"])
                if (ready not in (0, 1) or (hit == step and not ready)
                        or visits < 0 or not math.isfinite(cpu) or cpu < 0):
                    raise ValueError(f"invalid probe fields at step {step}")
                if progress is not None:
                    outcome = "miss" if hit != step else ("exact" if updated else "cutoff")
                    progress.append((number, optional(depth, int), step, optional(cutoff),
                                     optional(fields.get("frozen")), optional(fields.get(f"best{step}")),
                                     optional(fields.get(f"gl{step}")), optional(fields.get(f"gl_loss{step}")),
                                     ready, visits, optional(fields.get(f"leaves{step}"), int), cpu, outcome))
                for counts in (steps[step], total):
                    counts.add(hit == step, updated, visits, cpu)
        except (KeyError, ValueError) as exc:
            raise ValueError(f"Invalid live probe on DNN line {number} ({exc})") from exc
    return steps, total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", help="exported dnn.txt.gz")
    parser.add_argument("--if-present", action="store_true", help="emit nothing if no live probes were recorded")
    parser.add_argument("--progress", action="store_true", help="write per-probe CSV instead of totals")
    args = parser.parse_args()
    progress = [] if args.progress else None
    try:
        with gzip.open(args.trace, "rt") as trace:
            steps, total = analyze(trace, progress)
    except (OSError, EOFError, ValueError) as exc:
        parser.error(str(exc))
    if not total.attempts:
        if not args.if_present:
            print("No live probes recorded.")
        return
    if progress is not None:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(PROGRESS)
        writer.writerows(progress)
        return
    print("Live RC probes by CP iteration. Probe CPU seconds are included in the cut phase.")
    print("Cutoff hits prove the target. Exact hits find and verify a better incumbent.")
    print(" step  attempts cutoff_hits exact_hits  misses       visits        cpu_s   miss_cpu_s")
    for step, counts in steps.items():
        print(counts.row(step))
    print(total.row("total"))


if __name__ == "__main__":
    main()
