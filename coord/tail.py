"""Follow a finished depth-two survey from the same stationary solve.

The source has child inputs for its known survivors. The survey did not
keep child warm states, so replay its surviving draws from the original
source inputs, retaining their first-stage inclusion probabilities.
"""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json

from .backend import RUN_NAME
from .common import run_key, unit_key
from .level import _draw, _trace


def design(spec, src, seed):
    """Caps for direct children, replay children, then each deeper level (last repeats)."""
    try:
        kind, survey, *counts = spec.split(":")
        if (kind != "tail" or not RUN_NAME.fullmatch(survey) or len(counts) < 3 or
                any(not x.isdecimal() or int(x) < 2 for x in counts)):
            raise ValueError
        return dict(src=src, level=2, survey=survey, tail=list(map(int, counts)), seed=seed)
    except ValueError:
        raise SystemExit("expected tail:SURVEY:DIRECT:REPLAY:DEEPER[:...] with counts of at least 2")


def _previous(b, survey, source, rows, pending):
    run = b.get_run(survey) or {}
    cfg = run.get("config", {})
    meta = cfg.get("sample") or {}
    solver = run.get("solver", {})
    if (run.get("status") != "finished" or not cfg.get("trace") or
            meta.get("src") != source["run_id"] or meta.get("by") != "parent" or
            meta.get("level") != 2 or meta.get("per_parent", 0) < 2 or
            any(solver.get(k) != source["solver"].get(k) for k in ("ub", "flags", "env")) or
            run["incumbent"]["obj"] != source["solver"]["ub"]):
        raise SystemExit(f"tail: expected a finished level:2:K survey (K >= 2) of {source['run_id']} in {survey}")

    data = b.get_bytes(run_key(survey, "sample.json"))
    if not data:
        raise SystemExit(f"tail: missing sample.json for {survey}")
    previous = json.loads(data)
    picked, summary = _draw(rows, pending, 2, meta["per_parent"], meta["seed"])
    if meta.get("count") != len(picked) or previous != dict(meta=meta, nodes=picked, **summary):
        raise SystemExit(f"tail: source or previous draw changed since {survey}")

    units = b.all_units(survey)
    if len(units) != len(picked) or any(u["status"] != "merged" or u["by_depth"] != {"2": 1} for u in units):
        raise SystemExit(f"tail: incomplete depth-two ledger for {survey}")

    def load(u):
        key = unit_key(survey, u["uid"], f"a{u['attempt']}", "nodes.txt")
        records = _trace(b, key, None)
        if len(records) != 1 or records[0][1][1] != "2":
            raise SystemExit(f"tail: expected one depth-two trace in {key}")
        return records[0]

    with ThreadPoolExecutor(16) as pool:
        traces = dict(pool.map(load, units))
    if traces.keys() != {x["key"] for x in picked}:
        raise SystemExit(f"tail: previous traces disagree with the draw in {survey}")
    return previous, traces


def draw(b, plan, source, rows, pending):
    original, frames = {}, defaultdict(list)
    for path, uid in pending.items():
        if path.count(",") == 1:
            original[path] = uid
        else:
            frames[path.rpartition(",")[0]].append(path)
    previous, traces = _previous(b, plan["survey"], source, rows, original)
    picked, draw_traces = [], []
    for item in previous["nodes"]:
        f = traces[item["key"]]
        draw_traces.append(" ".join(f))
        if f[7] == "B" and int(f[10]) > 0:
            picked.append(item)

    # Use the same path ranking as row_sample.followups. Keep the whole
    # eligible frame in sample.json so the draw is auditable after cleanup.
    def rank(path):
        return sha256(f"{plan['seed']}:{path}".encode()).digest()

    direct_frames = {key: sorted(frames[key]) for key in sorted(frames)}
    for paths in direct_frames.values():
        n = min(plan["tail"][0], len(paths))
        for path in sorted(paths, key=rank)[:n]:
            picked.append(dict(key=path, depth=3, uid=pending[path], pi=n/len(paths), w=len(paths)/n))
    prefix = [" ".join(rows[k]) for k in sorted(rows, key=lambda k: (int(rows[k][1]), k))]
    return picked, dict(prefix=prefix, previous=previous, draw_traces=draw_traces, direct_frames=direct_frames)
