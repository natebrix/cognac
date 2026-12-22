"""A run from before params version 2 (Dec 6, 2026; git tag params-v1), brought to version 2 in place, so that
the solver on main resumes it, dives it and samples it (docs/params_v2_design.md, "Runs from before it").

    python3 -m coord.qapctl params-v2 RUN --backend B --allow-legacy-state [--to V2.par]

What version 1 left in a run that version 2 reads otherwise:
  - runs/RUN/params.par, a version-1 file: replaced by its translation (tools/params_v1_to_v2.py), or by --params
    (relative to latest/), which must resolve every node as the version-1 file does (the translator's check);
  - every state file the run will read again (each unmerged unit's input and checkpoint, and the totals): the
    header's strategy count (levels then, blocks now), the statistics by strategy (n_strat by depth, t_strat by
    strategy) and the settings record (its hash is what the solver checks on -r).
A legacy checkpoint has no record of its problem. After the operator verifies the original data and symmetry
rules, --allow-legacy-state binds it to that problem. Any existing identity must match. The same State writer as
the coordinator preserves warm starts and references to runs/RUN/warm/. Statistics by strategy move to the block
that takes the same nodes at that depth (the translator's two models: at depth d, the nodes of level i are those of
block j); a level's CPU, which a state keeps by strategy alone, is shared among its blocks by their nodes.

Nothing is lost: each file is kept as it was under runs/RUN/params-v1/ before it is rewritten, and the run record
says what was converted (params_v2). The run must be paused or stopped with nothing in flight. A conversion cut
short can be run again: a state already converted is skipped, and params.par changes last.
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
import time

from .common import ROOT, SOLVER, State, run_key, solver_problem_id, unit_key


def _translator():
    """tools/params_v1_to_v2.py, imported only by the conversion: tools/ is not in the archive an instance
    builds from (infra/phase1/launch.sh), and the coordinator and the worker import this module (require_v2).
    Imported at load time, it stopped every coordinator in the coord gate of sko42-261207's four arms (Dec 7)."""
    d = os.path.join(ROOT, "tools")
    if d not in sys.path:
        sys.path.insert(0, d)
    import params_v1_to_v2
    return params_v1_to_v2

BUSY = ("leased", "done", "returned", "failed")
NEEDS = ("(a run from before params version 2, Dec 6, 2026. Verify its original data and symmetry before "
         "`qapctl params-v2 {run} --allow-legacy-state`, or run it from git tag params-v1)")


def is_v2(text):
    """a version-2 params file: named sections, a [block] among them"""
    return re.search(r"^\s*\[block\s", text, re.M) is not None


def require_v2(b, run_id, what):
    """SystemExit when run RUN's params file is of version 1: main's solver refuses it and the run's states"""
    data = b.get_bytes(run_key(run_id, "params.par"))
    if data is not None and not is_v2(data.decode(errors="replace")):
        raise SystemExit(f"{what}: run {run_id} ran under params version 1 " + NEEDS.format(run=run_id))


def print_settings(solver, sdir, params, flags, env):
    r = subprocess.run([solver, "--print-settings", "-p", params] + list(flags), cwd=sdir, capture_output=True,
                       text=True, env=env)
    return r.stdout + r.stderr


def block_count(text):
    """the solver's "blocks N in this order ..." line (latest/params.C params_dump)"""
    m = re.search(r"^blocks (\d+) ", text, re.M)
    if not m:
        raise SystemExit(f"no block count in the solver's --print-settings:\n{text[-500:]}")
    return int(m.group(1))


def strategy_map(v1_path, v2_path, rows):
    """{(depth, level): block} for every depth below rows: the block that takes, at that depth, the nodes the
    level took (both models on the translator's gap grid); (m1, m2, map)"""
    pv = _translator()
    v1, v2 = pv.V1Model(v1_path), pv.V2Model(v2_path)
    grid = pv.gap_grid(v1, v2)
    seen = {}
    for d in range(rows):
        for g in grid:
            seen.setdefault((d, v1.level(d, g)), set()).add(v2.block_index(d, g))
    split = {k: sorted(v) for k, v in seen.items() if len(v) > 1}
    if split:
        (d, i), js = next(iter(split.items()))
        raise SystemExit(f"params-v2: level {i + 1}'s nodes at depth {d} go to blocks {js} by their gap: the "
                         "statistics by strategy cannot be moved (a version-2 file that splits a level by gap)")
    return len(v1.levels), len(v2.blocks), {k: min(v) for k, v in seen.items()}


