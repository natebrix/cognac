"""Surveys from a stationary, traced solve, including expired leases.

Use merged outcomes exactly. For every other unit use its original input, even if
it has a checkpoint or an attempt waiting to merge. The two sets must account
for every child on each observed branching line down to the requested level.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import math
import os
import random

from . import warm
from .common import State, local_name, node_depth, run_key, unchanged_returns, unit_key
from .sample import node_key


def _trace(b, key, depth, *, unchanged=False):
    data = b.get_bytes(key)
    if data is None:
        if unchanged:
            return []
        raise SystemExit(f"level: missing source trace {key}")
    rows = []
    for line in data.decode().splitlines():
        f = line.split()
        if len(f) != 12 or f[0] != "node" or f[7] not in {"B", "C", "D", "E", "P", "Q"}:
            raise SystemExit(f"level: invalid node trace in {key}")
        if depth is None or int(f[1]) <= depth:
            path = "" if f[2] == "-" else f[2]
            if int(f[1]) != (path.count(",") + 1 if path else 0):
                raise SystemExit(f"level: inconsistent depth at {path}")
            rows.append((path, f))
    return rows


def _check(rows, pending, depth):
    """Require an intact prefix. A shutdown halfway through a split must not shrink the frame."""
    if "" not in rows:
        raise SystemExit("level: no root trace")
    counts = Counter()
    for path in (*rows, *pending):
        if not path:
            continue
        parent, _, pair = path.rpartition(",")
        p = rows.get(parent)
        i, j = pair.split(":")
        if not p or p[7] != "B" or p[9] not in ("r" + i, "c" + j):
            raise SystemExit(f"level: missing parent or inconsistent branch line for {path}")
        counts[parent] += 1
    for path, row in rows.items():
        if int(row[1]) < depth and row[7] == "B" and counts[path] != int(row[10]):
            raise SystemExit(f"level: {path or 'root'} has {counts[path]} of {row[10]} children. "
                             "Check the source for an interrupted merge.")


def _draw(rows, pending, depth, per_parent, seed):
    known, available = defaultdict(list), defaultdict(list)
    parents = []
    for path, f in sorted(rows.items()):
        if int(f[1]) == depth:
            known[path.rpartition(",")[0]].append(dict(key=path, outcome=f[7], cpu=float(f[11]),
                                                       kids=int(f[10]) if f[7] == "B" else 0))
        elif int(f[1]) == depth - 1 and f[7] == "B" and int(f[10]):
            gap = max(0., float(f[6]) - max(float(v) for v in f[3:6] if v != "-"))
            parents.append(dict(key=path, gap=gap, line=f[9], generated=int(f[10])))
    for path in pending:
        available[path.rpartition(",")[0]].append(path)
    parents.sort(key=lambda p: (-p["gap"], p["key"]))
    # Submit one per parent before second picks. Keep each parent's draw independent of the others.
    waves = defaultdict(list)
    for p in parents:
        key = p["key"]
        p["known"] = known[key]
        pool = sorted(available[key])
        n = min(len(pool), per_parent)
        for rank, path in enumerate(random.Random(f"{seed}:{key}").sample(pool, n)):
            waves[rank].append(dict(key=path, depth=depth, uid=pending[path], pi=n/len(pool), w=len(pool)/n))
    return [x for wave in waves.values() for x in wave], {"parents": parents}


def level_frontier(b, src, depth, per_parent, seed, tmp, record, log=print, row_plan=None, *,
                   problem, allow_legacy=False, tail_plan=None):
    s = b.get_run(src)
    if (not s or s["status"] not in ("running", "paused", "stopped") or
            not s["config"].get("trace") or s["config"].get("sample") or s["config"].get("kind") == "dives"):
        raise SystemExit(f"level: expected a traced source solve for {src}")
    ub = s["solver"].get("ub")
    if ub is None or not math.isfinite(ub) or s["incumbent"]["obj"] != ub:
        raise SystemExit(f"level: {src} must have a fixed, unchanged incumbent")
    if depth < 1 or (not row_plan and not tail_plan and per_parent < 1):
        raise SystemExit("level: depth and per-parent count must be positive")
    os.makedirs(tmp, exist_ok=True)
    units = b.all_units(src)
    unchanged = unchanged_returns(units)
    # A tail survey needs the original depth-two frame and every child of
    # the known survivors. Check the entire ledger for work below that prefix.
    trace_depth = None if tail_plan else depth
    if not tail_plan:
        units = [u for u in units if u["depth_min"] <= depth]

    def filename(uid):
        return os.path.join(tmp, "source-" + local_name(uid, ".state"))

    def read_state(uid):
        st = State(filename(uid))
        try:
            st.bind_problem(problem, allow_legacy)
        except ValueError as e:
            raise SystemExit(f"level: unit {uid}: {e}") from e
        return st

    def load(u):
        uid = u["uid"]
        if u["status"] == "merged":
            key = unit_key(src, uid, f"a{u['attempt']}", "nodes.txt")
            return _trace(b, key, trace_depth, unchanged=uid in unchanged), []
        if u["depth_min"] < depth:
            raise SystemExit(f"level: {src} has unfinished work above depth {depth} in {uid}")
        if not b.get_file(u["in_key"], filename(uid)):
            raise SystemExit(f"level: missing source input {u['in_key']}")
        st = read_state(uid)
        if not st.settings or st.settings[0] != record[0] or st.obj != ub:
            raise SystemExit(f"level: settings hash or incumbent mismatch in {uid}")
        counts = Counter(str(node_depth(node)) for node in st.nodes)
        if counts != u["by_depth"] or str(u["depth_min"]) not in counts or len(st.nodes) != u["nodes"]:
            raise SystemExit(f"level: inconsistent node counts in {uid}")
        if tail_plan and not counts.keys() <= {"2", "3"}:
            raise SystemExit(f"tail: unexpected pending depth in {uid}")
        keys = []
        for node in st.nodes:
            d = node_depth(node)
            if tail_plan or d == depth:
                path = node_key(node[0], st.n)
                if len(path.split(",")) != d:
                    raise SystemExit(f"level: inconsistent node depth in {uid}")
                keys.append(path)
        return [], keys

    rows, pending = {}, {}
    def add(records):
        for path, row in records:
            if tail_plan and int(row[1]) > 2:
                raise SystemExit(f"tail: source has merged work below depth 2 at {path}")
            if path in rows:
                raise SystemExit(f"level: duplicate merged node {path}")
            rows[path] = row

    add(_trace(b, run_key(src, "frontier", "nodes.txt"), trace_depth))
    # Cache small unit inputs on disk. Read the DNN matrices only for selected nodes.
    with ThreadPoolExecutor(16) as pool:
        for unit, (records, keys) in zip(units, pool.map(load, units)):
            add(records)
            for key in keys:
                if key in pending:
                    raise SystemExit(f"level: duplicate pending node {key}")
                pending[key] = unit["uid"]
    if rows.keys() & pending.keys():
        raise SystemExit("level: merged and pending nodes overlap")
    _check(rows, pending, 3 if tail_plan else depth)
    if row_plan:
        from .row_sample import frontier
        return frontier(b, row_plan, rows, pending, read_state, tmp, log)
    if tail_plan:
        from .tail import draw
        picked, summary = draw(b, tail_plan, s, rows, pending)
        log(f"tail: {sum(x['depth'] == 2 for x in picked)} replays, "
            f"{sum(x['depth'] == 3 for x in picked)} direct children from {src}")
    else:
        picked, summary = _draw(rows, pending, depth, per_parent, seed)
        log(f"level: {len(picked)} of {len(pending)} unmerged nodes at depth {depth} in {src}")
    if not picked:
        raise SystemExit(f"level: no pending nodes at depth {depth}")

    selected = {}
    wanted = {x["key"] for x in picked}
    for uid in sorted({x["uid"] for x in picked}):
        st = read_state(uid)
        for text, w in st.nodes:
            key = node_key(text, st.n)
            if key in wanted:
                selected[key] = (text, w)
    nodes = [selected[x["key"]] for x in picked]
    if any(not w or not w.ref for _, w in nodes):
        raise SystemExit("level: missing parent warm reference")
    st.zero_stats()
    frontier = os.path.join(tmp, "frontier.state")
    st.write(frontier, nodes)
    if warm.refs_in(frontier) != warm.node_refs(nodes) or warm.fetch(b, src, frontier, log=log):
        raise SystemExit("level: missing source parent warm state")
    return frontier, picked, summary
