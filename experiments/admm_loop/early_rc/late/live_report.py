"""Summarize live reduced-cost probes by CP iteration in a Phase 1 DNN export.

A skip<step> field marks a policy decision before the walk. Keep its setup
cost in the progress row and the skip table, outside attempts and misses.
Without that field, a failed certificate still counts as an attempted probe.
"""
import argparse
from collections import Counter
import csv
from dataclasses import dataclass, field
import gzip
import math
import sys


STEPS = (100, 250, 500, 750, 1000)
SKIPS = ("cp", "gl", "record")


@dataclass
class Counts:
    attempts: int = 0
    cutoff: int = 0
    exact: int = 0
    visits: int = 0
    cpu: float = 0
    miss_cpu: float = 0
    skips: Counter = field(default_factory=Counter)
    skip_cpu: float = 0

    def add(self, hit, updated, visits, cpu, skip=None):
        if skip:
            self.skips[skip] += 1
            self.skip_cpu += cpu
            return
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

    def skip_row(self, label):
        skips = "".join(f" {self.skips[reason]:11}" for reason in SKIPS)
        return f"{label:>5}{skips} {self.skip_cpu:12.6f} {self.cpu + self.skip_cpu:14.6f}"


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
        if "probe" not in line and "ready" not in line and "skip" not in line:
            continue
        parts = line.split("|", 3)
        if len(parts) < 3:
            continue
        words = parts[2].split()
        keys = words[::2]
        # Older cut.hyper traces used "active" for both the whole cut
        # pool and its hyper subset. Only rename the second in that layout.
        if "cp" in keys and keys.count("active") == 2:
            i = keys.index("cp")
            if keys[i:i+6] == ["cp", "active", "stalled", "gaveup", "hyper", "active"]:
                keys[i+5] = "hyper_active"
        fields = dict(zip(keys, words[1::2]))
        # probe10 and probe50 may be placeholders. Every late check has a
        # ready flag, including failed certificates and policy skips.
        checks = [step for step in STEPS if f"ready{step}" in fields]
        try:
            skip_keys = {key for key in keys if key.startswith("skip")}
            if skip_keys and not skip_keys <= {f"skip{step}" for step in checks}:
                raise ValueError("skip without a matching live check")
            if not checks:
                continue
            if len(words) != len(fields)*2:
                raise ValueError("unpaired or duplicate cut fields")
            hit = int(fields["probe_hit"])
            updated = int(fields.get("probe_updated", 0))
            if (fields["cut"] != "1" or hit not in (0, checks[-1])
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
            for step in checks:
                ready = int(fields[f"ready{step}"])
                visits = int(fields[f"probe{step}"])
                cpu = float(fields[f"cpu{step}"])
                if (ready not in (0, 1) or (hit == step and not ready)
                        or visits < 0 or not math.isfinite(cpu) or cpu < 0):
                    raise ValueError(f"invalid probe fields at step {step}")
                skip = fields.get(f"skip{step}")
                if skip is not None:
                    gl = float(fields[f"gl{step}"])
                    if (skip not in SKIPS or ready or visits or int(fields[f"leaves{step}"])
                            or (gl != -math.inf if skip == "cp" else not math.isfinite(gl))):
                        raise ValueError(f"invalid skipped probe at step {step}")
                if progress is not None:
                    outcome = f"skip_{skip}" if skip else "miss"
                    if hit == step:
                        outcome = "exact" if updated else "cutoff"
                    progress.append((number, optional(depth, int), step, optional(cutoff),
                                     optional(fields.get("frozen")), optional(fields.get(f"best{step}")),
                                     optional(fields.get(f"gl{step}")), optional(fields.get(f"gl_loss{step}")),
                                     ready, visits, optional(fields.get(f"leaves{step}"), int), cpu, outcome))
                for counts in (steps[step], total):
                    counts.add(hit == step, updated, visits, cpu, skip)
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
    if not total.attempts and not total.skips:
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
    if total.skips:
        print("Policy skips are excluded above. Combined CPU includes attempts and skips.")
        print(" step     skip_cp     skip_gl skip_record   skip_cpu_s combined_cpu_s")
        for step, counts in steps.items():
            print(counts.skip_row(step))
        print(total.skip_row("total"))


if __name__ == "__main__":
    main()
