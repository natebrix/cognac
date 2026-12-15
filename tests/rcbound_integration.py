#!/usr/bin/env python3
"""Exercise frozen, early CP and exit reduced costs against enumeration.

Run python3 tests/rcbound_integration.py [--solver path/to/bnbdrv].
The solver must reach the exact optimum. Check every traced cut bound and every
missing child on each actual branching line, even after finding the optimum.
"""

import argparse
import os
import random
import re
import subprocess
import sys
import tempfile
from itertools import permutations
from math import floor
from pathlib import Path

from brute_force import DEFAULT_SOLVER, make_instance, write_dat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bench"))
from parallel import State

# Stop DNN early enough that its CP phase gets work even on tiny instances.
PARAMS = """[settings]
dnn.giveup = 10
dnn.gap_ratio = 0.00001
dnn.gu_zone = 0
dnn.warm = 1
cut.zone = 1
cut.side = {side}
cut.cp_iters = 10
cut.cp = 10:100
cut.warmy = 1
cut.cp_lazycert = {side}
pool.on = 1
cut.rc_nodes = {parent}
cut.rc_child_nodes = {child}

[qpb q]
qpb.kind = qp-param
qpb.fw = 10
qpb.fw_giveup = 5
qpb.param_step = 5

[branch b]
rule = 2

[block every]
branch = b
bounds = q, dnn
"""

# A low penalty leaves warm children open long enough for both probes.
PROBE_PARAMS = PARAMS.replace(
    "cut.cp_iters = 10",
    "dnn.beta = 0.08\ncut.cp_iters = 60\ncut.rc_probe_nodes = {probe}",
)
FROZEN_PARAMS = PROBE_PARAMS.replace(
    "cut.cp_iters = 60", "cut.cp_iters = 60\ncut.rc_frozen_nodes = {frozen}"
)

# Force a warm child to face a long CP phase with all exit searches enabled.
LATE_PARAMS = FROZEN_PARAMS.replace(
    "cut.cp_iters = 60", "cut.cp_iters = 280\ncut.rc_probe_late = 1",
).replace(
    "[block every]",
    "[dnn cold]\ncut.rc_nodes = 0\ncut.rc_child_nodes = 0\ncut.cp_iters = 10\n\n"
    "[block root]\nwhen = depth 0\nbranch = b\nbounds = q, cold\n\n[block every]",
)


def enumerate_all(a, b, c):
    # Score the original input independently of symmetrization, reduction,
    # the CP relaxation, and the C++ integer assignment search.
    def score(p):
        q = sum(a[i][j] * b[x][y] for i, x in enumerate(p) for j, y in enumerate(p))
        return q + (sum(c[i][x] for i, x in enumerate(p)) if c else 0)

    return {p: score(p) for p in permutations(range(len(a)))}


def pairs(key):
    if key == "-":
        return ()
    return tuple(tuple(map(int, x.split(":"))) for x in key.split(","))


def check_tree(trace, costs):
    nodes = {r[2]: r for r in map(str.split, trace.splitlines())}
    paths = {pairs(key) for key in nodes}
    for key, row in nodes.items():
        if row[5] == "-" and row[7] != "B":
            continue
        fixed = pairs(key)
        possible = [
            (p, q) for p, q in costs.items() if all(p[i] == x for i, x in fixed)
        ]
        if row[5] != "-":
            assert float(row[5]) <= min(q for p, q in possible) + 0.0001, row
        if row[7] != "B":
            continue
        # A completion under this parent's cutoff must still have a child.
        # Even children popped after a later incumbent change have trace rows.
        k = int(row[9][1:])
        for p, q in possible:
            if q <= float(row[6]):
                fix = (k, p[k]) if row[9][0] == "r" else (p.index(k), k)
                assert (*fixed, fix) in paths, (row, fix, q)
    return nodes


def check_retries(row, budget, cap, pct):
    count, visits, leaves, excluded, solved, limited, invalid = (
        int(row["retry_" + k]) for k in
        ("count", "visits", "leaves", "excluded", "solved", "limited", "invalid")
    )
    assert count == excluded + solved + limited + invalid and not invalid, row
    # Reconstruct the first pass from the final child statuses. All
    # first-pass limits must be retried together, or all must be kept.
    original = int(row["child_limited"]) - limited + count
    assert 0 <= original <= int(row["children"]), row
    cap = 10 if cap is None else cap
    pct = 25 if pct is None else pct
    eligible = 100 * original <= pct * int(row["m"]) and (cap == 0 or original <= cap)
    assert count == (original if eligible else 0), row
    assert 0 <= leaves <= min(visits, int(row["child_leaves"])), row
    assert limited * budget <= visits <= count * budget, row
    assert 0 <= float(row["retry_cpu"]) <= float(row["cpu"]) + 1e-6, row
    assert solved <= int(row["child_solved"]) and excluded <= int(row["excluded"]), row