def convert_stats(st, m1, m2, mapping, record):
    """Move statistics from levels to blocks just once, including after an interrupted conversion."""
    if st.strategies != m1:
        raise ValueError(f"{st.strategies} strategies, where the version-1 file has {m1} levels")
    rows = st.levels + 1
    ns, ts = st.arrays["n_strat"], st.arrays["t_strat"]
    if len(ns) != rows * m1 or len(ts) != m1:
        raise ValueError(f"n_strat holds {len(ns)} and t_strat {len(ts)}, not {rows} x {m1} and {m1}")
    new_ns, new_ts = [0] * (rows * m2), [0.0] * m2
    for d in range(rows):
        for i in range(m1):
            c = ns[d * m1 + i]
            if c:
                if (d, i) not in mapping:
                    raise ValueError(f"{c} nodes of level {i + 1} at depth {d}, where it takes none")
                new_ns[d * m2 + mapping[(d, i)]] += c
    for i in range(m1):
        if not ts[i]:
            continue
        nodes = {}
        for d in range(rows):
            if ns[d * m1 + i]:
                j = mapping[(d, i)]
                nodes[j] = nodes.get(j, 0) + ns[d * m1 + i]
        total = sum(nodes.values())
        if not total:   # CPU and no nodes: the block that takes the level at its shallowest depth
            nodes = {min(j for (d, k), j in mapping.items() if k == i): 1}
            total = 1
        for j, c in nodes.items():
            new_ts[j] += ts[i] * c / total
    st.strategies, st.settings = m2, record
    st.arrays["n_strat"], st.arrays["t_strat"] = new_ns, new_ts


def _backup_key(run_id, key):
    base = run_key(run_id) + "/"
    return run_key(run_id, "params-v1", key[len(base):] if key.startswith(base) else key.replace("/", "_"))


