"""Recompute the replay tables. Validate witnesses and cost the archived subtrees."""
import argparse
import csv
import gzip
import sys
from collections import Counter
from pathlib import Path

import replay
from replay import ARCHIVE, PARENTS, ROOT, State, UB
sys.path.insert(0, str(ROOT))
from coord.common import objective, read_instance


def records(prefix, tag):
    lines = prefix.with_suffix(".log").read_text().splitlines()
    return [fields(line.split()[1:]) for line in lines if line.startswith(tag + " ")]


def fields(tokens):
    assert len(tokens) % 2 == 0
    return dict(zip(tokens[::2], tokens[1::2]))


def write(path, data):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, data[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def node(prefix):
    rows = prefix.with_suffix(".nodes").read_text().splitlines()
    assert len(rows) == 1
    return rows[0].split()


def rc(prefix):
    data = fields(prefix.with_suffix(".rc").read_text().split())
    assert data["ready"] == "1" and int(data["parent_nodes"]) <= 5000000
    assert int(data["child_nodes"]) <= 20000 * int(data["children"])
    return data


def fixes(path):
    return {} if path == "-" else dict(tuple(map(int, f.split(":"))) for f in path.split(","))


def check(inst, fixed, perm, value):
    assert sorted(perm) == list(range(inst[0]))
    assert all(perm[i] == j for i, j in fixed.items())
    assert objective(inst, perm) == value


def probes(prefix, name, instance, goal):
    inst = read_instance(str(ROOT / "qaplib" / (instance + ".dat")))
    fixed = fixes(node(prefix)[2])
    cols = sorted(set(range(inst[0])) - set(fixed.values()))
    out = []
    for r in records(prefix, "probe"):
        assert r["ready"] == "1" and int(r["visits"]) <= 50000
        witness = r["local"] != "-"
        if witness:
            local = list(map(int, r["local"].split(",")[1:]))
            assert sorted(local) == list(range(len(cols)))
            free = iter(cols[j] for j in local)
            p = [fixed[i] if i in fixed else next(free) for i in range(inst[0])]
            check(inst, fixed, p, float(r["bound"]))
        closed = witness or float(r["bound"]) >= goal
        out.append(dict(case=name, closed=int(closed), **r))
    return out


def pilot(data, output):
    table, traces = [], []
    for name, (_, _, _, expected) in replay.smoke.CASES.items():
        inst = read_instance(str(ROOT / "qaplib" / (name + ".dat")))
        opt = int((ROOT / "QAPSOLN" / (name + ".sln")).read_text().split()[1])
        base, shadow, early = data / "control" / (name + "-rc"), data / "pilot" / name, data / "early" / name
        for path in (base, shadow, early):
            saved = State(str(path.with_suffix(".state")))
            row = node(path)
            assert row[7] == "C" and not saved.nodes and saved.obj == (expected or opt + 1)
            assert bool(saved.found) == (expected is not None)
            if saved.found:
                check(inst, fixes(row[2]), list(map(int, saved.perm)), saved.obj)
        for key in ("base", "bound", "parent_nodes", "parent_leaves", "updated", "fixes"):
            assert rc(base)[key] == rc(shadow)[key], (name, key)
        sample = probes(shadow, name, name, opt + 1)
        traces.extend(sample)
        hit = next(i for i, r in enumerate(sample) if r["closed"])
        stopped = probes(early, name, name, opt + 1)
        assert len(stopped) == hit + 1 and stopped[-1]["closed"]
        assert [x["bound"] for x in stopped] == [x["bound"] for x in sample[:hit + 1]]
        iters = []
        for prefix in (shadow, early):
            cut = prefix.with_suffix(".dnn").read_text().split("|")[2].split()
            iters.append(int(cut[cut.index("iters") + 1]))
        assert iters[1] == int(sample[hit]["it"])
        table.append(dict(case=name, m=rc(early)["m"], control_cpu=node(base)[11],
                          shadow_cpu=node(shadow)[11], early_cpu=node(early)[11],
                          full_iters=iters[0], first_hit=iters[1],
                          probe_cpu_to_hit=round(sum(float(x["cpu"]) for x in sample[:hit + 1]), 6),
                          cp_at_early_exit=rc(early)["base"], proved_bound=rc(early)["bound"],
                          updated=rc(early)["updated"]))
    write(output / "pilot.csv", table)
    write(output / "pilot_probes.csv", traces)
    for row in table:
        print(row)


def ancestry(data, output, opt):
    # Distinguish an actual survivor from a historical child reconstructed
    # for measurement only. Do not credit the same subtree twice if a
    # deeper replay would also screen a fix on a path already discarded.
    with gzip.open(ARCHIVE, "rt") as f:
        orig = {x[2]: x for x in map(str.split, f) if x[0] == "node" and int(x[1]) <= 2}
    files = [data / "root"] + [data / k / name for name in ("first", "parent") for k in PARENTS]
    visited, table = {"-"}, []
    for prefix in files:
        row, result = node(prefix), rc(prefix)
        path, chosen = row[2], row[9]
        old = orig[path]
        depth = int(row[1])
        assert row[7] == "B" and result["fixes"] == path and int(result["m"]) == 60 - depth
        assert old[7] == "B" and abs(float(result["bound"]) - float(row[5])) < .0001
        state = State(str(prefix.with_suffix(".state")))
        children = set()
        for item, _ in state.nodes:
            x = item.split()
            perm = x[5:65]
            hist = x[65:65 + depth + 1]
            child = ",".join(f"{r}:{perm[int(r)]}" for r in hist)
            assert child.rpartition(",")[0] == (path if depth else "")
            children.add(child)
        assert len(children) == len(state.nodes) == int(row[10])
        if path in visited:
            visited.update(children)
        if all(opt[i] == c for i, c in fixes(path).items()):
            assert any(all(opt[i] == c for i, c in fixes(p).items()) for p in children)
        table.append(dict(depth=depth, fixes=path, on_path=int(path in visited),
                          archived_cp=old[5], warm_base=result["base"], rc_bound=result["bound"],
                          archived_line=old[9], natural_line=chosen, kept=len(children),
                          rc_cpu=result["cpu"], node_cpu=row[11]))
    write(output / "ancestors.csv", table)
    return visited


def tree(data, output, heavy):
    costs, counts = Counter(), Counter()
    with gzip.open(ARCHIVE, "rt") as f:
        for x in map(str.split, f):
            if x[0] == "node" and int(x[1]) >= 4:
                path = tuple(x[2].split(",")[:4])
                costs[path] += float(x[11])
                counts[path] += 1

    nodes, rows, traces = [], [], []
    opt = list(map(int, (ROOT / "QAPSOLN/tai60b.sln").read_text().split()[2:]))
    opt = [j - 1 for j in opt]
    check(read_instance(str(ROOT / "qaplib/tai60b.dat")), {}, opt, UB - 1)
    reached = ancestry(data, output, opt) if (data / "root.state").exists() else None
    for k, j, old in replay.cases():
        if heavy and j != 33:
            continue
        case = f"{k}{j}"
        prefix = data / k / str(j)
        row = node(prefix)
        assert row[2] == old[2] and row[1] == "3"
        sample = probes(prefix, case, "tai60b", UB)
        traces.extend(sample)
        dnn = prefix.with_suffix(".dnn").read_text()
        assert " warm 1 pool 1 " in dnn
        cut = dnn.split("|")[2].split()
        iters = int(cut[cut.index("iters") + 1])
        result = rc(prefix)
        assert result["fixes"] == old[2] and result["m"] == "57"
        assert abs(float(row[5]) - float(result["bound"])) <= 0.0001
        forced = records(prefix, "forced")
        assert len(forced) == len({r["fix"] for r in forced}) == 57
        total = covered = excluded = 0
        for f in forced:
            full = old[2] + "," + f["fix"]
            path = tuple(full.split(","))
            assert counts[path] > 0 and int(f["visits"]) <= 20000
            on_opt = all(opt[i] == c for i, c in fixes(full).items())
            assert not (on_opt and int(f["excluded"]))
            total += costs[path]
            covered += costs[path] * int(f["excluded"])
            excluded += int(f["excluded"])
            rows.append(dict(case=case, **f, on_opt=int(on_opt), historical_nodes=counts[path],
                             historical_cpu_s=round(costs[path], 6)))
        if row[7] == "B" and row[9] == old[9] and result["children"] == "57":
            assert excluded == int(result["excluded"])
        nodes.append(dict(case=case, fixes=row[2], on_path="-" if reached is None else int(row[2] in reached),
                          archived_cp=old[5], warm_base=result["base"],
                          rc_bound=result["bound"], fate=row[7], parent_visits=result["parent_nodes"],
                          parent_leaves=result["parent_leaves"], updated=result["updated"],
                          natural_line=row[9], kept=row[10], archived_line=old[9],
                          excluded=excluded, historical_h=round(total / 3600, 6),
                          excluded_h=round(covered / 3600, 6), cp_iters=iters,
                          first_hit=next((r["it"] for r in sample if r["closed"]), "-"),
                          probe_cpu=round(sum(float(r["cpu"]) for r in sample), 6),
                          rc_cpu=result["cpu"], forced_cpu=records(prefix, "line")[0]["cpu"],
                          node_cpu=row[11]))
        print(case, row[7], row[9:11], "excluded", excluded, "hours", round(covered/3600, 2),
              "of", round(total/3600, 2))
    write(output / "depth3.csv", nodes)
    write(output / "children.csv", rows)
    write(output / "probes.csv", traces)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("phase", choices=("pilot", "heavy", "all"))
    args = p.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    if args.phase == "pilot":
        pilot(args.data, args.output)
    else:
        tree(args.data, args.output, args.phase == "heavy")
