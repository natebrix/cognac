"""Identify and price children removed on independent Taillard root lines."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"quarter"))
from trial import ROOT, State, digest, require, solve


def branch(folder, size, cutoff, pct):
    policy = (folder/"root.par").read_text()
    require(f"cut.rc_child_retry_pct = {pct}\n" in policy, folder)
    state = State(folder/"frontier.state")
    require(state.n == size and state.obj == cutoff and not state.found and
            state.counters[0] == 1, folder)
    row, = (folder/"nodes").read_text().splitlines()
    tokens = row.split()
    require(tokens[7] == "B" and int(tokens[10]) == len(state.nodes) and
            tokens[9].startswith("r"), folder)
    i = int(tokens[9][1:])
    parts = (folder/"rc").read_text().split()
    rc = dict(zip(parts[::2], parts[1::2], strict=True))
    require(int(rc["children"]) == size and rc["parent_nodes"] == "5000000" and
            rc["child_invalid"] == rc["retry_invalid"] == rc["child_solved"] == "0", folder)
    children = {}
    for node, warm in state.nodes:
        v = node.split()
        require(v[1] == "1" and int(v[5+size]) == i and warm is state.nodes[0][1], folder)
        j = int(v[5+i])
        require(0 <= j < size and j not in children, folder)
        children[j] = (node, warm)
    require(len(children) == int(rc["child_limited"]), folder)
    return state, tokens[:10], rc, children


def warm_hash(warm, archived):
    if archived:
        return Path(warm.ref+".sha256").read_text().strip()
    return digest(warm.ref)


def main(size, work, solver, archived=False):
    case = f"tai{size}b"
    data = ROOT/f"qaplib/{case}.dat"
    cutoff = int((ROOT/f"QAPSOLN/{case}.sln").read_text().split()[1])+1
    ctrl = work/"control"/case
    wide = work/case
    recipe = ctrl/"root.par"
    require(recipe.read_text().replace("retry_pct = 25", "retry_pct = 100") ==
            (wide/"root.par").read_text(), "policy mismatch")
    a, x, old, before = branch(ctrl, size, cutoff, 25)
    b, y, new, after = branch(wide, size, cutoff, 100)
    require(x == y and old["retry_count"] == "0" and int(new["retry_count"]) == len(before)
            and int(new["retry_excluded"]) == len(before)-len(after), case)
    for k in ("base","bound","parent_nodes","parent_leaves","scale","gl_loss"):
        require(old[k] == new[k], k)
    for k, retry in (("child_nodes", "retry_visits"), ("child_leaves", "retry_leaves")):
        require(int(old[k]) == int(new[k])-int(new[retry]), k)
    require(list(after) == [j for j in before if j in after] and
            all(before[j][0] == after[j][0] for j in after), "different child state")
    u, v = a.nodes[0][1], b.nodes[0][1]
    require(u.text.rsplit(" @",1)[0] == v.text.rsplit(" @",1)[0] and
            warm_hash(u, archived) == warm_hash(v, archived), "different warm starts")
    print(case, "line", x[9], "limited", len(before), "kept", len(after))
    print("limited columns", *before)
    print("retained columns", *after)
    retry = float(new["retry_cpu"])
    print(f"control root {a.times[0]:.3f} s, wide root {b.times[0]:.3f} s, retry {retry:.3f} s")
    a.zero_stats()
    avoided = 0.
    for j in before:
        if j in after:
            continue
        folder = work/"omitted"/case/str(j)
        source = folder.with_suffix(".state")
        if not archived and not (folder/"frontier.state").exists():
            a.write(str(source), [before[j]])
            solve(solver, folder, recipe, source, False, data=data)
        out = State(folder/"frontier.state")
        row, = (folder/"nodes").read_text().splitlines()
        require(not out.nodes and not out.found and out.obj == cutoff and out.counters[0] == 1
                and row.split()[2] == f"{x[9][1:]}:{j}" and row.split()[7] in ("D","C"), row)
        print(f"column {j}  {row.split()[7]}  {out.times[0]:.6f} s")
        avoided += out.times[0]
    print(f"avoided {avoided:.3f} s, net of retry {avoided-retry:+.3f} s,"
          f" with double retry {avoided-2*retry:+.3f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("size", type=int, choices=[35,40])
    parser.add_argument("--solver", type=Path, default=ROOT/"latest/bnbdrv")
    parser.add_argument("--archived", action="store_true",
                        help="only read finished runs, use the stored warm matrix hashes")
    args = parser.parse_args()
    main(args.size, args.work.resolve(), args.solver.resolve(), args.archived)