def convert_run(b, run_id, params=None, solver=SOLVER, log=print, threads=16, allow_legacy_state=False):
    """convert run RUN in place (the module's docstring); returns 0, or 1 when there was nothing to do"""
    from .sample import settings_record
    pv = _translator()
    run = b.get_run(run_id)
    if run is None:
        raise SystemExit(f"params-v2: no run {run_id}")
    busy = {k: v for k, v in b.count_by_status(run_id).items() if k in BUSY and v}
    if run.get("status") not in ("paused", "stopped") or busy:
        raise SystemExit(f"params-v2: {run_id} is {run.get('status')} with {busy or 'nothing'} in flight: a paused "
                         "run, its units back and merged")
    cur = b.get_bytes(run_key(run_id, "params.par"))
    if cur is None:
        raise SystemExit(f"params-v2: run {run_id} has no params.par")
    if is_v2(cur.decode(errors="replace")):
        log(f"params-v2: run {run_id}'s params file is of version 2 already"
            + (f" (converted {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(run['params_v2']['at']))})"
               if run.get("params_v2") else ""))
        return 1
    tmp = tempfile.mkdtemp(prefix=f"params-v2-{run_id}-")
    sdir = os.path.dirname(os.path.abspath(solver))
    v1_path = os.path.join(tmp, "v1.par")
    with open(v1_path, "wb") as f:
        f.write(cur)
    if params:
        v2_path = params if os.path.isabs(params) else os.path.join(sdir, params)
        src = params
    else:
        v2_path = os.path.join(tmp, "v2.par")
        with open(v2_path, "w") as f:
            f.write(pv.translate(v1_path))
        src = "the translation (tools/params_v1_to_v2.py)"
    bad = pv.check(v1_path, v2_path=v2_path)
    if bad:
        raise SystemExit(f"params-v2: {src} does not resolve every node as {run_id}'s params file does:\n  "
                         + "\n  ".join(bad[:10]))
    sol = run.get("solver", {})
    flags = list(sol.get("flags", []))
    # The solver looks for a default symmetry file by the original instance basename.
    if not sol.get("instance"):
        raise SystemExit(f"params-v2: no original instance filename for {run_id}")
    with tempfile.TemporaryDirectory(dir=tmp) as data:
        inst = os.path.join(data, os.path.basename(sol["instance"]))
        if not b.get_file(run_key(run_id, "instance.dat"), inst):
            raise SystemExit(f"params-v2: no instance for {run_id}")
        problem = solver_problem_id(solver, inst, flags)
        with open(inst) as f:
            n = int(f.read().split()[0])
    env = dict(os.environ)
    env.update(sol.get("env", {}))
    record = settings_record(solver, sdir, v2_path, flags, env)
    m2 = block_count(print_settings(solver, sdir, v2_path, flags, env))
    # the state files the run reads again: its totals, and each unmerged unit's input and checkpoint
    meta = json.loads(b.get_bytes(run_key(run_id, "totals.json")) or b"{}")
    late = b.units_merged_after(run_id, meta.get("last_seq", 0))
    if late:
        # a coordinator replays these into the totals from their version-1 output states
        raise SystemExit(f"params-v2: {len(late)} units of {run_id} merged after its saved totals: start its "
                         "coordinator once at git tag params-v1 to save them, then convert")
    keys = [meta.get("totals_key", run_key(run_id, "totals.state"))]
    units = [u for s in ("queued", "dead") for u in b.units_by_status(run_id, s)]
    keys += [u["in_key"] for u in units if u.get("in_key")]
    keys += [k for u in units for k in [unit_key(run_id, u["uid"], "ckpt.state")] if b.exists(k)]
    first = os.path.join(tmp, "first.state")
    if not b.get_file(keys[0], first):
        raise SystemExit(f"params-v2: no {keys[0]}")

    def load(path):
        st = State(path)
        if st.n != n:
            raise ValueError(f"state has size {st.n} but the problem has size {n}")
        st.bind_problem(problem, allow_legacy_state)
        return st

    rows = load(first).levels + 1
    m1, m2_model, mapping = strategy_map(v1_path, v2_path, rows)
    if m2_model != m2:
        raise SystemExit(f"params-v2: the solver reads {m2} blocks, the translator's model {m2_model}")
    log(f"params-v2: run {run_id}: {m1} levels to {m2} blocks ({src}), settings hash {record[0]}; "
        f"{len(keys)} state files ({len(units)} units and the totals)")

    def one(key):
        with tempfile.TemporaryDirectory(dir=tmp) as work:
            path = os.path.join(work, "input.state")
            if not b.get_file(key, path):
                return "missing"
            st = load(path)
            # Match settings_check_record. The translator's temporary path in a comment
            # changes the diagnostic par.hash on retry, even when the policy is identical.
            if st.strategies != m2 or st.settings[0] != record[0]:
                convert_stats(st, m1, m2, mapping, record)
            elif st.magic[1] == "11":
                return "done before"
            backup = _backup_key(run_id, key)
            if not b.exists(backup):
                b.put_file(backup, path)
            st.write(path)
            b.put_file(key, path)
            return "converted"

    counts = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as ex:
        for k, r in zip(keys, ex.map(one, keys)):
            counts[r] = counts.get(r, 0) + 1
            if r == "missing":
                log(f"params-v2: {k} is not in the store")
    b.put_bytes(_backup_key(run_id, run_key(run_id, "params.par")), cur)
    with open(v2_path, "rb") as f:
        b.put_bytes(run_key(run_id, "params.par"), f.read())   # last: a conversion cut short runs again
    b.update_run(run_id, {"params_v2": {"at": time.time(), "levels": m1, "blocks": m2, "hash": record[0], "problem": problem,
                                        "params": params or "translation", "states": counts,
                                        "backup": run_key(run_id, "params-v1")}})
    log(f"params-v2: run {run_id}: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items()))
        + f"; params.par is the version-2 file now, the version-1 files under {run_key(run_id, 'params-v1')}/")
    return 0
