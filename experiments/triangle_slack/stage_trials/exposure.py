"""What would a parent-only shortfall rule skip in previous Mac runs?"""
from collections import defaultdict
import gzip
import math
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tai80b"))
from peak import fields, records


def laptop(archive, name):
    def arm(mode):
        folder = f"{name}-{mode}/"
        nodes, kids = {}, defaultdict(set)
        for s in gzip.decompress(archive.read(folder + "node.gz")).decode().splitlines():
            t = s.split()
            nodes[t[2]] = t
            if t[2] != "-":
                kids[t[2].rpartition(",")[0] or "-"].add(t[2])
        rc = [fields(s) for s in gzip.decompress(archive.read(folder + "rc.gz")).decode().splitlines()]
        return nodes, kids, {r["fixes"]: r for r in rc}

    full, kids, rc = arm("both")
    control, other, child = arm("child")
    different = 0
    for k, r in rc.items():
        assert r["ready"] == "1" and int(r["parent_nodes"]) > 0
        node = full[k]
        if node[7] == "B":
            assert (node[9] == control[k][9] and kids[k] == other[k] and
                    r["excluded"] == child[k]["excluded"] and r["parent_nodes"] == "5000000")
            different += (r["base"] != child[k]["base"])
        else:
            assert node[7] == "C" and r["base"] == child[k]["base"]
        # The decision trace uses the updated incumbent. These arms start
        # one unit above the reference and update it once, by one unit.
        yield node, r, math.floor(float(node[6])) + 1 + int(r["updated"])
    assert sum(int(r["updated"]) for r in rc.values()) == 1
    print(f"{name}: same branching lines and immediate child sets on all cap misses,"
          f" {different} incoming bounds differ from child-only")


def large():
    root, children = records()
    for run in (root, *children.values()):
        r = fields(run["rc"])
        if int(r["parent_nodes"]):
            node = run["node"].split()
            assert node[7] == "B" and r["parent_nodes"] == "5000000"
            yield node, r, math.floor(float(node[6])) + 1


def show(name, entries):
    def gap(item):
        _, r, goal = item
        return 100 * (goal - math.ceil(float(r["base"]))) / abs(goal)

    print(f"{name}: {len(entries)} parent searches, relative shortfall {min(map(gap, entries)):.4f}%"
          f" to {max(map(gap, entries)):.4f}%")
    print(" rule %   skipped  proofs   gains    child exclusions there")
    for gate in (0, .05, .1, .5, 1):
        skipped = [x for x in entries if gap(x) > gate]
        proofs = sum(t[7] == "C" for t, r, goal in skipped)
        raised = sum(t[7] == "B" and float(r["bound"]) > float(r["base"]) for t, r, goal in skipped)
        excluded = sum(int(r["excluded"]) for t, r, goal in skipped)
        print(f"{gate:7.2f} {len(skipped):9} {proofs:7} {raised:7} {excluded:25}")


if __name__ == "__main__":
    with ZipFile(HERE.parents[1] / "admm_loop/early_rc/dec13/laptop-data.zip") as z:
        for inst in ("tai35b", "tai40b"):
            show(inst, list(laptop(z, inst)))
    show("tai80b", list(large()))
