"""Rescore archived QAP solutions and check the CPU totals against the traces."""
import csv
import gzip
from pathlib import Path
from statistics import mean
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from coord.common import objective, read_instance


def check(condition, name):
    if not condition:
        raise ValueError(name)


def rows(name):
    with (HERE / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def verify(archive, instance, name, row, use, small):
    n = instance[0]
    opt = int((ROOT / f"QAPSOLN/tai{n}b.sln").read_text().split()[1])

    def lines(key):
        return archive.read(f"tai{n}b/{name}/{key}").decode().splitlines()

    def score(perm, value, fixes=()):
        check(sorted(perm) == list(range(n)), name)
        check(objective(instance, perm) == int(value) == opt, name)
        for pair in fixes:
            i, j = map(int, pair.split(":"))
            check(perm[i] == j, name)

    state = {k: fields for k, *fields in map(str.split, lines("summary"))}
    value, found, *p = state["incumbent"]
    check(round(float(state["times"][0]), 6) == float(row["cpu_s"]), name)
    check(int(state["nodes"][0]) == int(row.get("open_nodes", 0)), name)
    expected = row["objective" if small else "incumbent"]
    check(bool(int(found)) == bool(expected), name)
    if int(found):
        check(int(expected) == int(value), name)
        score(list(map(int, p)), value)
    else:
        check(int(value) == opt + 1, name)

    nodes = [x.split() for x in lines("node")]
    check(len(nodes) == int(state["counters"][0]) == int(row.get("nodes", 1)), name)
    check(nodes[0][2] == row.get("fix", "-"), name)
    if not small:
        check(len(lines("open")) == int(row["open_nodes"]), name)
        if name == "c31-w0":
            survivor, = lines("open")
            check(survivor.split()[5 + 27] == "2", "surviving assignment")
        check((nodes[0][7], nodes[0][10]) == (row["fate"], row["kids"]), name)
    records = [dict(zip(t[::2], t[1::2])) for t in map(str.split, lines("rc"))]
    if not small and name != "root" and row["fix"] == "23:31":
        cp = lines("dnn")[0].split("|")[2].split()
        check(cp[cp.index("iters") + 1] == row.get("cp_iters", "2400"), name)
        check(len(records) == 1, name)
    if records:
        for field in ("parent_nodes", "children", "child_nodes", "child_leaves",
                      "child_best", "child_fix", "child_solved", "child_limited",
                      "child_invalid", "child_updated"):
            if field in records[0]:
                check(row[("root_" if small else "") + field] == records[0][field], name)
    for rec in records:
        check(int(rec.get("child_invalid", 0)) == 0, name)
        check(int(rec.get("child_updated", 0)) <= use, name)
        if int(rec.get("child_solved", 0)):
            fixed = [] if rec["fixes"] == "-" else rec["fixes"].split(",")
            score(list(map(int, rec["child_perm"].split(","))), rec["child_best"],
                  fixed + [rec["child_fix"]])


def exposure():
    # Context for interpreting the effect of reducing the parent budget.
    with ZipFile(ROOT / "experiments/admm_loop/early_rc/dec13/laptop-data.zip") as laptop:
        for inst in ("tai35b", "tai40b"):
            lines = gzip.decompress(laptop.read(f"{inst}-both/rc.gz")).decode().splitlines()
            calls = [dict(zip(t[::2], t[1::2])) for t in map(str.split, lines)]
            screened = [c for c in calls if int(c["children"])]
            check(all(int(c["parent_nodes"]) == 5000000 for c in screened), "cap")
            updates = [c for c in calls if int(c["updated"])]
            check(len(updates) == 1 and not int(updates[0]["children"]), "incumbent")
            cpu = sum(float(c["cpu"]) for c in calls)
            print(f"{inst} combined, {len(screened)} screens, total post-CP RC {cpu:.2f} CPU s")
    with gzip.open(ROOT / "infra/phase1/runs/tai60b-frozen/nodes.txt.gz", "rt") as f:
        nodes = [r for r in map(str.split, f) if r[7] == "C" and 1 <= int(r[1]) <= 9]
    cpu = sum(float(r[11]) for r in nodes)
    print(f"tai60b frozen, depths 1-9, {len(nodes)} C nodes, whole-node CPU {cpu / 3600:.2f} h")


def main():
    with ZipFile(HERE / "traces.zip") as archive:
        for n in (20, 25):
            inst = read_instance(ROOT / f"qaplib/tai{n}b.dat")
            data = rows(f"tai{n}b")
            for r in data:
                name = "p{parent_limit}-r{rep}-w{witness}".format(**r)
                verify(archive, inst, name, r, int(r["witness"]), True)
            for limit in sorted({r["parent_limit"] for r in data}, key=int):
                pair = [r for r in data if r["parent_limit"] == limit]
                a, b = [mean(float(r["cpu_s"]) for r in pair if r["witness"] == w) for w in "01"]
                print(f"tai{n}b parent {limit:>7} mean CPU seconds {a:7.3f} -> {b:7.3f}")
        inst = read_instance(ROOT / "qaplib/tai40b.dat")
        root, control, *treated = rows("tai40b")
        verify(archive, inst, "root", root, 0, False)
        for r in [control, *treated]:
            name = "c" + r["fix"].split(":")[1] + "-w" + r["witness"]
            verify(archive, inst, name, r, int(r["witness"]), False)
        check({r["witness"] for r in treated} == {"1"}, "frontier policy")
        with ZipFile(HERE / "tai40b-warm-root.zip") as checkpoint:
            check(checkpoint.testzip() is None, "checkpoint CRC")
            state = checkpoint.read("tai40b-warm-root/root.state").decode()
            actual = {"23:" + x.split()[28] for x in state.splitlines() if x.startswith("node ")}
        with ZipFile(ROOT / "experiments/admm_loop/early_rc/dec13/laptop-data.zip") as laptop:
            nodes = gzip.decompress(laptop.read("tai40b-child/node.gz")).decode().splitlines()
            mac = {x.split()[2] for x in nodes if x.startswith("node 1 ")}
        check(mac == actual == {r["fix"] for r in treated}, "child identities")
        check(len(actual) == len(treated) == int(root["kids"]), "coverage")
        check(control["open_nodes"] == "1" and all(r["open_nodes"] == "0" for r in treated),
              "frontier size")
        results = []
        for arm in ("c31-w0", "c31-w1"):
            t = archive.read(f"tai40b/{arm}/rc").decode().split()
            results.append(dict(zip(t[::2], t[1::2])))
        for field in ("children", "base", "child_fix", "child_perm", "child_nodes", "child_leaves"):
            check(results[0][field] == results[1][field], field)
        check([r["child_updated"] for r in results] == ["0", "1"], "witness update")
        cpu = sum(float(r["cpu_s"]) for r in [root, *treated])
        print(f"tai40b root + {len(treated)} treated nodes {cpu:.3f} CPU seconds")
        for r in rows("early40"):
            name = "early-p" + r["parent_limit"] if r["child_limit"] == "20000" else "early-c" + r["child_limit"]
            verify(archive, inst, name, r, 1, False)
            print(f"tai40b {r['cp_iters']} CP steps, parent {r['parent_limit']}, child {r['child_limit']}, "
                  f"{r['cpu_s']} CPU seconds, {r['open_nodes']} open")
        print("All archived CPU times and returned permutations checked.")


if __name__ == "__main__":
    main()
    exposure()