def solve(solver, folder, costs, side, parent, child, ub, params=PARAMS, probe=0, frozen=0,
          use_child=False, retry=0, split=False, expected_retry_cap=None, expected_retry_pct=None):
    par = folder / "run.par"
    if use_child:
        params = params.replace("[settings]", "[settings]\ncut.rc_child_witness = 1")
    if retry:
        params = params.replace("[settings]", f"[settings]\ncut.rc_child_retry = {retry}")
    if split:
        params = params.replace("[settings]", "[settings]\ncut.rc_split = 1")
    par.write_text(params.format(side=side, parent=parent, child=child, probe=probe, frozen=frozen))
    trace, rc = folder / "nodes", folder / "rc"
    trace.write_text("")
    rc.write_text("")
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
        QAP_NODE_TRACE=str(trace),
        QAP_RC_TRACE=str(rc),
    )
    if probe or frozen:
        dnn = folder / "dnn"
        dnn.write_text("")
        env["QAP_DNN_TRACE"] = str(dnn)
        env["QAP_DNN_TRACE_HIST"] = "1"
    result = subprocess.run(
        [solver, "-p", par, "-u", str(ub), "-s", folder / "none.sym", folder / "x.dat"],
        cwd=solver.parent,
        check=False,
        env=env,
        timeout=30,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0 and "---- RESULTS ----" in result.stdout, (
        result.stderr + result.stdout[-1500:]
    )
    found = re.findall(r"New objective value:\s*([-0-9.eE+]+)", result.stdout)
    assert (float(found[-1]) if found else ub) == min(costs.values()), (ub, found)
    nodes = check_tree(trace.read_text(), costs)
    traced_frozen, traced_live = {}, {}
    if probe or frozen:
        phases = {}
        for line in dnn.read_text().splitlines():
            key, first, cut, *_ = line.split(" | ")
            fields = first.split()[1:]
            iters = int(cut.split(" iters ")[1].split()[0]) if cut.startswith("cut 1 ") else 0
            fixes = frozenset(key.split()[5:])
            # The pilot root has neither a stall rule nor a give-up rule.
            # A requested history must survive even in this case.
            if iters >= 10 and "status iter_limit " in cut:
                assert " | hist 10:" in line, line
            if " probe_hit " in cut:
                tokens = cut.split()
                traced_live[fixes] = dict(zip(tokens[::2], tokens[1::2]))
            values = dict(zip(fields[::2], fields[1::2]))
            phases[fixes] = values, iters
            # Only the DNN trace goes into a Phase 1 --trace export.
            probe_fields = {k: v for k, v in values.items() if k.startswith("frozen_")}
            if probe_fields:
                assert frozen and fixes not in traced_frozen, line
                traced_frozen[fixes] = probe_fields
    active = set()
    seen = set()
    for line in rc.read_text().splitlines():
        tokens = line.split()
        row = dict(zip(tokens[::2], tokens[1::2]))
        assert row["fixes"] not in seen, row
        seen.add(row["fixes"])
        if "frozen_hit" in row:
            assert frozen and int(row["depth"]) > 0, row
            fixes = frozenset(row["fixes"].split(","))
            first, cp_iters = phases[fixes]
            assert traced_frozen.pop(fixes) == {k: v for k, v in row.items() if k.startswith("frozen_")}, row
            assert first["warm"] == "1", row
            if "retry" in first:
                # The trace describes the replacement solve. The probe belongs
                # to its failed pooled predecessor and must not run twice.
                assert int(first["retry"]) & 1 and first["pool"] == "0", row
                assert 0 < int(row["frozen_it"]) < int(first["iters"]), row
                assert not int(row["frozen_hit"]), row
                active.add("frozen_retry")
            else:
                assert first["pool"] == "1" and int(first["kept"]) > 0, row
                assert int(row["frozen_it"]) == int(first["iters"]) > 0, row
            assert row["frozen_ready"] == "1" and 0 < int(row["frozen_visits"]) <= frozen, row
            assert float(row["frozen_cpu"]) >= 0 and row["frozen_hit"] in ("0", "1"), row
            node = nodes[row["fixes"]]
            fixed = pairs(row["fixes"])
            exact = min(q for p, q in costs.items() if all(p[i] == j for i, j in fixed))
            assert float(row["frozen_gl"]) <= exact + 0.0001, row
            cutoff = float(row["frozen_cutoff"])
            assert float(row["frozen_best"]) <= cutoff, row
            if any(int(row.get(k, 0)) for k in ("updated", "child_updated", "probe_updated")):
                assert cutoff > float(node[6]), row
                active.add("frozen_then_update")
            else:
                assert abs(cutoff - float(node[6])) <= 0.0001, row
            if frozen == 100000:
                # The full permutation tree at m <= 6 fits this cap.
                assert int(row["frozen_hit"]) == (exact > cutoff), row
            if int(row["frozen_hit"]):
                # A proof is a first-solve fathom. No CP, even with other RC budgets.
                assert node[7] == "D" and node[5] == "-" and not cp_iters, row
                assert float(node[4]) == floor(float(node[6])) + 1 <= exact, node
                assert "probe_hit" not in row and row["ready"] == row["updated"] == "0", row
                active.add("frozen_proof")
            else:
                assert abs(float(first.get("rlb", node[4])) - float(row["frozen_best"])) <= 0.0001, row
                active.add("frozen_miss")
                if "probe_hit" in row:
                    active.add("frozen_then_cp")
        if "probe_hit" in row:
            assert probe and int(row["depth"]) > 0, row
            first, iters = phases[frozenset(row["fixes"].split(","))]
            live = traced_live.pop(frozenset(row["fixes"].split(",")))
            steps = (100, 250, 500, 750, 1000) if "cut.rc_probe_late = 1" in params else (10, 50)
            tried = [it for it in steps if f"ready{it}" in row]
            hit = int(row["probe_hit"])
            assert int(first["kept"]) > 0 and tried and hit in (0, tried[-1]), row
            assert all(it < iters or it == hit == iters for it in tried), row
            assert all(0 <= int(row[f"probe{it}"]) <= probe for it in tried), row
            assert float(row["probe_cpu"]) >= 0, row
            for key, value in live.items():
                if key.startswith(("probe", "ready", "gl", "scale", "leaves", "cpu", "best", "skip")) and key[-1].isdigit():
                    assert row[key] == value, row
            assert float(row["probe_cutoff"]) >= float(nodes[row["fixes"]][6]) - 0.0001
            if "frozen_cutoff" in row:
                assert row["probe_cutoff"] == row["frozen_cutoff"], row
            for key in ("probe_hit", "probe_cpu", "probe_updated", "probe_cutoff"):
                assert live.get(key) == row.get(key), row
            if tried[0] >= 100:
                assert int(row["probe10"]) == int(row["probe50"]) == 0, row
                assert abs(sum(float(row[f"cpu{it}"]) for it in tried) - float(row["probe_cpu"])) < 0.00001
                for it in tried:
                    skip = row.get(f"skip{it}")
                    if not skip:
                        active.add(f"tried{it}")
                        continue
                    assert skip in ("cp", "gl", "record") and hit != it
                    assert all(row[f"{k}{it}"] == "0" for k in ("ready", "probe", "leaves"))
                    assert f"scale{it}" not in row and f"gl_loss{it}" not in row
                    assert (float(row[f"gl{it}"]) == -float("inf")) == (skip == "cp")
                    if skip == "cp":
                        assert float(row[f"cpu{it}"]) == 0
                    active.add(f"skip{it}_{skip}")
            if hit:
                node = nodes[row["fixes"]]
                assert iters == hit and node[7] == "C" and float(node[5]) > float(node[6]), node
                assert int(row[f"ready{hit}"]) and not int(row["updated"]), row
                if int(row.get("probe_updated", 0)):
                    fixed = pairs(row["fixes"])
                    exact = min(q for p, q in costs.items() if all(p[i] == j for i, j in fixed))
                    assert hit >= 100 and int(row[f"leaves{hit}"]) > 0, row
                    assert float(row["bound"]) == float(node[5]) == exact, row
                    assert float(row["probe_cutoff"]) > float(node[6]), row
                    active.add("probe_witness")
                else:
                    assert float(node[5]) == floor(float(node[6])) + 1, row
                    active.add(f"proof{hit}")
            elif (tried[0] >= 100 or tried == list(steps)) and all(int(row[f"probe{it}"]) == probe for it in tried):
                active.add("probe_miss")
                if int(row["ready"]) and int(row["parent_nodes"]):
                    active.add("probe_exit")
            if hit or not (parent or child):
                assert not any(int(row[k]) for k in ("ready", "parent_nodes", "child_nodes")), row
        else:
            assert parent or child or "frozen_hit" in row, row
        if not int(row["ready"]):
            continue
        node = nodes[row["fixes"]]
        if int(row["children"]):
            if retry:
                check_retries(row, retry, expected_retry_cap, expected_retry_pct)
            else:
                assert "retry_count" not in row, row
            solved, limited, invalid, updated = (int(row["child_" + k]) for k in
                                               ("solved", "limited", "invalid", "updated"))
            assert node[7] == "B" and not invalid and int(node[10]) == limited + (0 if use_child else solved), row
            assert updated == int(use_child and solved > 0), row
            if use_child and limited and not solved and int(row["child_leaves"]):
                active.add("limited_after_leaf")
            if solved:
                # A witness certifies its forced child, never the whole parent.
                p = tuple(map(int, row["child_perm"].split(",")))
                fixed = pairs(row["fixes"]) + pairs(row["child_fix"])
                assert all(p[i] == j for i, j in fixed), row
                value = min(q for x, q in costs.items() if all(x[i] == j for i, j in fixed))
                assert value == costs[p] == int(row["child_best"]), row
                present = any(pairs(key) == fixed for key in nodes)
                assert present != use_child, row
                if updated:
                    assert not int(row["updated"]) and value > float(node[6]), row
                    active.add("child_update")
                    if solved > 1:
                        active.add("multiple")
                    if limited:
                        active.add("mixed_line")
                    if int(node[10]) == 0:
                        active.add("closed_line")
            else:
                assert "child_perm" not in row and "child_best" not in row, row
        if int(row["updated"]):
            fixed = pairs(row["fixes"])
            feasible = [q for p, q in costs.items() if all(p[i] == j for i, j in fixed)]
            assert node[7] == "C" and float(row["bound"]) == min(feasible), row
            assert int(row["parent_leaves"]) > 0
            active.add("witness")
        pn = int(row["parent_nodes"])
        assert 0 <= pn <= parent, row
        assert int(row.get("parent_split", 0)) == int(split and pn > 0), row
        first_pass = int(row["child_nodes"]) - int(row.get("retry_visits", 0))
        assert 0 <= first_pass <= int(row["children"]) * child, row
        if parent == 1 and pn == 1 and node[2] == "-" and ub > min(costs.values()):
            # At the root at least one completion lies below the cutoff.
            # One visit cannot reach a leaf, so this stage cannot raise the bound.
            assert row["base"] == row["bound"], row
            active.add("limited")
        if pn and float(row["bound"]) > float(row["base"]):
            active.add("improved")
            if node[7] == "C":
                active.add("pruned")
        if int(row["excluded"]):
            assert child and int(node[10]) == int(row["children"]) - int(
                row["excluded"]
            )
            active.add(node[9][0])
        if int(row["depth"]) > 0:
            active.add("reduced")
    assert not traced_live, traced_live
    assert not traced_frozen, traced_frozen
    return active


def selective_retries(solver, folder, costs):
    # On both asymmetric cases the root first pass leaves just the
    # optimum-path assignment unresolved at a tight cutoff.
    opt = min(costs.values())

    def run(side, ub, **options):
        solve(solver, folder, costs, side, 1, 1, ub, **options)
        tokens = (folder / "rc").read_text().splitlines()[0].split()
        root = dict(zip(tokens[::2], tokens[1::2]))
        assert root["fixes"] == "-", root
        decisions = [s.rsplit(" ", 1)[0] for s in (folder / "nodes").read_text().splitlines()]
        return root, decisions

    for side in (0, 1):
        root, control = run(side, opt + 2, use_child=True)
        assert root["child_limited"] == "1", root
        root, decisions = run(side, opt + 2, use_child=True, retry=1)
        assert root["retry_limited"] == "1" and decisions == control, root

        # A completed retry can supply a checked witness. It cannot
        # remove a solved child unless witness reuse is enabled.
        for witness in (False, True):
            root, _ = run(side, opt + 2, use_child=witness, retry=500000, split=True)
            assert root["retry_solved"] == "1" and int(root["child_best"]) == opt, root
            assert root["child_limited"] == "0", root
        root, _ = run(side, opt, retry=500000)
        assert root["retry_excluded"] == "1" and root["excluded"] == root["children"], root

        root, _ = run(side, max(costs.values()) + 2, retry=500000)
        assert int(root["child_limited"]) > 1 and root["retry_count"] == "0", root
        # Enough visits to complete the second parent search, but not
        # its one-fifth legacy stage. Check the exact incumbent value.
        assert "witness" in solve(solver, folder, costs, side, 20, 0, opt + 2, split=True)
    return 14


def two_sided_screens(solver, folder, costs):
    # On this eight-way line the three capped children can all be
    # retried at 13 visits. A two-sided first pass must visit exactly
    # those same nodes, with no retry budget charged.
    opt = min(costs.values())
    runs = 0

    def run(side, first, retry, both, local=None):
        nonlocal runs
        controls = f"cut.rc_child_two_sided = {both}\ncut.rc_child_retry_pct = 100"
        params = PARAMS.replace("[settings]", "[settings]\n" + controls)
        if local is not None:
            params = params.replace(
                "[block every]\nbranch = b\nbounds = q, dnn",
                f"[dnn local]\ncut.rc_child_two_sided = {local}\n"
                "[block every]\nbranch = b\nbounds = q, local",
            )
        solve(solver, folder, costs, side, 1, first, opt+775, params=params,
              use_child=True, retry=retry, expected_retry_pct=100)
        runs += 1
        t = (folder/"rc").read_text().splitlines()[0].split()
        return dict(zip(t[::2], t[1::2]))

    for side in (0, 1):
        ref = run(side, 1, 13, 0)
        assert ref["retry_count"] == "3" and ref["retry_limited"] == "1", ref
        plain = run(side, 13, 0, 1, local=0)
        assert plain["child_nodes"] != ref["retry_visits"], plain
        for root in (run(side, 13, 0, 1), run(side, 13, 0, 0, local=1)):
            assert root["child_nodes"] == ref["retry_visits"], root
            assert root["child_leaves"] == ref["retry_leaves"], root
            assert root["child_limited"] == ref["retry_limited"], root
        longer = run(side, 13, 50, 1)
        assert longer["retry_count"] == longer["retry_solved"] == "1", longer
        assert int(longer["child_nodes"])-int(longer["retry_visits"]) == int(ref["retry_visits"])
        assert int(longer["child_best"]) == opt, longer
    return runs


def retry_thresholds(solver, folder):
    # At exactly two limits on an eight-way line, one retry excludes
    # its child. The other reaches a leaf before exhausting 13 visits.
    a, b, c = make_instance("asymB", 8, random.Random(1))
    a = [[101 * x for x in row] for row in a]
    write_dat(folder / "x.dat", a, b, c)
    costs = enumerate_all(a, b, c)
    opt = min(costs.values())
    runs = 0

    def run(gap, cap, limit=500000, local=False, pct=None):
        nonlocal runs
        params = PARAMS
        controls = "".join(f"cut.rc_child_retry_{name} = {value}\n"
                           for name, value in (("cap", cap), ("pct", pct)) if value is not None)
        if local:
            # An explicit global percentage must yield to the named DNN block.
            if pct is not None:
                params = params.replace("[settings]",
                                        f"[settings]\ncut.rc_child_retry_pct = {0 if pct else 100}")
            params = params.replace(
                "[block every]\nbranch = b\nbounds = q, dnn",
                f"[dnn local]\n{controls}\n"
                "[block every]\nbranch = b\nbounds = q, local",
            )
        else:
            params = params.replace("[settings]\n", "[settings]\n" + controls)
        solve(solver, folder, costs, 0, 1, 1, opt + gap, params=params, use_child=True,
              retry=limit, expected_retry_cap=cap, expected_retry_pct=pct)
        runs += 1
        tokens = (folder / "rc").read_text().splitlines()[0].split()
        root = dict(zip(tokens[::2], tokens[1::2]))
        assert root["fixes"] == "-" and root["m"] == "8", root
        return root

    # Two limited children. A cap of one suppresses the whole second
    # pass, not just the second retry. At or above two, both get a turn.
    for local in (False, True):
        root = run(675, 1, local=local)
        assert root["child_limited"] == "2" and root["retry_count"] == "0", root
    for cap, limit in ((None, 13), (None, 500000), (2, 500000), (3, 500000), (0, 500000)):
        root = run(675, cap, limit)
        assert root["retry_count"] == "2" and root["retry_excluded"] == "1", root
        assert int(root["retry_leaves"]) > 0, root
        assert int(root["retry_limited"]) == int(limit == 13), root
        assert int(root["child_updated"]) == int(limit != 13), root

    # Three limited children exceed a quarter. Even the zero sentinel
    # and the largest legal cap must leave all three for normal branching.
    for cap in (0, 80):
        root = run(775, cap)
        assert root["child_limited"] == "3" and root["retry_count"] == "0", root

    # 2/8 = 25% exactly. 3/8 = 37.5% needs at least 38%, and both
    # limits must permit all three. A zero percentage disables retries.
    for gap, misses, pct, cap, expected in (
        (675, 2, 24, 0, 0), (675, 2, 25, 0, 2),
        (775, 3, 37, 0, 0), (775, 3, 38, 0, 3),
        (775, 3, 38, 2, 0), (775, 3, 38, 3, 3),
        (675, 2, 0, 0, 0),
    ):
        root = run(gap, cap, pct=pct)
        assert int(root["retry_count"]) == expected, root
        if not expected:
            assert int(root["child_limited"]) == misses, root
    for pct, expected in ((0, 0), (38, 3)):
        root = run(775, None, local=True, pct=pct)
        assert int(root["retry_count"]) == expected, root

    # No assignment is excludable with a cutoff above every permutation.
    # A single visit for each attempt makes the eight limits observable.
    for pct, expected in ((99, 0), (100, 8)):
        root = run(max(costs.values()) + 2 - opt, 0, limit=1, pct=pct)
        assert root["child_limited"] == "8" and int(root["retry_count"]) == expected, root
    return runs + two_sided_screens(solver, folder, costs)


def early_probes(solver, folder, costs):
    # Leave an improving permutation in the tree, even with exit RC disabled.
    ub = min(costs.values()) + 2

    def decisions():
        # Every bound, cutoff and branching decision, excluding CPU time.
        return [r.rsplit(" ", 1)[0] for r in (folder / "nodes").read_text().splitlines()]

    for side in (0, 1):
        assert not solve(solver, folder, costs, side, 0, 0, ub, PROBE_PARAMS)
        control = decisions()
        missed = solve(solver, folder, costs, side, 0, 0, ub, PROBE_PARAMS, probe=1)
        assert missed == {"probe_miss"}, missed
        assert decisions() == control
        # A hit must stop CP, while a miss can still reach exit screening.
        seen = solve(solver, folder, costs, side, 1, 1, ub, PROBE_PARAMS, probe=20)
        assert {"proof10", "proof50", "probe_exit"} <= seen, (side, seen)

    alone = solve(solver, folder, costs, 1, 0, 0, ub, PROBE_PARAMS, probe=20)
    assert {"proof10", "proof50"} <= alone, alone
    gates = (
        PROBE_PARAMS.replace("cut.cp_iters = 60", "cut.cp_iters = 10"),
        PROBE_PARAMS.replace("cut.warmy = 1", "cut.warmy = 0"),
        PROBE_PARAMS.replace("pool.on = 1", "pool.on = 0"),
        PROBE_PARAMS.replace("pool.on = 1", "pool.on = 1\ncut.rc_probe_max = 3"),
    )
    for gated in gates:
        solve(solver, folder, costs, 1, 0, 0, ub, gated, probe=20)
        assert not (folder / "rc").read_text()
    return 7 + len(gates)


def frozen_probes(solver, folder, costs):
    ub = min(costs.values()) + 2
    for side in (0, 1):
        # A one-visit miss must preserve the first bound and all downstream
        # CP, handover and branching decisions, including their trace fields.
        def control(budget):
            seen = solve(solver, folder, costs, side, 1, 1, ub, FROZEN_PARAMS, probe=20, frozen=budget)
            decisions = [r.rsplit(" ", 1)[0] for r in (folder / "nodes").read_text().splitlines()]
            return seen, decisions

        off, before = control(0)
        missed, after = control(1)
        assert missed == off | {"frozen_miss", "frozen_then_cp"} and before == after, missed
        seen = solve(solver, folder, costs, side, 0, 0, ub, FROZEN_PARAMS, frozen=100000)
        assert {"frozen_proof", "frozen_miss"} <= seen, (side, seen)

    # Only the root has a CP phase to generate cuts. A block-local probe
    # on descendants needs the inherited Y and Z, independent of cut.warmy.
    local = PROBE_PARAMS.replace("cut.warmy = 1", "cut.warmy = 0").replace(
        "[block every]\nbranch = b\nbounds = q, dnn",
        "[dnn pooled]\ncut.rc_frozen_nodes = {frozen}\ncut.zone = 0\n\n"
        "[block root]\nwhen = depth 0\nbranch = b\nbounds = q, dnn\n\n"
        "[block every]\nbranch = b\nbounds = q, pooled",
    )
    assert "frozen_proof" in solve(solver, folder, costs, 1, 0, 0, ub, local, frozen=100000)
    retry = FROZEN_PARAMS.replace("pool.on = 1", "pool.on = 1\ndnn.retry = 1")
    assert "frozen_retry" in solve(solver, folder, costs, 1, 0, 0, ub, retry, frozen=1)
    # A miss followed by a successful incumbent update at CP exit.
    later = FROZEN_PARAMS.replace(
        "[block every]",
        "[dnn no_exit]\ncut.rc_nodes = 0\n\n[block root]\nwhen = depth 0\n"
        "branch = b\nbounds = q, no_exit\n\n[block every]",
    )
    assert "frozen_then_update" in solve(solver, folder, costs, 1, 5000000, 0, ub, later, frozen=1)
    gates = (
        FROZEN_PARAMS.replace("pool.on = 1", "pool.on = 0"),
        FROZEN_PARAMS.replace("dnn.warm = 1", "dnn.warm = 0"),
        FROZEN_PARAMS.replace("dnn.warm = 1", "dnn.warm = 1\ndnn.warm_y = 0"),
    )
    for gated in gates:
        assert not solve(solver, folder, costs, 1, 0, 0, ub, gated, frozen=100000)
    return 9 + len(gates)


def late_probes(solver, folder, costs):
    ub = min(costs.values()) + 2
    def decisions():
        return [r.rsplit(" ", 1)[0] for r in (folder / "nodes").read_text().splitlines()]

    for side in (0, 1):
        args = (solver, folder, costs, side, 5000000, 20000, ub)
        solve(*args, LATE_PARAMS, frozen=1)
        control = decisions()
        miss = solve(*args, LATE_PARAMS, probe=1, frozen=1)
        assert {"tried100", "tried250", "probe_exit"} <= miss, miss
        assert decisions() == control
        # Both filters should be able to decline *all* live walks at this
        # node, without changing the exit proof or suppressing later checks.
        for gate in ("cp", "gl"):
            policy = LATE_PARAMS.replace("[settings]", f"[settings]\ncut.rc_probe_{gate}_gap = 1e-9")
            skips = solve(*args, policy, probe=200000, frozen=1)
            assert {f"skip100_{gate}", f"skip250_{gate}", "witness"} <= skips, skips
            assert decisions() == control
        hits = solve(*args, LATE_PARAMS, probe=200000, frozen=1)
        assert {"probe_witness", "frozen_then_update"} <= hits, hits
        expected = decisions()
        settings = ("cut.rc_probe_cp_gap = 0.1\ncut.rc_probe_gl_gap = 0.1\n"
                    "cut.rc_probe_record = 1\ncut.rc_compact = 1")
        gated = LATE_PARAMS.replace("[settings]", "[settings]\n" + settings)
        assert solve(*args, gated, probe=200000, frozen=1) == hits
        assert decisions() == expected
        exclude = solve(*args[:-1], min(costs.values()), LATE_PARAMS.replace("0.08", "0.025"), probe=200000, frozen=1)
        assert "proof100" in exclude and "probe_witness" not in exclude, exclude
        for stop in ("cut.cp_iters = 100", "cut.cp_iters = 280\ncut.giveup = 100:0"):
            gated = LATE_PARAMS.replace("cut.cp_iters = 280", stop)
            solve(*args, gated, probe=200000, frozen=1)
            assert "probe_hit" not in (folder / "rc").read_text()
    return 18


def auto_scale(solver, folder, costs):
    # With tiny visits the same run reaches frozen, live and post-CP
    # checks. These small instances have room for the largest legal scale.
    for auto in (0, 1):
        params = FROZEN_PARAMS.replace(
            "[settings]", f"[settings]\ncut.rc_auto_scale = {auto}",
        )
        solve(solver, folder, costs, 1, 1, 1, min(costs.values()) + 2, params,
              probe=1, frozen=1)
        def accounting():
            # Compare both scales and all three paths, ignoring process and CPU fields.
            rows = []
            for line in (folder / "rc").read_text().splitlines():
                w = line.split()
                rows.append({k: v for k, v in zip(w[::2], w[1::2]) if k != "pid" and "cpu" not in k})
            return rows

        reference = accounting()
        # Late filters should never reach the old steps 10 and 50.
        options = "cut.rc_compact = 1\ncut.rc_probe_cp_gap = 1e-9\ncut.rc_probe_gl_gap = 1e-9"
        packed = params.replace("[settings]", "[settings]\n" + options)
        solve(solver, folder, costs, 1, 1, 1, min(costs.values()) + 2, packed,
              probe=1, frozen=1)
        assert accounting() == reference
        seen = set()
        for line in (folder / "rc").read_text().splitlines():
            fields = line.split()
            r = dict(zip(fields[::2], fields[1::2]))
            for prefix, suffix in [("frozen_", ""), ("", "10"), ("", "50"), ("", "")]:
                if r.get(prefix + "ready" + suffix) != "1":
                    continue
                scale = int(r[prefix + "scale" + suffix])
                loss = float(r[prefix + "gl_loss" + suffix])
                assert scale == (1 << 22 if auto else 256), r
                assert -1e-4 <= loss <= (int(r["m"])+1)**2 / scale + 1e-4, r
                seen.add(prefix + suffix)
        assert {"frozen_", "10", ""} <= seen, seen
    # Fully funded searches exercise exact solutions and cutoff proofs.
    solve(solver, folder, costs, 1, 5000000, 20000, min(costs.values()) + 2, params,
          probe=200000, frozen=100000)
    return 5


def free_assignment_caps(solver, folder, costs):
    # At seven free assignments only the exit searches can run. At six
    # all four searches have work. One visit keeps the warm children open.
    def run(cap, live, local=False):
        params = FROZEN_PARAMS.replace(
            "[settings]", f"[settings]\ncut.rc_max_free = {cap}\ncut.rc_probe_max = {live}",
        )
        if local:
            params = params.replace(
                "[block every]\nbranch = b\nbounds = q, dnn",
                "[dnn pooled]\ncut.rc_max_free = 6\n\n"
                "[block root]\nwhen = depth 0\nbranch = b\nbounds = q, dnn\n\n"
                "[block every]\nbranch = b\nbounds = q, pooled",
            )
        solve(solver, folder, costs, 1, 1, 1, min(costs.values()) + 2, params, probe=1, frozen=1)
        rows = []
        for line in (folder / "rc").read_text().splitlines():
            t = line.split()
            row = dict(zip(t[::2], t[1::2]))
            m = int(row["m"])
            assert m <= (6 if local and int(row["depth"]) else cap), row
            assert m <= live or "probe_hit" not in row, row
            rows.append(row)
        return rows

    assert not run(0, 80)
    assert any(r["m"] == "7" and int(r["child_nodes"]) for r in run(80, 80))
    assert any(r["m"] == "5" for r in run(5, 80))
    for rows, live in ((run(6, 6), True), (run(6, 5), False), (run(0, 80, local=True), True)):
        assert any(r["m"] == "6" and "frozen_hit" in r and ("probe_hit" in r) == live
                   and int(r["parent_nodes"]) and int(r["child_nodes"]) for r in rows), rows

    par = folder / "run.par"
    base = PARAMS.format(side=1, parent=1, child=1)

    def settings(text):
        par.write_text(text)
        return subprocess.run([solver, "--print-settings", "-p", par], cwd=solver.parent,
                              capture_output=True, text=True, timeout=30)

    defaults = settings(base)
    assert defaults.returncode == 0, defaults.stderr
    for key, value, ceiling in (("cut.rc_max_free", 60, 80), ("cut.rc_probe_max", 30, 80),
                                ("cut.rc_auto_scale", 0, 1), ("cut.rc_split", 0, 1),
                                ("cut.rc_compact", 0, 1), ("cut.rc_probe_record", 0, 1),
                                ("cut.rc_probe_cp_gap", 0, 1), ("cut.rc_probe_gl_gap", 0, 1),
                                ("cut.rc_child_retry", 0, 100000000), ("cut.rc_child_retry_cap", 10, 80),
                                ("cut.rc_child_retry_pct", 25, 100), ("cut.rc_child_two_sided", 0, 1)):
        assert f"setting {key} {value} default policy" in defaults.stdout
        for invalid in (-1, ceiling + 1):
            result = settings(base.replace("[settings]", f"[settings]\n{key} = {invalid}"))
            assert result.returncode == 2 and key in result.stderr and f"0..{ceiling}" in result.stderr, result
    for invalid, reason in (("37.5", "integer"), ("101", "0..100")):
        local = base.replace("bounds = q, dnn", "bounds = q, local")
        result = settings(local + f"\n[dnn local]\ncut.rc_child_retry_pct = {invalid}\n")
        assert result.returncode == 2 and "cut.rc_child_retry_pct" in result.stderr and reason in result.stderr, result
    return 6


def guided_resume(solver, folder, costs, child_only=False, late=False):
    # Give the root no CP phase, so the first guided child can find the
    # optimum by reduced costs while its siblings are still on the stack.
    par, guide, rc = (folder / name for name in ("run.par", "guide", "rc"))
    saved, done = folder / "saved", folder / "done"
    params = PARAMS.replace(
        "[block every]",
        "[block root]\nwhen = depth 0\nbranch = b\nbounds = q\n\n[block every]",
    )
    if child_only:
        params = params.replace("[settings]", "[settings]\ncut.rc_child_witness = 1")
    if late:
        params = LATE_PARAMS
    par.write_text(params.format(side=1, parent=0 if child_only else 5000000, child=20000,
                                 probe=200000, frozen=1))
    opt = min(costs.values())
    guide.write_text(f"{opt}\n" + " ".join(map(str, min(costs, key=costs.get))) + "\n")
    rc.write_text("")
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               QAP_GUIDE_FILE=str(guide), QAP_RC_TRACE=str(rc))
    cmd = [solver, "-p", par, "-s", folder / "none.sym"]
    for args, path, code in [
        (["-u", str(opt + 2)], saved, 3),
        (["-r", saved], done, 0),
    ]:
        run = subprocess.run(
            cmd + args + ["-o", path, folder / "x.dat"], cwd=solver.parent,
            env=env, capture_output=True, text=True, timeout=30,
        )
        assert run.returncode == code, run.stderr + run.stdout[-1000:]
        state = State(str(path))
        assert state.found and state.obj == costs[tuple(map(int, state.perm))] == opt
        assert bool(state.nodes) == (code == 3)
        field = "probe_updated" if late else "child_updated" if child_only else "updated"
        assert f" {field} 1 " in rc.read_text()
    # A checkpoint must not silently pick up a different RC policy.
    if late:
        adjustments = ["cut.rc_probe_late = 0", "cut.rc_probe_cp_gap = 0.00125",
                       "cut.rc_probe_gl_gap = 0.001", "cut.rc_probe_record = 1", "cut.rc_compact = 1"]
    elif child_only:
        adjustments = ["cut.rc_child_witness = 0", "cut.rc_child_retry = 500000",
                       "cut.rc_child_retry_cap = 0", "cut.rc_child_retry_pct = 38",
                       "cut.rc_child_two_sided = 1"]
    else:
        adjustments = ["cut.rc_frozen_nodes = 100000", "cut.rc_split = 1"]
    original = par.read_text()
    for change in adjustments:
        key = change.split()[0]
        if key in original:
            par.write_text(original.replace(key + " = 1", change))
        else:
            par.write_text(original.replace("[settings]", "[settings]\n" + change))
        changed = subprocess.run(cmd + ["-r", saved, folder / "x.dat"], cwd=solver.parent,
                                 env=env, capture_output=True, text=True, timeout=30)
        assert changed.returncode != 0 and "--allow-settings-change" in changed.stderr, changed
        if key in ("cut.rc_child_retry_cap", "cut.rc_child_retry_pct", "cut.rc_child_two_sided"):
            allowed = subprocess.run(cmd + ["--allow-settings-change", "-r", saved, "-o", done,
                                            folder / "x.dat"], cwd=solver.parent, env=env,
                                     capture_output=True, text=True, timeout=30)
            assert allowed.returncode == 0, allowed
            state = State(str(done))
            assert not state.nodes and state.found and state.obj == costs[tuple(map(int, state.perm))] == opt


