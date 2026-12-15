"""Offline checks of the resolved solver blocks and the historical admission counts."""
from collections import Counter
import csv
from pathlib import Path
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LATEST = ROOT / "latest"
PHASE = ROOT / "infra/phase1"
GATES = {"cut.rc_probe_cp_gap": "0.00125", "cut.rc_probe_gl_gap": "0.001", "cut.rc_probe_record": "1"}


def blocks(par):
    result = subprocess.check_output(
        [LATEST / "bnbdrv", "--print-blocks", "-p", ROOT / par], cwd=LATEST, text=True)
    lines = [line for line in result.splitlines() if line.startswith("block ")]
    assert lines and any(" | dnn cut." in line for line in lines)
    return lines


def check_spec(name, changes):
    spec = PHASE / "specs" / f"{name}-next.spec"
    args = dict(token.split("=", 1) for token in shlex.split(spec.read_text(), comments=True))
    arms = dict(token.split("=", 1) for token in args["ARMS"].split())
    assert args["RUN"] == f"{name}-next" and arms.keys() == changes.keys()
    control = blocks(arms[next(iter(changes))])
    for arm, overrides in changes.items():
        expected = []
        for line in control:
            if " | dnn cut." in line:
                for key, value in overrides.items():
                    old, = [t for t in line.split() if t.startswith(key + "=")]
                    assert old != f"{key}={value}"
                    line = line.replace(old, f"{key}={value}")
            expected.append(line)
        assert blocks(arms[arm]) == expected, arm
    print(f"{name}  {len(arms)} arms verified across {len(control)} solver blocks")


def replay(exe, name, folder, expected):
    with (folder / "live_progress.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert all(r["ready"] == "1" for r in rows)
    lines = "".join("{node} {cutoff} {best} {gl}\n".format(**r) for r in rows)
    actions = subprocess.check_output([exe], text=True, input=lines).splitlines()
    assert len(actions) == len(rows)
    counts = Counter(actions)
    hits = Counter()
    for action, row in zip(actions, rows):
        if row["outcome"] != "miss":
            assert action == "walk", row
            hits[row["outcome"]] += 1
    assert (len(rows), counts["cp"], counts["gl"] + counts["record"],
            hits["cutoff"], hits["exact"]) == expected
    print(f"{name}  {len(rows)} checks  {counts['cp']} CP skips  {counts['gl']} GL skips  "
          f"{counts['record']} record skips  {counts['walk']} walks  "
          f"{hits['cutoff']} cutoff proofs  {hits['exact']} exact")


if __name__ == "__main__":
    check_spec("tai60b", {"base": {}, "adaptive": GATES, "compact": {"cut.rc_compact": "1"},
                          "sweeps": {"cut.cp_sweeps": "2:1"}})
    check_spec("sko42", {"off": {}, "adaptive": {**GATES, "cut.rc_probe_late": "1",
                          "cut.rc_probe_nodes": "2000000", "cut.rc_probe_max": "42"}})
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "policy"
        subprocess.run(["c++", "-std=c++17", "-I", LATEST, HERE / "policy.cpp", "-o", exe], check=True)
        replay(exe, "tai60b", PHASE / "runs/tai60b-probe2m", (1258, 192, 476, 134, 1))
        replay(exe, "sko42 (original trace)", HERE.parent / "coverage/observed", (5409, 2497, 346, 843, 1))
