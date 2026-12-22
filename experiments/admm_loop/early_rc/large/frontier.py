"""Split a tai60b -F frontier in stack order, preserving its shared warm start.

Historical rows are annotations only. A regenerated parent may branch on
another line or discard children that were present in the historical run.

Round-trip test on an existing frontier, without running the solver:
    python3 -I frontier.py /tmp/t60rc/path/b/parent.state 57 44:45,43:58
"""
import gzip
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
RUN = ROOT / "infra/phase1/runs/tai60b-261205"
sys.path.insert(0, str(ROOT))
from bench.parallel import State
sys.path.pop(0)


def _history(path, depth):
    historical = {}
    with gzip.open(RUN / "nodes.txt.gz", "rt") as trace:
        for line in trace:
            if not line.startswith(f"node {depth} {path},"):
                continue
            fields = line.split()
            child = fields[2].rsplit(",", 1)[1]
            if child in historical:
                raise ValueError(f"duplicate archived child {path},{child}")
            historical[child] = fields[7], fields[4], fields[5], fields[11]
    return historical


def _warm(state, parent, m):
    warm = state.nodes[0][1]
    if not warm or not warm.ref or any(w is not warm for _, w in state.nodes):
        raise ValueError("expected one shared DNN reference")
    fields = warm.text.split()
    n = state.n
    if (len(fields) != 1 + n + m*m + 3 or int(fields[0]) != m or
            list(map(int, fields[1:n+1])) != parent):
        raise ValueError("warm start is not from the requested parent")
    # latest/dnncut.C dnn_pool_encode, then latest/state.C dnn_token_bits.
    pool = fields[-2].split("/")
    if (len(pool) != 6 or pool[0] != "P1" or int(pool[2]) != pool[3].count(";") or
            not int(pool[4]) == pool[5].count(";") > 0):
        raise ValueError("missing or malformed inherited cut pool")
    with open(warm.ref, "rb") as token:
        fmt, size, scale, has_y, _ = token.read(128).split(b":", 4)
        # Two fp32 upper triangles (Z and Y), base64 encoded, then newline.
        k = m*m + 1
        payload = 4 * ((4 * k * (k + 1) + 2) // 3)
        header = len(fmt) + len(size) + len(scale) + len(has_y) + 4
        if (fmt != b"dnn32" or int(size) != m or not float(scale) > 0 or
                has_y != b"1" or token.seek(0, 2) != header + payload + 1):
            raise ValueError(f"expected fp32 parent Z and Y in {warm.ref}")


def split(folder: Path, name: str, path: str, write_states=True) -> list[dict]:
    """Read p{name}.state and optionally write one checkpoint per survivor."""
    state = State(folder / f"p{name}.state")
    recipe = dict(line.split("=", 1) for line in (RUN / "recipe.sh").read_text().splitlines()
                  if line.startswith(("OPT=", "UB=")))
    n, opt, *solution = map(int, (ROOT / "QAPSOLN/tai60b.sln").read_text().split())
    if (state.n != n or opt != int(recipe["OPT"]) or state.obj != int(recipe["UB"])
            or sorted(solution) != list(range(1, n + 1))):
        raise ValueError("inconsistent tai60b recipe, checkpoint or solution")
    fixes = [tuple(map(int, fix.split(":"))) for fix in path.split(",")]
    depth = len(fixes) + 1
    m = n - depth
    if int(name.removesuffix("b")) != m or not state.nodes:
        raise ValueError(f"group {name} has wrong depth or no survivors")
    parent = [-1] * n
    for i, j in fixes:
        if not (0 <= i < n and 0 <= j < n) or parent[i] != -1 or j in parent:
            raise ValueError(f"invalid parent {path}")
        parent[i] = j
    _warm(state, parent, m + 1)

    children = []
    for text, _ in state.nodes:
        fields = text.split()
        if len(fields) != 5 + 2*n or int(fields[1]) != depth or int(fields[4]) != depth:
            raise ValueError(f"unexpected node depth in {name}")
        perm = list(map(int, fields[5:5+n]))
        history = list(map(int, fields[5+n:5+n+depth]))
        i = history[-1]
        if history[:-1] != [r for r, _ in fixes] or not 0 <= i < n:
            raise ValueError(f"wrong ordered history in {name}")
        j = perm[i]
        perm[i] = -1
        if perm != parent or not 0 <= j < n or j in parent:
            raise ValueError(f"not a child of {path}")
        children.append((i, j))
    rows, cols = map(set, zip(*children))
    if len(set(children)) != len(children) or (len(rows) > 1 and len(cols) > 1):
        raise ValueError(f"group {name} does not identify one unique branch line")
    if len(children) == 1:
        # Either line could have generated this child. Read the actual branch.
        line = (folder / f"p{name}.nodes").read_text().split()[9]
    else:
        line = f"r{children[0][0]}" if len(rows) == 1 else f"c{children[0][1]}"
    on_path = all(solution[i] == j + 1 for i, j in fixes)
    archive = _history(path, depth)
    records = []
    for i, j in children:
        child = f"{i}:{j}"
        fate, first, cp, seconds = archive.get(child, ("-",) * 4)
        records.append(dict(group=name, child=child, m=m, control=int(on_path and solution[i] == j + 1),
                            historical=fate, hist_first=first, hist_cp=cp, hist_s=seconds, line=line))
    if sum(r["control"] for r in records) != int(on_path):
        raise ValueError(f"group {name} lost the published solution")
    if write_states:
        state.zero_stats()
        for record, node in zip(records, state.nodes):
            state.write(str(folder / f"{name}.{record['child']}.state"), nodes=[node])
    return records


if __name__ == "__main__":
    import tempfile

    if len(sys.argv) != 4:
        sys.exit(__doc__)
    source, name, path = sys.argv[1:]
    original = State(source)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        original.write(str(folder / f"p{name}.state"))
        if len(original.nodes) == 1:
            (folder / f"p{name}.nodes").write_bytes(Path(source).with_suffix(".nodes").read_bytes())
        records = split(folder, name, path)
        assert len(original.nodes) == len(records)
        for (node, warm), record in zip(original.nodes, records):
            child = State(folder / f"{name}.{record['child']}.state")
            assert len(child.nodes) == 1 and child.nodes[0][0] == node
            assert child.nodes[0][1].text == warm.text
            assert child.settings == original.settings and not any(child.counters)
        print(f"{name} {records[0]['line']} round-tripped {len(records)} children")