def main(solver, folder):
    activity = set()
    runs = 0
    for family, seed in [("asymB", 1), ("asymB", 2), ("grid", 3), ("linear", 5)]:
        a, b, c = make_instance(family, 7, random.Random(seed))
        # Preserve the integer lattice but widen the gap to the tight cutoff.
        a = [[101 * x for x in row] for row in a]
        write_dat(folder / "x.dat", a, b, c)
        costs = enumerate_all(a, b, c)
        opt = min(costs.values())
        for side in (0, 1):
            for parent, child, ub in [
                (0, 0, opt + 2),
                (1, 1, opt + 2),
                (5000000, 0, opt),
                (0, 20000, opt + 2),
                (5000000, 20000, opt + 2),
            ]:
                seen = solve(solver, folder, costs, side, parent, child, ub)
                activity.update((side, event) for event in seen)
                runs += 1
            loose = max(costs.values()) + 2
            for limit, ub in [(1, opt + 2), (20, loose), (20000, opt + 2), (20000, loose)]:
                seen = solve(solver, folder, costs, side, 1, limit, ub, use_child=True)
                activity.update((side, event) for event in seen)
                runs += 1
        if family == "asymB":
            runs += selective_retries(solver, folder, costs)
        if family == "asymB" and seed == 1:
            guided_resume(solver, folder, costs)
            guided_resume(solver, folder, costs, child_only=True)
            guided_resume(solver, folder, costs, late=True)
            runs += 2 + late_probes(solver, folder, costs)
            # Exercise intermediate lazy checks, extrapolation and a
            # possible early handover, not just the mandatory first check.
            lazy = PARAMS.replace(
                "cut.cp_iters = 10",
                "cut.cp_iters = 80\ncut.giveup = 30:0\ncut.cp_extrap = 20:1:10:2",
            )
            assert solve(solver, folder, costs, 1, 5000000, 20000, opt + 2, lazy)
            runs += 2
        if family == "asymB" and seed == 2:
            runs += early_probes(solver, folder, costs)
            runs += frozen_probes(solver, folder, costs)
            runs += free_assignment_caps(solver, folder, costs)
            runs += auto_scale(solver, folder, costs)
    runs += retry_thresholds(solver, folder)
    # Every objective has a fractional part. The integer postprocessor
    # must be bypassed even though the recipe explicitly requests it.
    a, b, c = make_instance("linear", 7, random.Random(5))
    c[0] = [x + 0.25 for x in c[0]]
    write_dat(folder / "x.dat", a, b, c)
    costs = enumerate_all(a, b, c)
    solve(solver, folder, costs, 0, 5000000, 20000, min(costs.values()) + 2)
    assert not (folder / "rc").read_text()
    solve(solver, folder, costs, 1, 0, 0, min(costs.values()) + 2, FROZEN_PARAMS, probe=20, frozen=100000)
    assert not (folder / "rc").read_text()
    runs += 2
    for side in (0, 1):
        for event in ("improved", "pruned", "r", "c", "reduced", "limited", "witness",
                      "child_update", "multiple", "closed_line", "mixed_line", "limited_after_leaf"):
            assert (side, event) in activity, (side, event, activity)
    print(f"Passed {runs} reduced-cost solves with exhaustive bound and branch checks.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to keep the checks enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solver", type=Path, default=Path(DEFAULT_SOLVER))
    with tempfile.TemporaryDirectory() as tmp:
        main(parser.parse_args().solver.resolve(), Path(tmp))
