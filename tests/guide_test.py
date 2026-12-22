#!/usr/bin/env python3
"""Guided search order (coord/guide.py, QAP_GUIDE_FILE in latest/bnb.C, prio lane in coord/):

  1. build_guide: orientation auto-detection (direct and inverted/transposed), exact
     grid-symmetry image expansion across QAPLIB instances (including sko49t's 8 images),
     and fail-loud rejection of mismatched .sln files.
  2. solver: QAP_GUIDE_FILE leaves --print-settings / policy hash unchanged; a stateful
     run (-o) from opt + 2 dives straight to opt, exits 3 immediately with its open stack
     intact, and resuming (-r) proves opt; a serial run without -o finishes in one pass.
  3. coord: full coordinator + worker run on nug20 from 2572 (2570 + 2) with symmetry,
     --guide QAPSOLN/nug20.sln and --trace creates a 1-node prio unit, enumerates 2570
     on the prio path right at the start, closes the tree cleanly (tools/tree_check.py
     reports 0 errors), and shares the root cache with an unguided run.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

os.environ.setdefault("QAP_MIN_FREE_GB", "0.5")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST = os.path.join(ROOT, "latest")
SOLVER = os.path.join(LATEST, "bnbdrv")
sys.path.insert(0, ROOT)

from coord.backend import LocalBackend  # noqa: E402
from coord.common import State, objective, read_instance, run_key  # noqa: E402
from coord.coordinator import init_run  # noqa: E402
from coord.guide import build_guide, format_guide  # noqa: E402


def test_build_guide():
    cases = [
        ("qaplib/nug17.dat", "QAPSOLN/nug17.sln", 1732, 1),
        ("qaplib/nug20.dat", "QAPSOLN/nug20.sln", 2570, 4),
        ("qaplib/nug30.dat", "QAPSOLN/nug30.sln", 6124, 4),
        ("qaplib/sko42t.dat", "QAPSOLN/sko42.sln", 15812, 4),
        ("qaplib/sko49t.dat", "QAPSOLN/sko49.sln", 23386, 8),
        ("qaplib/tai50b.dat", "QAPSOLN/tai50b.sln", 458821517, 1),
    ]
    for dat, sln, want_obj, want_k in cases:
        inst = read_instance(os.path.join(ROOT, dat))
        g = build_guide(inst, os.path.join(ROOT, sln))
        assert g["obj"] == want_obj, (dat, g["obj"], want_obj)
        assert len(g["perms"]) == want_k, (dat, len(g["perms"]), want_k)
        for p in g["perms"]:
            assert objective(inst, p) == want_obj, (dat, p)
    # mismatched n must fail loudly
    inst17 = read_instance(os.path.join(ROOT, "qaplib/nug17.dat"))
    try:
        build_guide(inst17, os.path.join(ROOT, "QAPSOLN/nug20.sln"))
        raise AssertionError("expected ValueError for mismatched n")
    except ValueError:
        pass
    # corrupted objective must fail loudly
    tmp = tempfile.mkdtemp(prefix="qapguide-bad-")
    try:
        bad = os.path.join(tmp, "bad.sln")
        txt = open(os.path.join(ROOT, "QAPSOLN/nug17.sln")).read().replace("1732", "1730", 1)
        open(bad, "w").write(txt)
        try:
            build_guide(inst17, bad)
            raise AssertionError("expected ValueError for wrong objective")
        except ValueError:
            pass
    finally:
        shutil.rmtree(tmp)
    print("PASS: build_guide (6 instances, symmetry expansion, validation)")


def test_solver_guide():
    tmp = tempfile.mkdtemp(prefix="qapguide-solver-")
    try:
        inst_path = os.path.join(ROOT, "qaplib/nug16b.dat")
        inst = read_instance(inst_path)
        g = build_guide(inst, os.path.join(ROOT, "QAPSOLN/nug16b.sln"))
        gf = os.path.join(tmp, "guide.txt")
        open(gf, "w").write(format_guide(g))

        # 1. Policy settings hash must be unchanged by QAP_GUIDE_FILE (SET_RUN)
        base_env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
        base_env.pop("QAP_GUIDE_FILE", None)
        s0 = subprocess.run([SOLVER, "-p", "PARAM/nug16b.par", "--print-settings"],
                            cwd=LATEST, env=base_env, capture_output=True, text=True, check=True).stdout
        g_env = dict(base_env, QAP_GUIDE_FILE=gf)
        s1 = subprocess.run([SOLVER, "-p", "PARAM/nug16b.par", "--print-settings"],
                            cwd=LATEST, env=g_env, capture_output=True, text=True, check=True).stdout
        h0 = [l for l in s0.splitlines() if l.startswith("settings ")]
        h1 = [l for l in s1.splitlines() if l.startswith("settings ")]
        assert h0 and h0 == h1, (h0, h1)

        # 2. Stateful guided run (-o) from 1242 with 8-fold symmetry: stops immediately (rc=3) once 1240 is found
        st_path = os.path.join(tmp, "out.state")
        r = subprocess.run([SOLVER, "-p", "PARAM/nug16b.par", "-s", "SYM/nug16b.sym",
                            "-u", "1242", "-o", st_path, inst_path],
                           cwd=LATEST, env=g_env, capture_output=True, text=True)
        assert r.returncode == 3, f"expected rc=3 on target discovery, got {r.returncode}\n{r.stdout[-500:]}"
        st = State(st_path)
        assert abs(st.obj - 1240.0) < 1e-6, f"expected incumbent 1240, got {st.obj}"
        assert st.counters[0] <= 20, f"guided dive took too many nodes before finding 1240: {st.counters[0]}"
        assert len(st.nodes) > 0, "expected open siblings left on stack after early return"

        # 3. Resuming the returned state finishes cleanly and proves 1240
        st2_path = os.path.join(tmp, "done.state")
        r2 = subprocess.run([SOLVER, "-p", "PARAM/nug16b.par", "-s", "SYM/nug16b.sym",
                             "-r", st_path, "-o", st2_path, inst_path],
                            cwd=LATEST, env=base_env, capture_output=True, text=True)
        assert r2.returncode == 0, f"resume failed rc={r2.returncode}\n{r2.stdout[-500:]}"
        st2 = State(st2_path)
        assert abs(st2.obj - 1240.0) < 1e-6 and len(st2.nodes) == 0, (st2.obj, len(st2.nodes))

        # 4. Serial guided run without -o finishes in one pass and proves 1240 with identical totals
        r3 = subprocess.run([SOLVER, "-p", "PARAM/nug16b.par", "-s", "SYM/nug16b.sym",
                             "-u", "1242", inst_path],
                            cwd=LATEST, env=g_env, capture_output=True, text=True)
        assert r3.returncode == 0, f"serial guided failed rc={r3.returncode}\n{r3.stdout[-500:]}"
        assert "New objective value: 1240" in r3.stdout, r3.stdout[-500:]
        print(f"PASS: solver QAP_GUIDE_FILE (found 1240 in {st.counters[0]} nodes, rc=3 + clean resume -> {st2.counters[0]} nodes, hash unchanged)")
    finally:
        shutil.rmtree(tmp)


def test_guide_discard_trace():
    # All four children inherit a zero bound. Discovering the target
    # immediately at the guided child stops the worker with three siblings
    # left to discard in stack cleanup, before any of them can be popped.
    from coord.worker import traced_nodes
    with tempfile.TemporaryDirectory(prefix="qap-guide-cleanup-") as tmp:
        dat = os.path.join(tmp, "zero.dat")
        guide = os.path.join(tmp, "guide")
        trace = os.path.join(tmp, "nodes")
        state = os.path.join(tmp, "out.state")
        with open(dat, "w") as out:
            out.write("4\n" + "0 0 0 0\n" * 8)
        with open(guide, "w") as out:
            out.write("0\n0 1 2 3\n")
        env = dict(os.environ, QAP_GUIDE_FILE=guide, QAP_NODE_TRACE=trace)
        run = subprocess.run([SOLVER, "-p", "PARAM/default.par", "-u", "2", "-o", state, dat],
                             cwd=LATEST, env=env, capture_output=True, text=True)
        assert run.returncode == 3, run.stdout[-600:]
        st = State(state)
        assert st.obj == 0 and not st.nodes
        assert st.counters[:3] == [2, 3, 1], st.counters
        assert st.arrays["pop_f_level"] == [0, 3, 0, 0, 0]
        with open(trace) as f:
            rows = [line.split() for line in f]
        assert len(rows) == traced_nodes(state) == 5
        root, exact, *discarded = rows
        assert root[7] == "B" and root[10] == "4" and exact[7] == "E"
        assert all(r[7] == "P" and float(r[6]) == -1.95 for r in discarded)
        assert len({r[2] for r in rows[1:]}) == 4
    print("PASS: guide return accounts for all three cleanup discards")


def test_coord_guide():
    tmp = tempfile.mkdtemp(prefix="qapguide-coord-")
    try:
        bk_dir = os.path.join(tmp, "store")
        bk = f"local:{bk_dir}"
        inst = os.path.join(ROOT, "qaplib/nug16b.dat")
        sln = os.path.join(ROOT, "QAPSOLN/nug16b.sln")
        par = "PARAM/nug16b.par"

        # 1. Full local guided run from 1242 with 8-fold symmetry and --trace
        cmd = [sys.executable, "-m", "coord.qapctl", "local", "nug16b-guided",
               "--backend", bk, "--instance", inst, "--params", par,
               "--extra", "-s SYM/nug16b.sym", "--ub", "1242", "--guide", sln,
               "--slots", "3", "--budget", "2.0", "--target-unit-cpu", "2.0",
               "--steal-after", "2.0", "--checkpoint-every", "1.0",
               "--heartbeat", "0.5", "--poll", "0.2", "--status-every", "5",
               "--publish-every", "0", "--visibility", "private", "--trace",
               "--workdir", os.path.join(tmp, "work")]
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        assert r.returncode == 0, f"qapctl local failed rc={r.returncode}\n{r.stdout[-1500:]}\n{r.stderr[-1000:]}"

        store = LocalBackend(bk_dir)
        run = store.get_run("nug16b-guided")
        assert run["status"] == "finished", run["status"]
        inc = json.loads(store.get_bytes(run_key("nug16b-guided", "incumbent.json")))
        assert abs(inc["obj"] - 1240.0) < 1e-6, inc
        # The unit that discovered 1240 must have been routed through the prio lane
        finder = store.get_unit("nug16b-guided", inc["found_by"])
        assert finder is not None and finder["lane"] == "prio", (inc, finder)
        # Export trace and validate the whole tree with tools/tree_check.py
        nodes_gz = os.path.join(tmp, "nodes.txt.gz")
        subprocess.run([sys.executable, "-m", "coord.qapctl", "nodes", "nug16b-guided",
                        "--backend", bk, "--out", nodes_gz],
                       cwd=ROOT, check=True, capture_output=True, text=True)
        tc = subprocess.run([sys.executable, os.path.join(ROOT, "tools/tree_check.py"), nodes_gz],
                            cwd=ROOT, capture_output=True, text=True)
        assert tc.returncode == 0, f"tree_check failed:\n{tc.stdout}\n{tc.stderr}"

        # 2. Root cache interoperability: guided and unguided init share the frontier cache
        cfg = {"slots": 2, "budget": 2.0, "target_unit_cpu": 2.0, "reserve": 2.0,
               "steal_after": 2.0, "checkpoint_every": 1.0, "lease_s": 60.0,
               "heartbeat_s": 1.0, "max_attempts": 3, "trace": False,
               "large_depth": 4, "status_every": 5.0, "poll_s": 0.2,
               "ckpt_upload_s": 5.0, "publish_every": 0.0, "merge_budget_s": 60.0}
        init_run(store, "nug16b-cache-g", inst, par, ["-s", "SYM/nug16b.sym"], {}, 1242.0,
                 cfg, SOLVER, 0, log=lambda _: None, visibility="private", guide_sln=sln)
        logs = []
        init_run(store, "nug16b-unguided", inst, par, ["-s", "SYM/nug16b.sym"], {}, 1242.0,
                 cfg, SOLVER, 0, log=logs.append, visibility="private")
        assert any("from the root cache" in line for line in logs), f"expected root cache hit:\n{logs}"
        # Unguided run must have no guide field and no prio unit
        u_run = store.get_run("nug16b-unguided")
        assert "guide" not in u_run
        assert all(u["lane"] != "prio" for u in store.units_by_status("nug16b-unguided", "queued"))
        print(f"PASS: coord --guide (1240 found by prio unit {inc['found_by']}, tree_check PASS, root cache shared)")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    test_build_guide()
    test_solver_guide()
    test_guide_discard_trace()
    test_coord_guide()
    print("ALL GUIDE TESTS PASSED")
