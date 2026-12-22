"""Run one tai80b node locally. Archive its traces, timing and reusable warm state."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE)]
from coord.common import State, read_instance, verify_incumbent
from evidence import score

DATA = ROOT / "qaplib/tai80b.dat"
UB = 818415044


def recipe(short, control, hyper=None):
    text = (HERE / "pilot.par").read_text()
    if hyper:
        # Rows on four or more members of a region (cut.hyper, RUNNING.md).
        if "cut.cp = 100:1000\n" not in text:
            raise ValueError("Missing cut.cp")
        text = text.replace("cut.cp = 100:1000\n", f"cut.cp = 100:1000\ncut.hyper = {hyper}\n")
    if short:
        # Force a first-solve give-up as soon as a 50-step gap comparison
        # is available. Leave room for one early check on the warm child.
        change = {
            "cut.rc_probe_nodes": "5000", "cut.rc_probe_late": "0",
            "cut.rc_nodes": "25000", "cut.rc_child_nodes": "1000",
            "cut.rc_frozen_nodes": "5000", "dnn.giveup": "60\ndnn.gap_ratio = 0.000001",
            "dnn.giveup_warm": "60", "cut.cp_iters": "12",
        }
        lines = text.splitlines()
        lines[0] = "# Short tai80b smoke test"
        for i, line in enumerate(lines):
            key = line.partition(" = ")[0]
            if key in change:
                lines[i] = key + " = " + change.pop(key)
        if change:
            raise ValueError(f"Missing settings {list(change)}")
        text = "\n".join(lines) + "\n"
    if control:
        text = text.replace("cut.rc_max_free = 80", "cut.rc_max_free = 60")
    return text


def child_name(case, pick):
    return f"{case}-{pick}" if pick else case


def child_input(folder, case, pick=0):
    # Select a child that was actually shipped. The published permutation
    # is used only to identify it, never as an incumbent or guide.
    state = State(folder / "root.state")
    if state.n != 80 or state.found or state.obj != UB or state.counters[0] != 1:
        raise ValueError("Expected one processed root without an incumbent update")
    _, _, *perm = map(int, (ROOT / "QAPSOLN/tai80b.sln").read_text().split())
    choices = []
    for line, warm in state.nodes:
        p = list(map(int, line.split()[5:85]))
        (i, j), = [(r, s) for r, s in enumerate(p) if s >= 0]
        if (perm[i] == j+1) == (case == "path"):
            choices.append((line, warm))
    if not choices or (case == "path" and len(choices) != 1):
        raise ValueError(f"No eligible {case} child, check the root trace")
    if pick >= len(choices):
        raise ValueError(f"The root has {len(choices)} {case} children: --pick 0 to {len(choices)-1}")
    chosen = choices[pick]  # off the path in checkpoint order; the first unless picked
    if not chosen[1] or not chosen[1].ref or not Path(chosen[1].ref).is_file():
        raise ValueError("Missing warm start")
    dest = folder / (child_name(case, pick) + ".input")
    state.zero_stats()
    state.write(str(dest), nodes=[chosen])
    return dest


def record(folder, case):
    """Summarize a one-node replay, excluding machine-specific warm paths."""
    stem = folder / case
    state = State(stem.with_suffix(".state"))
    if state.n != 80 or state.counters[0] != 1:
        raise ValueError("Expected only one processed node")
    if state.found:
        ok, error = verify_incumbent(read_instance(DATA), state.obj, state.perm)
        if not ok:
            raise ValueError(error)
    info = dict(settings=state.settings[0], solver_cpu_s=round(state.times[0], 6),
                objective=int(state.obj) if state.found else None, children=len(state.nodes))
    for tag in ("node", "dnn", "rc", "metrics"):
        path = stem.with_suffix("." + tag)
        if tag == "rc" and not path.exists():
            continue
        info[tag], = path.read_text().splitlines()
    if state.nodes:
        warm = state.nodes[0][1]
        if not warm or not warm.ref or any(w is not warm for _, w in state.nodes):
            raise ValueError("Expected one shared external warm start")
        rows = [line for line, _ in state.nodes]
        rows.append(warm.text.rpartition(" ")[0])
        info["frontier_sha256"] = sha256("\n".join(rows).encode()).hexdigest()
        digest = sha256()
        with Path(warm.ref).open("rb") as f:
            for block in iter(lambda: f.read(1024*1024), b""):
                digest.update(block)
        info["warm_sha256"] = digest.hexdigest()
        info["warm_bytes"] = Path(warm.ref).stat().st_size
    return info


def run(folder, case, solver, short, control, hyper=None, variant=None, changes=(), pick=0):
    if score("tai80b") != UB - 1:
        raise ValueError("Unexpected reference objective")
    par = folder / ("short.par" if short else "pilot.par")
    text = recipe(short, control, hyper)
    if case == "root":
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "warm").mkdir()
        with par.open("x") as f:
            f.write(text)
        args = ["-d", "0", "-u", str(UB)]
    else:
        if par.read_text() != text:
            raise ValueError("Use the root's settings and solver for each child")
        args = ["-d", "1", "-r", child_input(folder, case, pick)]
        if variant:
            # A diagnostic variant of a child: the root's recipe with the given settings replaced,
            # under its own name beside the child's files, which it leaves alone.
            lines = text.splitlines()
            for change in changes:
                key, _, value = change.partition("=")
                hits = [i for i, line in enumerate(lines) if line.partition(" = ")[0] == key]
                if not hits:
                    raise ValueError(f"The recipe has no setting {key}")
                lines[hits[0]] = f"{key} = {value}"  # the first is the [settings] value
            par = folder / (variant + ".par")
            with par.open("x") as f:
                f.write("\n".join(lines) + "\n")
            args.append("--allow-settings-change")

    env = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1",
               QAP_DNN_WARM_DIR=str(folder / "warm"), QAP_DNN_TRACE_HIST="1")
    name = variant or child_name(case, pick)
    if variant:
        env["QAP_DNN_TRACE_FIRST"] = "1"  # the first solve's value at each check (| fhist)
    stem = folder / name
    for tag in ("NODE", "DNN", "RC"):
        env["QAP_" + tag + "_TRACE"] = str(stem.with_suffix("." + tag.lower()))
    after = stem.with_suffix(".state")
    start = time.monotonic()
    with stem.with_suffix(".log").open("x") as log:
        subprocess.run([solver, "-p", par, "-o", after, *args, DATA], cwd=ROOT / "latest",
                       env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    rss = usage.ru_maxrss // (1024 if sys.platform == "darwin" else 1)
    cpu = usage.ru_utime + usage.ru_stime
    metrics = f"rc 0 wall_s {time.monotonic()-start:.4f} process_s {cpu:.4f} peak_rss_KiB {rss}"
    stem.with_suffix(".metrics").write_text(metrics + "\n")
    print(metrics)
    summary = record(folder, name)
    stem.with_suffix(".json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Solver CPU {summary['solver_cpu_s']:.3f} s, {summary['children']} open children")
    for suffix in (".node", ".rc"):
        path = stem.with_suffix(suffix)
        if path.is_file():
            print(path.read_text().strip())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="new output directory, then reuse it for children")
    p.add_argument("case", choices=["root", "path", "sibling"])
    p.add_argument("--solver", type=Path, default=ROOT / "latest/bnbdrv")
    p.add_argument("--full", action="store_true", help="use full budgets, potentially many hours")
    p.add_argument("--control", action="store_true", help="retain the 60-free limit")
    p.add_argument("--hyper", metavar="K:S[:T]", help="set cut.hyper, e.g. 300:6 or 3000:6:200 (default: unset)")
    p.add_argument("--variant", metavar="NAME", help="a child again under this name, with --set changes and the first solve's checks in its trace")
    p.add_argument("--set", metavar="KEY=VALUE", action="append", default=[], help="with --variant: replace a setting of the recipe")
    p.add_argument("--pick", metavar="N", type=int, default=0, help="with sibling: the root's N-th child off the path, from 0, as sibling-N (default: the first, as sibling)")
    a = p.parse_args()
    if a.set and not a.variant or a.variant and a.case == "root":
        p.error("--set needs --variant, and a variant is a child")
    if a.pick < 0 or a.pick and a.case != "sibling":
        p.error("--pick takes a sibling's number, from 0")
    run(a.folder.resolve(), a.case, a.solver.resolve(), not a.full, a.control, a.hyper, a.variant, a.set, a.pick)
