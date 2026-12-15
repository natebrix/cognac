"""Price the proposed sko49 sampling change on the old frontier. No AWS access."""
from collections import Counter, defaultdict
import csv
import gzip
import json
from math import fsum
from pathlib import Path
import shlex
from statistics import mean
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
PHASE = ROOT / "infra/phase1"
RUNS = PHASE / "runs"
sys.path.insert(0, str(ROOT))
from experiments.sko42_ab.arms_by_depth import read, factor
from experiments.estimator_replay.replay import Tree, load_trace


def check_recipe():
    spec = (PHASE / "specs/sko49-est-rc.spec").read_text()
    opts = dict(t.split("=", 1) for t in shlex.split(spec, comments=True))
    env = dict(t.split("=", 1) for t in opts["ESTIMATE_ENV"].split())
    assert opts["ESTIMATE_DECIDE"] == "off" and opts["ESTIMATE"].endswith(":a0.03")
    assert env["QAP_EST_MIN_DIVES"] == "2" and opts["INCUMBENT"] == "23388"
    assert opts["DATA"] == "qaplib/sko49t.dat" and opts["FLAGS"] == "-s SYM/sko49t.sym"
    rates = dict(t.split(":") for t in env["QAP_EST_SAMPLE_DEPTHS"].split(","))

    def blocks(par):
        exe = ROOT / "latest/bnbdrv"
        text = subprocess.check_output([exe, "--print-blocks", "-p", par], cwd=exe.parent, text=True)
        return [line.split() for line in text.splitlines() if line.startswith("block ")]

    original = blocks(PHASE / "recipes/sko49_d2r10_sb_r12_hocp_sbd2.par")
    candidate = blocks(ROOT / opts["PARAMS"])
    changes = {"cut.rc_child_two_sided": 1, "cut.rc_child_nodes": 20000, "cut.rc_auto_scale": 1}
    assert len(original) == len(candidate) == 10
    for old, new in zip(original, candidate):
        if old[1] == "*":
            assert old == new  # Fallback with no DNN phase.
            continue
        for key, value in changes.items():
            old[old.index(key + "=0")] = f"{key}={value}"
        assert new == old and "cut.rc_probe_nodes=0" in new
    print(f"Verified {len(candidate)} blocks. Two-sided 20k child screen, automatic scale, live off.")
    return {int(d): float(p) for d, p in rates.items()}


def frontier(rates):
    path = RUNS / "sko49-est-261204/dives"
    with (path / "units.tsv").open() as f:
        units = list(csv.DictReader(f, delimiter="\t"))
    with gzip.open(path / "dives.jsonl.gz", "rt") as f:
        records = [json.loads(line) for line in f if line.strip()]
    strata, dives = {}, defaultdict(list)
    pending = Counter()
    for unit in units:
        if unit["status"] != "merged":
            pending[int(unit["depth_min"])] += 1
            continue
        for row in records[int(unit["line_from"]):int(unit["line_to"])]:
            if row["type"] == "stratum":
                assert row["key"] not in strata
                strata[row["key"]] = row
            elif row["type"] == "dive":
                dives[row["key"]].append(row)
    assert dives.keys() <= strata.keys()
    actual, priced = Counter(), Counter()
    estimates = {}
    for k, s in strata.items():
        d = s["depth"]
        cost = (s["setup_cpu"] + fsum(r["cost"] for r in dives[k])) / 3600
        actual[d] += cost
        # Historical workload only. Keep the frontier and effort per sampled start fixed.
        priced[d] += cost * rates.get(d, 1) / s["pi"]
        below = mean(r["cpu"] for r in dives[k]) if dives[k] else 0
        estimates[k] = (s["exact_cpu"] + below) / s["pi"] / 3600
    top = max(estimates, key=estimates.get)
    print(f"Old merged starts {len(strata)}, pending units {sum(pending.values())} ({pending[2]} with depth 2)")
    print(f"Largest estimated contribution {estimates[top]:,.0f} CPU h at {top}")
    print("Estimator CPU h on old merged starts, holding work per sampled start fixed")
    for d in sorted(actual):
        print(f"  d{d}  {actual[d]:8.2f} -> {priced[d]:8.2f}")
    print(f"  all {sum(actual.values()):8.2f} -> {sum(priced.values()):8.2f}")


def opportunities():
    off, live = [RUNS / ("sko42-next-" + arm) for arm in ("off", "adaptive")]
    a, b = read(off), read(live)
    with (live / "live_progress.csv").open() as f:
        missed = fsum(float(r["cpu_s"]) for r in csv.DictReader(f) if r["outcome"] == "miss")
    cpu = json.loads((live / "status.json").read_text())["cpu_s"]
    print(f"sko42 adaptive misses {missed/3600:.3f} CPU h ({missed/cpu:.2%} of solve)")
    for speed in (1, factor(b, a)):
        delta = []
        for deep in (False, True):
            x, y = (fsum(v for d, v in host[0].items() if (d >= 5) == deep) for host in (a, b))
            delta.append(y / speed / x - 1)
        print(f"  speed factor {speed:.5f}  CPU change d0-4 {delta[0]:+.2%}, d5+ {delta[1]:+.2%}, "
              f"hypothetical 9/91 mix {0.09*delta[0]+0.91*delta[1]:+.2%}")
    for run, n in (("tai60b-next-base", 60), ("sko42-next-off", 42)):
        t = Tree(load_trace(str(RUNS / run / "nodes.txt.gz")))
        parents = [i for i, children in enumerate(t.kids)
                   if t.depth[i] >= 3 and 100*len(children) > 36*(n-t.depth[i])]
        leaves = [j for i in parents for j in t.kids[i] if not t.branched[j]]
        seconds = fsum(t.cpu[j] for j in leaves)
        print(f"{run} d3+ over 36% final width: {len(parents)} parents, {len(leaves)} terminal records, "
              f"{seconds/3600:.3f} CPU h ({seconds/t.C[t.root]:.2%} of trace)")


if __name__ == "__main__":
    frontier(check_recipe())
    opportunities()
