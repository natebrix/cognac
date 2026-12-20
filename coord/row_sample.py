"""Compare complete row partitions of a frozen parent, followed by one sampled level.

A diagnostic only. Every free location is considered even if a new parent
screen would have removed it. Never put these overlapping arms into a solve.
"""
from base64 import b64decode
from hashlib import sha256
import math
import os
import struct

from . import warm
from .common import State, node_depth
from .sample import node_key


def design(spec, src, seed):
    try:
        _, row, columns, rivals, count = spec.split(":")
        first, follow = int(row), int(count)
        cols = list(map(int, columns.split(",")))
        rows = list(map(int, rivals.split(",")))
        if (min(first, *cols, *rows) < 0 or first in rows or len(set(cols)) != len(cols)
                or len(set(rows)) != len(rows) or len(rows) < 2 or follow < 1):
            raise ValueError
    except ValueError:
        raise SystemExit("expected rows:FIRST_ROW:COLUMNS:ROWS:FOLLOW with distinct rows and positive FOLLOW")
    return dict(src=src, level=2, parents=[f"{first}:{c}" for c in cols], rows=rows, follow=follow, seed=seed)


def _signals(parent, m, path, picked):
    """Log two parent-only scores for each fix, without influencing the draw.
    At ship.bits=32, state.C packs the upper triangles of Z then Y.
    """
    with open(path, "rb") as f:
        if f.read(6) != b"dnn32:":
            return
        dim, _, has_y, encoded = f.readline().strip().split(b":", 3)
    if has_y != b"1":
        return
    a, b = map(int, parent.split(":"))
    n = m*m + 1
    size = n*(n+1)//2
    data = b64decode(encoded, validate=True)
    if int(dim) != m or len(data) != 8*size:
        raise SystemExit(f"rows: inconsistent 32-bit warm matrix at {parent}")
    for item in picked:
        key, fix = item["key"].split(",")
        if key != parent:
            continue
        i, j = map(int, fix.split(":"))
        r = 1 + (i - (i > a))*m + j - (j > b)
        diag = r*n - r*(r-1)//2
        item["mass"] = struct.unpack_from("=f", data, 4*(size + diag))[0]
        item["xbar"] = struct.unpack_from("=f", data, 4*(size + r))[0]


def frontier(b, plan, traces, pending, filename, tmp, log):
    """Recover the common, pre-fix state from a complete set of pending siblings."""
    arms, parents = [], []
    for parent in plan["parents"]:
        first, col = map(int, parent.split(":"))
        entry = traces.get(parent)
        paths = {k: uid for k, uid in pending.items() if k.partition(",")[0] == parent}
        if not paths or not entry or entry[7] != "B" or entry[9][:1] != "r":
            raise SystemExit(f"rows: need a pending row partition under {parent}")
        old = int(entry[9][1:])
        if old not in plan["rows"]:
            raise SystemExit(f"rows: the rival list omits the recorded row under {parent}")
        # All siblings must inherit the same bound, X, pool, DNN state and root bound.
        # An individual child's QPB prediction and history do not transfer to its rival.
        common = None
        max_prediction = -math.inf
        seen = set()
        for uid in sorted(set(paths.values())):
            st = State(filename(uid))
            n = st.n
            if (max(first, col, *plan["rows"]) >= n or int(entry[10]) != n - 1 or len(paths) != n - 1
                    or (parents and (st.n, st.root_bound) != (template.n, template.root_bound))):
                raise SystemExit(f"rows: need all {n-1} original siblings pending at {parent}, same root")
            p = ["-1"] * n
            p[first] = str(col)
            for text, w in st.nodes:
                key = node_key(text, n)
                if key not in paths:
                    continue
                fields = text.split()
                bound = fields[2]
                if (not w or not w.ref or w.text.split(" ", n+1)[:n+1] != [str(n-1), *p]
                        or not math.isfinite(float(bound)) or float(bound) >= st.obj
                        or not math.isfinite(float(fields[3]))):
                    raise SystemExit(f"rows: invalid warm start or bound at {key}")
                state = (bound, w.text, st.root_bound, st.n)
                if common is None:
                    common = state
                    template, start, anchor = st, w, uid
                if state != common:
                    raise SystemExit(f"rows: siblings do not share a single parent state at {parent}")
                max_prediction = max(max_prediction, float(fields[3]))
                seen.add(key)
        if seen != {f"{parent},{old}:{j}" for j in range(n) if j != col}:
            raise SystemExit(f"rows: inconsistent sibling locations at {parent}")
        parents.append(dict(key=parent, uid=anchor, warm=os.path.basename(start.ref), bound=float(bound),
                            line=entry[9], max_prediction=max_prediction,
                            state_sha256=sha256(start.line(tmp).encode()).hexdigest()))
        # Both rows start from precisely the same bound. No child-specific
        # prediction is borrowed, even for the original row.
        for row in plan["rows"]:
            line = []
            for j in range(n):
                if j == col:
                    continue
                child = p.copy()
                child[row] = str(j)
                hist = [str(first), str(row)] + ["-1"] * (n-2)
                text = " ".join(["node", "2", bound, bound, "2", *child, *hist])
                line.append((text, start))
            arms.append(line)

    # Interleave the arms, with a reproducible shuffle of the locations.
    batches = list(zip(*arms))
    batches.sort(key=lambda group: sha256(f"{plan['seed']}:{group[0][0]}".encode()).digest())
    nodes = [x for group in batches for x in group]
    picked = [dict(key=node_key(t, template.n), depth=2, pi=1, w=1) for t, _ in nodes]
    template.zero_stats()
    path = os.path.join(tmp, "frontier.state")
    template.write(path, nodes)
    if warm.refs_in(path) != warm.node_refs(nodes) or warm.fetch(b, plan["src"], path, log=log):
        raise SystemExit("rows: missing source warm state")
    for parent in parents:
        _signals(parent["key"], template.n - 1, os.path.join(tmp, "warm", parent["warm"]), picked)
    log(f"rows: {len(nodes)} children, up to {plan['follow']} follow-ups per survivor")
    return path, picked, {"parents": parents}


def followups(st, plan):
    """Uniform draws without replacement by seeded hash of each ordered path.
    Independent across parents and arms, stable across merge replays.
    """
    if any(node_depth(node) != plan["level"] + 1 or not node[1] or not node[1].ref for node in st.nodes):
        raise RuntimeError("rows: invalid follow-up depth or missing warm state")
    def rank(node):
        return sha256(f"{plan['seed']}:{node_key(node[0], st.n)}".encode()).digest()
    return sorted(st.nodes, key=rank)[:plan["follow"]]
