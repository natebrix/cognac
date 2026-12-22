"""Paired, frozen-only tai60b tests on two saved, root-generated frontiers.

From the repository root with a production build, use a fresh output
directory. Regenerating the ancestors can take hours.

    d=experiments/triangle_slack/tai60b
    python3 -B "$d/replay.py" latest/bnbdrv /path/to/ancestors root
    python3 -B "$d/replay.py" latest/bnbdrv /path/to/ancestors ancestors --jobs 2
    python3 -I experiments/admm_loop/early_rc/validation/roots.py \
        latest/bnbdrv /path/to/ancestors /tmp/roots --jobs 2

The input folder contains root.state, a/ and b/ with first-in, first,
parent-in and parent checkpoints, their .nodes traces and the warm store.
Both arms set cut.zone=0 to omit CP. The treatment alone enables the
100k frozen check. No resulting work unit is returned to a live search.
The input SHA-256 covers the node line, inherited metadata (including
the pool) and SHA-256 of the fp32 warm token, excluding machine paths.
Positions are one-based indices into the saved frontier.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import math
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "large"))
from frontier import ROOT, State, _history, _warm

RECIPE = ROOT / "infra/phase1/recipes/tai60b_rc.par"
PARENTS = {"a": "44:58,43:45", "b": "44:45,43:58"}
PREVIOUS = {f"1:{j}" for j in (19, 24, 29, 33, 39, 59)}
LIMIT = 100000
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("QAP_", "DNN_"))}
ENV.update(OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OMP_NUM_THREADS="1")


def history(node):
    fields = node.split()
    rows = fields[65:65+int(fields[4])]
    return ",".join(f"{i}:{fields[5+int(i)]}" for i in rows)


def check_input(previous, current, path):
    """Both one-node restart files must occur verbatim in their predecessor."""
    (node, warm), = current.nodes
    if (history(node) != path or previous.settings != current.settings or
            previous.root_bound != current.root_bound or current.obj != 608215055 or current.found or
            sum(node == n and w.text == warm.text for n, w in previous.nodes) != 1):
        raise ValueError(f"Unverified restart at {path}")


def select(source):
    root = State(source / "root.state")
    trace, = (source / "root.nodes").read_text().splitlines()
    if trace.split()[:3] != ["node", "0", "-"] or int(trace.split()[10]) != len(root.nodes):
        raise ValueError("Missing root frontier")
    _warm(root, [-1]*60, 60)
    for name, path in PARENTS.items():
        folder = source / name
        state = root
        for tag, fixes in (("first", path.split(",")[0]), ("parent", path)):
            check_input(state, State(folder / f"{tag}-in.state"), fixes)
            state = State(folder / f"{tag}.state")
            trace, = (folder / f"{tag}.nodes").read_text().splitlines()
            t = trace.split()
            if (state.n != 60 or state.obj != 608215055 or state.found or state.settings != root.settings or
                    state.root_bound != root.root_bound or t[2] != fixes or t[7] != "B" or
                    int(t[10]) != len(state.nodes) or any(not history(n).startswith(fixes+",") for n, _ in state.nodes)):
                raise ValueError(f"Incorrect frontier at {fixes}")
        perm = [-1]*60
        for fix in path.split(","):
            i, j = map(int, fix.split(":"))
            perm[i] = j
        _warm(state, perm, 58)
        warm = state.nodes[0][1]
        sha = hashlib.sha256(Path(warm.ref).read_bytes()).hexdigest()
        old = _history(path, 3)
        children = [history(n).split(",")[-1] for n, _ in state.nodes]
        if len(set(children)) != len(children) or any(not c.startswith("1:") for c in children):
            raise ValueError("Expected a single branch on row 1")
        # Pre-specified strata. Keep the first two new children in saved order,
        # plus all historically cut-fathomed children actually retained here.
        first = [c for c in children if c not in PREVIOUS][:2]
        cut = [c for c in children if old[c][0] == "C"]
        if set(first) & set(cut) or len(first) != 2 or set(cut) & PREVIOUS:
            raise ValueError("Unexpected overlap in replay strata")
        state.zero_stats()
        for fix in first + cut:
            index = children.index(fix)
            node, _ = state.nodes[index]
            digest = hashlib.sha256((node+"\n"+warm.text.rpartition(" ")[0]+"\n"+sha).encode()).hexdigest()
            row = dict(parent=name, path=path, position=index+1, child=fix,
                       stratum="first" if fix in first else "historical-C",
                       historical=old[fix][0], input_sha256=digest)
            yield row, state, index


def recipe_hash(solver, recipe, source_settings, budget):
    """Reconstruct the ancestor policy hash, allowing only the intended changes."""
    def dump(option):
        return subprocess.check_output([solver, "-p", recipe, option], cwd=ROOT/"latest", env=ENV, text=True)

    # Replicate latest/settings.C hash_text and verify it against this binary.
    settings = dump("--print-settings").splitlines()
    hashed, = [x.split()[3] for x in settings if x.startswith("settings ")]
    wide = set("ship.bits dnn.warm dnn.ext pool.on dnn.amx cut.grid cut.side cut.regions "
               "cut.regions.hash dnn.warm_y est.xbar est.xbar_mix".split())
    prefix = ""
    explicit = {}
    for line in settings:
        if line.startswith("setting ") and line.endswith((" policy", " experiment")):
            _, k, v, src, _ = line.split()
            if k in wide:
                prefix += k + "=" + v.strip('"') + "\n"
            if src != "default":
                explicit[k] = v
    blocks = dump("--print-blocks").split("hashed blocks\n")[1]

    def fnv(s):
        x = 1469598103934665603
        for b in s.encode():
            x = ((x ^ b) * 1099511628211) % (1 << 64)
        return f"{x:016x}"

    if fnv(prefix+blocks) != hashed:
        raise ValueError("Hash algorithm changed")
    # The saved frontiers may predate both the CP and frozen probe keys.
    # Only remove missing settings at their off/default values.
    blocks = blocks.replace(" cut.zone=0 ", " cut.zone=1 ").replace(
        f" cut.rc_frozen_nodes={budget} ", " cut.rc_frozen_nodes=0 ")
    old = blocks.replace(" cut.rc_frozen_nodes=0 ", " ")
    older = old.replace(" cut.rc_probe_max=30 cut.rc_probe_nodes=0 ", " ")
    src = dict(kv.split("=", 1) for kv in source_settings[1:])
    expected = dict(src, **{"cut.zone": "0", "cut.rc_frozen_nodes": str(budget)})
    if (src["par.hash"] != fnv(RECIPE.read_text()) or source_settings[0] not in
            {fnv(prefix+b) for b in (blocks, old, older)} or
            explicit != dict(expected, **{"par.hash": fnv(recipe.read_text())})):
        raise ValueError("Unexpected change to the recorded tai60b policy")
    return hashed


def run(solver, out, tag, arm, recipe, checkpoint):
    base = out / f"{tag}-{arm}"
    env = dict(ENV, QAP_NODE_TRACE=f"{base}.nodes", QAP_DNN_TRACE=f"{base}.dnn", QAP_RC_TRACE=f"{base}.rc")
    depth = len(history(State(checkpoint).nodes[0][0]).split(","))
    with base.with_suffix(".log").open("x") as f:
        subprocess.run([solver, "-p", recipe, "--allow-settings-change", "-r", checkpoint, "-d", str(depth),
                        "../qaplib/tai60b.dat"], cwd=ROOT/"latest", env=env,
                       stdout=f, stderr=subprocess.STDOUT, check=True)
    print("Finished", tag, arm, flush=True)


def read_arm(base, fixes, settings):
    lines = base.with_suffix(".log").read_text().splitlines()
    if not any(x.startswith("settings ") and x.split()[3] == settings for x in lines):
        raise ValueError(f"Settings mismatch for {base}")
    node, = base.with_suffix(".nodes").read_text().splitlines()
    line, = base.with_suffix(".dnn").read_text().splitlines()
    _, first, cut, *_ = line.split(" | ")
    d = dict(zip(first.split()[1::2], first.split()[2::2]))
    if (node.split()[2] != fixes or d["warm"] != "1" or d["pool"] != "1" or cut != "cut 0" or
            int(d["kept"]) < 1 or "retry" in d):
        raise ValueError(f"Unexpected first solve for {base}")
    rc = base.with_suffix(".rc")
    if not rc.exists():
        return d, {}
    record, = rc.read_text().splitlines()
    trace = dict(zip(record.split()[::2], record.split()[1::2]))
    if trace["fixes"] != fixes or int(trace["m"]) != 60-len(fixes.split(",")) or trace["parent_nodes"] != "0":
        raise ValueError(f"Unexpected search for {base}")
    return d, trace


def case_tag(row):
    if row["parent"] in ("a", "b"):
        return row["parent"] + row["child"].split(":")[-1]
    return row["parent"] + "_" + row["child"].replace(":", "_")


def compare(out, row, hashes):
    tag = case_tag(row)
    fixes = row["path"] + "," + row["child"]
    (plain, old), (probe, trace) = [read_arm(out/f"{tag}-{a}", fixes, hashes[a]) for a in ("off", "on")]
    natural = plain["status"] == "fathomed"
    hit = trace.get("frozen_hit") == "1"
    if (old or bool(trace) == natural or any(plain[k] != probe[k] for k in ("primal", "iters", "kept", "dropped")) or
            not hit and any(plain[k] != probe[k] for k in ("status", "lb")) or
            hit and (probe["status"] != "fathomed" or float(probe["lb"]) != 608215055)):
        raise ValueError(f"Arm disagreement for {tag}")
    if trace and (trace["frozen_it"] != plain["iters"] or trace["frozen_ready"] != "1" or
                  not math.isclose(float(trace["frozen_best"]), float(plain["lb"]), rel_tol=0, abs_tol=0.000051) or
                  not 1 <= int(trace["frozen_visits"]) <= LIMIT):
        raise ValueError(f"Probe disagreement for {tag}")
    result = dict(row, iterations=plain["iters"], first_lb=plain["lb"], baseline_status=plain["status"],
                  baseline_s=plain["cpu"], probe_solve_s=probe["cpu"])
    result.update((k, trace.get("frozen_"+k, "")) for k in ("gl", "visits", "hit", "cpu"))
    return result


def pairs(solver, out, cases, jobs, collect, filename="roots.csv"):
    out.mkdir(exist_ok=collect, parents=True)
    if not cases or len({case_tag(row) for row, _, _ in cases}) != len(cases):
        raise ValueError("Need at least one case and unique tags")
    if any(state.settings != cases[0][1].settings for _, state, _ in cases):
        raise ValueError("Cases must share a solver policy")
    recipes, hashes = {}, {}
    for arm, budget in (("off", 0), ("on", LIMIT)):
        recipe = recipes[arm] = out / f"{arm}.par"
        if not collect:
            recipe.write_text(RECIPE.read_text().replace("cut.zone = 1", f"cut.zone = 0\ncut.rc_frozen_nodes = {budget}"))
        hashes[arm] = recipe_hash(solver, recipe, cases[0][1].settings, budget)
    for row, state, idx in cases:
        checkpoint = out / f"{case_tag(row)}.state"
        if not collect:
            state.write(str(checkpoint), nodes=[state.nodes[idx]])
        check_input(state, State(checkpoint), row["path"]+","+row["child"])
    if collect:
        for row, state, _ in cases:
            saved = State(out / f"{case_tag(row)}.state")
            check_input(state, saved, row["path"]+","+row["child"])
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = []
            for k, (row, _, _) in enumerate(cases):
                tag = case_tag(row)
                checkpoint = out / f"{tag}.state"
                for arm in (("off", "on") if k % 2 == 0 else ("on", "off")):
                    futures.append(pool.submit(run, solver, out, tag, arm, recipes[arm], checkpoint))
            for f in futures:
                f.result()
    results = [compare(out, row, hashes) for row, _, _ in cases]
    with (out / filename).open("w", newline="") as f:
        writer = csv.DictWriter(f, results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("solver", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--collect", action="store_true", help="check existing logs and rebuild roots.csv")
    args = parser.parse_args()
    out, solver = args.out.resolve(), args.solver.resolve()
    cases = list(select(args.source.resolve()))
    pairs(solver, out, cases, args.jobs, args.collect)


if __name__ == "__main__":
    main()
