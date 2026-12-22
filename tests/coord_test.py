#!/usr/bin/env python3
"""The coordinator (coord/, docs/distributed/plan.md) against the serial
solver: with a fixed incumbent every scenario must reproduce the serial
node, fathom, enumerate and Frank-Wolfe totals exactly.

  normal     coordinator + one worker, small budgets (units return, steals)
  kill9      the worker is killed (SIGKILL, solvers included) mid-run; a new
             worker takes the units over after their leases run out
  kill9ckpt  the same with 4-second units, so the killed units resume from
             their uploaded checkpoints
  coordkill  the coordinator is killed mid-run and restarted
  crash_marked, crash_applied, crash_saving
             the coordinator stops (QAP_COORD_CRASH) in its 20th merge right
             after marking a unit merged or after applying it, or in its 3rd
             save between writing the totals and totals.json (saves are once
             per cycle, so a short run has far fewer saves than merges); a new
             one replays and finishes
  drain      the worker gets SIGTERM mid-run (spot notice): running units
             return their open nodes; a new worker finishes
  solverkill before the coordinator starts, a worker whose solver writes a file in
             its TMPDIR and kills itself (SIGKILL, as the OOM killer would) fails
             two units: each attempt's TMPDIR is in its own directory, which the
             worker removes, file and all (strong branching's stage-1 states at
             m > 20 leaked from killed solvers, Dec 3); then the run finishes
             with the serial totals
  revive     a unit marked dead stops the coordinator; qapctl revive queues it again
             and the run finishes with the serial totals
  longuid    the first units' uids 254 characters long (QAP_TEST_UID_PAD=126 at
             init, as wil50-261126's after 126 generations of returns), so their
             children's run past 255: every attempt must still run (its directory
             is coord/common.py's local_name), no unit dead
  viscap     the queue refuses to keep a message hidden past 0.2 seconds from its
             receipt (QAP_TEST_VISIBILITY_CAP, the stand-in for SQS's 12 hours),
             with 1-second leases and 6-second units: no unit may be taken over
             (retried 0), as wil50-261126's depth-1 firings were every 12 hours
  capped     --merge-budget 0.001: every tick merges one finished unit, the
             returned ones first, and leaves the rest to the next tick (the
             coordinator's log says capped)
  scale      finished units wait (the coordinator killed, the worker drained),
             20,000 copies of a merged unit join the table, and one tick (and a
             parent-state cleanup) merges the waiting units without reading any
             copy: a tick's reads must not
             grow with the run's table of units (wil50-261126 read all 90,000 at
             each returned merge); then the run finishes
  awsscale   `scale` on the AWS backend (moto), 2,000 copies, and the items
             DynamoDB evaluated in the tick (ScannedCount) fewer than the copies
  noub       no incumbent given: the run finds the optimum and publishes it
             (totals then depend on timing; only the objective is checked)
  aws        `normal` on the AWS backend against a local moto server
             (needs boto3 and moto: --python VENV/bin/python)
  awstworuns `tworuns` on the AWS backend (moto): each run's SQS queues, and
             none left once both have finished
  sbkill     (only with --only: it kills mid-run, and the instance gates run the default list)
             nug18 with strong branching (tests/par/sb.par): the worker is killed
             (SIGKILL) once a unit has uploaded its strong-branching progress
             (QAP_SB_PROGRESS, sb_progress.txt beside its checkpoint); the next
             worker's firings reuse child solves (its QAP_SB_TRACE says so), and the
             totals match the serial run with the same params
  rootcache  nug18 with the DNN (the nug30 recipe's params) and --frontier-depth 1:
             run b, with run a's data, settings and incumbent, reads a's frontier
             pass from the root cache, its nodes' parent states too, and both
             reproduce the serial totals. Only b retains its states through finish.
  tworuns    two runs on one backend at the same time, each on its own
             queues; one is paused partway with units queued (as an estimate
             leaves its solve) and the other must finish meanwhile; the paused
             one is resumed and finishes; both must reproduce the serial totals
  stopped    qapctl stop partway: the coordinator and worker exit, the public
             status says stopped, purge-states deletes the state files; a run
             stopped before any worker came has its queues deleted

Every scenario also checks the public status (coord/publish.py), published
every second: status.json final, with the run's totals; totals.state the same
statistics; report.txt the solver's report; history.json growing in time
(across a coordinator restart too); public/runs/index.json lists the run once
with its final totals. noub runs with --visibility private and must publish
nothing, and is not in the catalog.

  python3 tests/coord_test.py [--instance nug17 --opt 1732] [--only kill9,drain] [--python PY]
"""
import argparse
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
os.environ.setdefault("QAP_MIN_FREE_GB", "0.5")   # the worker's disk guard: a test machine's disk is small

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
FIXES = ["-F", "0:0"]   # the "fixes" scenario's subtree
FAST = ["--ckpt-upload", "0.5", "--budget", "0.3", "--target-unit-cpu", "0.5", "--steal-after", "0.5", "--heartbeat", "0.5",
        "--checkpoint-every", "0.2", "--poll", "0.3", "--status-every", "5", "--slots", "3", "--publish-every", "1"]


def public_problems(r, private=False):
    """what is wrong with a finished run's public status (coord/publish.py)"""
    import json
    from coord.backend import open_backend
    from coord.common import State
    b = open_backend(r.backend)
    key = lambda name: f"public/runs/{r.run_id}/{name}"
    status = b.get_bytes(key("status.json"))
    catalog = json.loads(b.get_bytes("public/runs/index.json") or b'{"runs": []}')["runs"]
    entry = [c for c in catalog if c["run"] == r.run_id]
    if private:
        published = status is not None or b.list(f"public/runs/{r.run_id}/") or entry
        return ["a private run published"] if published else []
    if status is None:
        return ["no public status.json"]
    s, problems = json.loads(status), []
    want = totals(r.results())
    if not (s["status"] == "finished" and s["final"]):
        problems.append(f"status {s['status']}, final {s['final']}")
    got = (s["nodes"]["evaluated"], s["nodes"]["fathomed"], s["nodes"]["enumerated"])
    if got != want[0] or s["fw_iterations"] != want[1] or s["nodes"]["open"] != 0:
        problems.append(f"status.json nodes {got} fw {s['fw_iterations']} open {s['nodes']['open']}")
    tmp = os.path.join(r.tmp, "public-totals.state")
    if not b.get_file(key("totals.state"), tmp) or tuple(State(tmp).counters[:3]) != want[0]:
        problems.append("totals.state does not hold the run's totals")
    report = (b.get_bytes(key("report.txt")) or b"").decode()
    if totals(report)[:2] != want[:2] or "\nlevel " not in report:
        problems.append("report.txt is not the run's report with the solver's tables")
    if len(entry) != 1 or entry[0]["status"] != "finished" or not entry[0]["final"] or \
            (entry[0]["nodes"], entry[0]["fathomed"]) != want[0][:2]:
        problems.append(f"public/runs/index.json: {len(entry)} entries for the run, not its final totals")
    if s["files"].get("params") != "params.par" or \
            b.get_bytes(key("params.par")) != b.get_bytes(f"runs/{r.run_id}/params.par"):
        problems.append("params.par is not the params file the run was given")
    # a --trace run's tree: at the end every branched node's subtree is closed (coord/tree.py)
    sub = s["nodes"].get("subtrees_by_depth")
    if s["files"].get("tree") and not (sub and sum(sub["branched"]) > 0 and sub["branched"] == sub["closed"]):
        problems.append(f"status.json subtrees_by_depth {sub}: not every branched node closed")
    h = json.loads(b.get_bytes(key("history.json")) or b"[]")
    if len(h) < 2 or h[-1]["nodes"] != want[0][0] or any(x["wall_s"] > y["wall_s"] for x, y in zip(h, h[1:])):
        problems.append(f"history.json: {len(h)} samples, not ending on the totals or not in time order")
    return problems


def totals(text):
    m = re.search(r"Nodes: (\d+) / (\d+) / (\d+)", text)
    f = re.search(r"fw iterations: (\d+)", text)
    b = re.search(r"best objective (\S+)", text)
    return (tuple(map(int, m.groups())) if m else None, int(f.group(1)) if f else None,
            float(b.group(1)) if b else None)


def serial(inst, opt, flags=()):
    r = subprocess.run([os.path.join(ROOT, "latest", "bnbdrv"), "-p", "PARAM/default.par", "-u", str(opt)]
                       + list(flags) + [os.path.join(ROOT, "qaplib", inst + ".dat")], cwd=os.path.join(ROOT, "latest"),
                       capture_output=True, text=True)
    return totals(r.stdout)


class Run:
    def __init__(self, py, backend, run_id, inst, opt, extra=(), lease=4):
        self.py, self.backend, self.run_id = py, backend, run_id
        self.args = ["--backend", backend]
        self.init = ["init", run_id] + self.args + ["--instance", os.path.join(ROOT, "qaplib", inst + ".dat"),
                                                    "--lease", str(lease)] + FAST + list(extra)
        if opt is not None:
            self.init += ["--ub", str(opt)]
        self.procs = []
        self.tmp = tempfile.mkdtemp(prefix="coordtest-")

    def ctl(self, *a, wait=True, log=None, env=None):
        cmd = [self.py, "-m", "coord.qapctl"] + list(a)
        out = open(log, "a") if log else subprocess.DEVNULL
        e = dict(os.environ, **(env or {}))
        p = subprocess.Popen(cmd, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT, start_new_session=True, env=e)
        if wait:
            p.wait()
            return p
        self.procs.append(p)
        return p

    def worker(self, tag, env=None):
        return self.ctl("worker", self.run_id, *self.args, "--slots", "3", "--workdir",
                        os.path.join(self.tmp, tag), wait=False, log=os.path.join(self.tmp, tag + ".log"), env=env)

    def coordinator(self, tag="coord", env=None):
        return self.ctl("coordinator", self.run_id, *self.args, "--poll", "0.3", wait=False,
                        log=os.path.join(self.tmp, tag + ".log"), env=env)

    def results(self):
        from coord.backend import open_backend
        b = open_backend(self.backend)
        data = b.get_bytes(f"runs/{self.run_id}/results.txt")
        return data.decode() if data else ""

    def cleanup(self):
        for p in self.procs:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)


def wait_all(procs, timeout):
    t0 = time.time()
    for p in procs:
        p.wait(timeout=max(1, timeout - (time.time() - t0)))


def two_runs(name, py, base, inst, opt, aws_endpoint=None):
    """two runs on one backend, each on its own queues (docs/review_nov18_runs.md, item 1): run a
    is paused once it has merged a few units, run b must finish while a stays paused with its
    units queued, then a is resumed and finishes"""
    from coord.backend import open_backend
    be = f"local:{os.path.join(base, name)}" if not aws_endpoint else \
        f"aws:qaptest/{name}?region=eu-north-1&name=qt{int(time.time())}&endpoint={aws_endpoint}"
    runs = [Run(py, be, f"{name}_{x}", inst, opt) for x in "ab"]
    a, b = runs
    store = open_backend(be)
    problems = []
    try:
        if aws_endpoint:
            a.ctl("aws-setup", *a.args)
        for r in runs:
            r.ctl(*r.init, log=os.path.join(r.tmp, "init.log"))
        pa = [a.coordinator(), a.worker("w1")]
        pb = [b.coordinator(), b.worker("w1")]
        t_end = time.time() + 60
        while time.time() < t_end and store.count_by_status(a.run_id).get("merged", 0) < 3:
            time.sleep(0.05)
        a.ctl("pause", a.run_id, *a.args, log=os.path.join(a.tmp, "pause.log"))
        # its worker drained (it looks at the run's status every 10 s, longer than this run takes),
        # as an estimate's instances go: the running units return their open nodes
        pa[1].send_signal(signal.SIGTERM)
        try:
            pa[1].wait(timeout=60)
        except subprocess.TimeoutExpired:
            problems.append("run a's worker did not drain")
        try:
            wait_all(pb, 120)
        except subprocess.TimeoutExpired:
            problems.append("run b did not finish while run a was paused")
        if store.get_run(a.run_id).get("status") != "paused":
            problems.append(f"run a is {store.get_run(a.run_id).get('status')}, not paused")
        if not store.count_by_status(a.run_id).get("queued"):
            problems.append(f"run a was paused with nothing queued ({store.count_by_status(a.run_id)}): "
                            f"the scenario did not test a paused run's units")
        a.ctl("resume", a.run_id, *a.args, log=os.path.join(a.tmp, "pause.log"))
        pa[1] = a.worker("w2")
        try:
            wait_all(pa, 120)
        except subprocess.TimeoutExpired:
            problems.append("run a did not finish after its resume")
        got = [totals(r.results()) for r in runs]
        if got[0] != got[1]:
            problems.append(f"the two runs' totals differ: {got[0]} and {got[1]}")
        left = sum(store.depth(r.run_id, lane) for r in runs for lane in ("large", "small"))
        if left:
            problems.append(f"{left} messages left in the finished runs' queues")
        if aws_endpoint:
            q = store.sqs.list_queues(QueueNamePrefix=f"{store.name}-units-").get("QueueUrls", [])
            if q:
                problems.append(f"queues left after both runs finished: {q}")
        units = [u for r in runs for u in store.all_units(r.run_id)]
        a.stats = {"units": len(units), "retried": sum(u["attempt"] > 1 for u in units),
                   "returned": sum(u.get("outcome") == "returned" for u in units),
                   "resumed": sum(bool(u.get("resumed_from_ckpt")) for u in units)}
        a.public = problems
        a.tmp = " and ".join(r.tmp for r in runs)
        return got[1], a
    finally:
        for r in runs:
            r.cleanup()


def stored_parent(store, run):
    """Give at least one real input an external DNN parent even if the cache stored it inline."""
    from coord import warm
    for u in store.units_by_status(run, "queued"):
        if u.get("warm"):
            key = warm.warm_key(run, u["warm"][0])
            return key, store.get_bytes(key)
        data = store.get_bytes(u["in_key"])
        token = re.search(rb" (dnn64:[^\s]+)", data)
        if token:
            name = "123456789abcdef0.dnn"
            key = warm.warm_key(run, name)
            store.put_bytes(key, token[1] + b"\n")
            store.put_bytes(u["in_key"], data.replace(token[1], b"@warm/" + name.encode()))
            store.update_unit(run, u["uid"], {"warm": [name]})
            return key, token[1] + b"\n"
    raise AssertionError("no DNN parent in cached frontier")


def root_cache(name, py, base, inst, opt):
    """run a's frontier pass goes to the root cache; run b, the same problem, settings and incumbent,
    reads it back instead of running it (its init log says so), parent states included (the depth-1
    nodes were bounded with the DNN: their children start from them); both match the serial run"""
    import json
    from coord import warm
    from coord.backend import open_backend
    from coord.coordinator import Coordinator
    par = "../infra/phase1/recipes/nug30.par"
    inst, opt = "nug18", 1930
    ref = serial_with(inst, opt, par)
    be = f"local:{os.path.join(base, name)}"
    extra = ["--params", par, "--frontier-depth", "1", "--budget", "2", "--target-unit-cpu", "2"]
    a, b = (Run(py, be, f"{name}_{x}", inst, opt, extra) for x in "ab")
    store = open_backend(be)
    problems = []
    run = b.run_id

    def ctl(cmd, *extra):
        return b.ctl(cmd, run, *b.args, *extra).returncode

    try:
        for r in (a, b):
            r.ctl(*r.init, log=os.path.join(r.tmp, "init.log"))
            if r is b:
                # Enable retention after init. An existing coordinator must see it on its next
                # tick, then a new coordinator must honor it through merge and finish.
                if ctl("retain-states") == 0:
                    problems.append("enabled retention on a running solve")
                ctl("pause")
                before = store.get_run(run)
                parent, payload = stored_parent(store, run)
                c = Coordinator(store, run, log=lambda *_: None)
                if ctl("retain-states") or store.get_run(run) != dict(before, retain_states=True):
                    problems.append("retain-states failed or changed the paused solve")
                # An old parent no queued unit names would normally be collected.
                old = warm.warm_key(run, "0123456789abcdef.dnn")
                store.put_bytes(old, b"old")
                os.utime(store._path(old), (1, 1))
                c.tick()
                c._warm_gc(force=True)
                if not store.exists(old):
                    problems.append("parent collected during retention")
                ctl("resume")
            try:
                wait_all([r.coordinator(), r.worker("w1")], 300)
            except subprocess.TimeoutExpired:
                problems.append(f"run {r.run_id} did not finish")
        la, lb = (open(os.path.join(r.tmp, "init.log")).read() for r in (a, b))
        if "root cache" in la:
            problems.append("run a read the root cache, which was empty")
        if "from the root cache" not in lb:
            problems.append("run b ran its frontier pass instead of reading the root cache")
        # the depth-2 nodes start from their depth-1 parents' DNN states, which the cached frontier
        # holds (inline at ship.bits 64, or as warm/ files): a cold start would change the iterations
        if "missing from the store" in open(os.path.join(b.tmp, "w1.log")).read():
            problems.append("run b's worker found parent states missing (w1.log)")
        da, db = (dnn_by_level(r.results()) for r in (a, b))
        if not da or da != db:
            problems.append(f"DNN nodes and iterations by level differ: {da} and {db}")
        got = [totals(r.results()) for r in (a, b)]
        if got[0] != got[1] or got[0][0] != ref[0] or got[0][1] != ref[1]:
            problems.append(f"totals {got[0]} and {got[1]} against the serial {ref}")
        units = store.all_units(b.run_id)
        if store.list(f"runs/{a.run_id}/warm/") or any(store.exists(u["in_key"]) for u in store.all_units(a.run_id)):
            problems.append("default cleanup left states behind")
        if not json.loads(store.get_bytes(f"runs/{run}/status.json")).get("retain_states"):
            problems.append("retention missing from final status")
        if ctl("purge-states") == 0:
            problems.append("purged protected states without explicit override")
        if not payload or store.get_bytes(parent) != payload:
            problems.append("initial warm parent missing or changed after finish")
        # Restore every input in a clean directory and fetch its referenced parents.
        restored = os.path.join(b.tmp, "in.state")
        for u in units:
            if not store.get_file(u["in_key"], restored) or warm.fetch(store, run, restored):
                problems.append(f"could not restore {u['uid']} with its parents")
                break
        if ctl("purge-states", "--include-retained") or store.list(f"runs/{run}/warm/") or \
                any(store.exists(u["in_key"]) for u in units):
            problems.append("explicit purge left retained states behind")
        b.stats = {"units": len(units), "retried": sum(u["attempt"] > 1 for u in units),
                   "returned": sum(u.get("outcome") == "returned" for u in units), "resumed": 0}
        b.public = problems
        return (ref[0], ref[1], float(opt)) if not problems else got[1], b
    finally:
        for r in (a, b):
            r.cleanup()


def sb_kill(name, py, base, inst, opt):
    """a firing's attempt killed mid-way: the next attempt fetches the unit's strong-branching
    progress and repeats only the child solves it lacks; the tree is the serial run's"""
    from coord.backend import open_backend
    par = "../tests/par/sb.par"
    inst, opt = "nug18", 1930
    ref = serial_with(inst, opt, par)
    be = f"local:{os.path.join(base, name)}"
    r = Run(py, be, name, inst, opt, ["--params", par, "--budget", "20", "--target-unit-cpu", "20"])
    store = open_backend(be)
    problems = []
    try:
        r.ctl(*r.init, log=os.path.join(r.tmp, "init.log"))
        c = r.coordinator()
        w = r.worker("w1")
        t_end, seen = time.time() + 180, False
        while time.time() < t_end and not seen:
            seen = any(store.exists(f"runs/{r.run_id}/units/{u['uid']}/sb_progress.txt")
                       for u in store.units_by_status(r.run_id, "leased"))
            time.sleep(0.2)
        if not seen:
            problems.append("no leased unit uploaded strong-branching progress")
        os.killpg(w.pid, signal.SIGKILL)       # the worker and its solvers, mid-firing
        w.wait()
        time.sleep(1)
        trace = os.path.join(r.tmp, "w2.sb.txt")
        w = r.worker("w2", env={"QAP_SB_TRACE": trace})
        try:
            wait_all([c, w], 600)
        except subprocess.TimeoutExpired:
            problems.append("the run did not finish")
        reused = sum(int(m) for m in re.findall(r"(\d+) reused", open(trace).read())) if os.path.exists(trace) else 0
        if not reused:
            problems.append("the second worker's firings reused no child solve")
        got = totals(r.results())
        if got[0] != ref[0]:
            problems.append(f"totals {got} against the serial {ref}")
        units = store.all_units(r.run_id)
        r.stats = {"units": len(units), "retried": sum(u["attempt"] > 1 for u in units),
                   "returned": sum(u.get("outcome") == "returned" for u in units),
                   "resumed": sum(bool(u.get("resumed_from_ckpt")) for u in units), "reused": reused}
        r.public = problems
        return (ref[0], ref[1], float(opt)) if not problems else got, r
    finally:
        r.cleanup()


def revive_run(name, py, base, inst, opt):
    """a dead unit (failed max_attempts times) stops the coordinator; qapctl revive re-queues it, and a
    coordinator and worker started after finish the run with the serial totals"""
    from coord.backend import open_backend
    ref = serial(inst, int(opt))
    r = Run(py, f"local:{os.path.join(base, name)}", name, inst, opt)
    store = open_backend(r.backend)
    problems = []
    try:
        r.ctl(*r.init, log=os.path.join(r.tmp, "init.log"))
        u = sorted(store.units_by_status(r.run_id, "queued"), key=lambda x: x["uid"])[0]
        store.update_unit(r.run_id, u["uid"], {"status": "dead", "attempt": 3, "rc": -1, "error": "test"},
                          expect={"status": "queued"})
        c = r.coordinator("coord1")
        try:
            rc = c.wait(timeout=60)
            if rc == 0:
                problems.append("the coordinator went on with a dead unit")
        except subprocess.TimeoutExpired:
            problems.append("the coordinator did not stop on the dead unit")
        r.ctl("revive", r.run_id, *r.args, log=os.path.join(r.tmp, "revive.log"))
        if "1 dead unit(s) re-queued" not in open(os.path.join(r.tmp, "revive.log")).read():
            problems.append("qapctl revive did not re-queue the unit (revive.log)")
        try:
            wait_all([r.coordinator("coord2"), r.worker("w1")], 300)
        except subprocess.TimeoutExpired:
            problems.append("the run did not finish after the revive")
        got = totals(r.results())
        if got[0] != ref[0] or got[1] != ref[1]:
            problems.append(f"totals {got} against the serial {ref}")
        units = store.all_units(r.run_id)
        r.stats = {"units": len(units), "retried": sum(u["attempt"] > 1 for u in units),
                   "returned": sum(u.get("outcome") == "returned" for u in units), "resumed": 0}
        r.public = problems
        return got, r
    finally:
        r.cleanup()


def dnn_by_level(text):
    """(level, nodes, iterations) of a report's "DNN bound by level" table"""
    part = text.split("DNN bound by level:")[-1] if "DNN bound by level:" in text else ""
    return [(int(m.group(1)), int(m.group(2)), int(m.group(3))) for m in
            re.finditer(r"^\s*(\d+)\s+(\d+)\s+[\d.]+\s+[\d.]+\s+(\d+)", part.split("\n\n")[0], re.M)]


def serial_with(inst, opt, params):
    r = subprocess.run([os.path.join(ROOT, "latest", "bnbdrv"), "-p", params, "-u", str(opt),
                        os.path.join(ROOT, "qaplib", inst + ".dat")], cwd=os.path.join(ROOT, "latest"),
                       capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"))
    return totals(r.stdout)


def stopped_run(name, py, base, inst, opt):
    """qapctl stop on a run partway (a): its coordinator and worker exit, its
    public status and catalog entry say stopped and final, purge-states
    deletes its unit state files. A run stopped before any worker came (c)
    has its queues deleted with its queued units' messages; a run (b) on the
    same backend then finishes."""
    import glob
    import json
    from coord.backend import open_backend
    from coord.common import LANES
    be = f"local:{os.path.join(base, name)}"
    a, b, c = (Run(py, be, f"{name}_{x}", inst, opt) for x in "abc")
    store = open_backend(be)
    problems = []
    try:
        a.ctl(*a.init, log=os.path.join(a.tmp, "init.log"))
        procs = [a.coordinator(), a.worker("w1")]
        t_end = time.time() + 60
        while time.time() < t_end and store.count_by_status(a.run_id).get("merged", 0) < 3:
            time.sleep(0.05)
        a.ctl("stop", a.run_id, *a.args, log=os.path.join(a.tmp, "stop.log"))
        try:
            wait_all(procs, 60)
        except subprocess.TimeoutExpired:
            problems.append("the stopped run's coordinator or worker did not exit")
        s = json.loads(store.get_bytes(f"public/runs/{a.run_id}/status.json") or b"{}")
        entry = [e for e in json.loads(store.get_bytes("public/runs/index.json"))["runs"] if e["run"] == a.run_id]
        if (s.get("status"), s.get("final")) != ("stopped", True) or not entry or \
                (entry[0]["status"], entry[0]["final"]) != ("stopped", True):
            problems.append(f"public status {s.get('status')}/{s.get('final')}, catalog {entry}")
        part = (store.get_bytes(f"runs/{a.run_id}/results_partial.txt") or b"").decode()
        if not part.startswith("PARTIAL: the solve stopped") or "---- RESULTS ----" not in part:
            problems.append("the stopped run has no results_partial.txt in results.txt's format")
        a.ctl("purge-states", a.run_id, *a.args, log=os.path.join(a.tmp, "stop.log"))
        left = glob.glob(os.path.join(base, name, "store", "runs", a.run_id, "units", "**", "*.state"), recursive=True)
        if left:
            problems.append(f"{len(left)} state files left after purge-states")
        c.ctl(*c.init, log=os.path.join(c.tmp, "init.log"))
        queued = sum(store.depth(c.run_id, lane) for lane in LANES)
        c.ctl("stop", c.run_id, *c.args, log=os.path.join(c.tmp, "stop.log"))
        depth = sum(store.depth(c.run_id, lane) for lane in LANES)
        if depth or not queued:
            problems.append(f"{depth} messages left in the stopped run's queues, of its {queued}")
        b.ctl(*b.init, log=os.path.join(b.tmp, "init.log"))
        try:
            wait_all([b.coordinator(), b.worker("w1")], 120)
        except subprocess.TimeoutExpired:
            problems.append("the second run did not finish")
        b.public = problems
        b.stats = {"units": len(store.all_units(b.run_id)), "retried": 0, "returned": 0, "resumed": 0}
        return totals(b.results()), b
    finally:
        for r in (a, b, c):
            r.cleanup()


BLOAT = "zbloat"


class CountingBackend:
    """a backend that counts the bloat units (uids BLOAT...) each read hands back; count_by_status, and a
    count of the merged units, read every unit of the run, and count as reading every copy"""
    def __init__(self, b, copies):
        self.b, self.copies, self.read, self.calls = b, copies, 0, []

    def __getattr__(self, k):
        f = getattr(self.b, k)
        if k in ("all_units", "units_by_status", "units_merged_after"):
            def reads(*a, **kw):
                out = f(*a, **kw)
                n = sum(1 for u in out if u["uid"].startswith(BLOAT))
                self.read += n
                if n:
                    self.calls.append(f"{k}{a[1:]}: {n}")
                return out
            return reads
        if k == "count_by_status" or k == "count_status":
            def counts(*a, **kw):
                if k == "count_by_status" or a[1] == "merged":
                    self.read += self.copies
                    self.calls.append(f"{k}{a[1:]}")
                return f(*a, **kw)
            return counts
        return f


def scale_run(name, py, base, inst, opt, aws_endpoint=None):
    """one tick's reads against a table of units grown by copies of a merged unit (docs/coordinator_throughput.md):
    the coordinator must merge what waits without reading the copies; on the AWS backend the items DynamoDB
    evaluated during the tick (ScannedCount, through botocore's after-call events) must be fewer than the
    copies too. Then the copies go and the run finishes with the serial totals."""
    import json
    from coord.backend import open_backend
    from coord.coordinator import Coordinator
    aws = name == "awsscale"
    copies = 2000 if aws else 20000
    if aws:
        r = Run(py, f"aws:qaptest/{name}?region=eu-north-1&name=qs{int(time.time())}&endpoint={aws_endpoint}",
                name, inst, opt)
        r.ctl("aws-setup", *r.args)
    else:
        r = Run(py, f"local:{os.path.join(base, name)}", name, inst, opt)
    problems = []
    try:
        r.ctl(*r.init, log=os.path.join(r.tmp, "init.log"))
        store = open_backend(r.backend)
        c, w = r.coordinator(), r.worker("w1")
        t_end = time.time() + 60
        while time.time() < t_end and store.count_status(r.run_id, "merged") < 5:
            time.sleep(0.05)
        os.killpg(c.pid, signal.SIGKILL)          # finished units now wait
        c.wait()
        time.sleep(2)
        os.killpg(w.pid, signal.SIGTERM)          # the worker returns what it holds
        w.wait(timeout=60)
        waiting = sum(store.count_status(r.run_id, s) for s in ("done", "returned"))
        tmpl = dict(store.units_by_status(r.run_id, "merged")[0])
        tmpl.pop("merged_seq", None)              # outside the replay's index
        for i in range(copies):
            store.put_unit(r.run_id, dict(tmpl, uid=f"{BLOAT}{i:05d}", status="merged"))
        scanned = [0]
        if aws:
            def after(**kw):
                parsed = kw.get("parsed") or {}
                scanned[0] += parsed.get("ScannedCount", len(parsed.get("Items", [])))
            for op in ("Query", "Scan"):
                store.ddb.meta.events.register(f"after-call.dynamodb.{op}", after)
        cb = CountingBackend(store, copies)
        coord = Coordinator(cb, r.run_id, log=lambda *a: None)
        cb.read, cb.calls, scanned[0] = 0, [], 0
        before = coord.units_merged
        t0 = time.time()
        coord.tick()
        coord._warm_gc(force=True)                # the parent-state cleanup too, every 10 minutes in a run
        tick_s = time.time() - t0
        merged = coord.units_merged - before
        if not waiting or merged < waiting:
            problems.append(f"the tick merged {merged} of the {waiting} units waiting")
        if cb.read:
            problems.append(f"a tick read {cb.read} of the {copies} copies: {'; '.join(cb.calls[:4])}")
        if aws and scanned[0] >= copies:
            problems.append(f"DynamoDB evaluated {scanned[0]} items in the tick, with {copies} copies in the table")
        print(f"  {name}: one tick and a parent-state cleanup merged {merged} units in {tick_s:.2f} s, "
              f"read {cb.read} of {copies} copies"
              + (f", DynamoDB evaluated {scanned[0]} items" if aws else ""))
        if aws:
            for i in range(copies):
                store.ddb.delete_item(TableName=f"{store.name}-units",
                                      Key={"run_id": {"S": r.run_id}, "uid": {"S": f"{BLOAT}{i:05d}"}})
        else:
            con = store._tx()
            con.execute("DELETE FROM units WHERE run_id = ? AND uid LIKE ?", (r.run_id, BLOAT + "%"))
            con.execute("COMMIT")
        wait_all([r.coordinator("coord2"), r.worker("w2")], 400)
        units = store.all_units(r.run_id)
        r.stats = {"units": len(units), "retried": sum(u["attempt"] > 1 for u in units),
                   "returned": sum(u.get("outcome") == "returned" for u in units),
                   "resumed": sum(bool(u.get("resumed_from_ckpt")) for u in units)}
        r.public = problems + public_problems(r)
        return totals(r.results()), r
    finally:
        r.cleanup()


def dying_worker(r):
    """solverkill: a worker (workdir wdying) whose solver records its TMPDIR, leaves a file there and
    kills itself; drained once two units have failed. Returns the TMPDIRs and the workdir"""
    rec, fake, wd = (os.path.join(r.tmp, x) for x in ("tmpdirs.txt", "dying-solver", "wdying"))
    with open(fake, "w") as f:
        f.write(f'#!/bin/sh\necho "$TMPDIR" >> "{rec}"\n: > "$TMPDIR/qap-sb-1-0-0.bin"\nkill -9 $$\n')
    os.chmod(fake, 0o755)
    w = r.ctl("worker", r.run_id, *r.args, "--slots", "1", "--solver", fake, "--workdir", wd, wait=False,
              log=os.path.join(r.tmp, "wdying.log"))
    t_end = time.time() + 60
    while time.time() < t_end and not (os.path.exists(rec) and len(open(rec).read().split()) >= 2):
        time.sleep(0.1)
    os.kill(w.pid, signal.SIGTERM)    # drain: the attempt under way, if any, ends and its directory goes
    w.wait(timeout=60)
    return (open(rec).read().split() if os.path.exists(rec) else []), wd


def scenario(name, py, base, inst, opt, aws_endpoint=None):
    if name in ("scale", "awsscale"):
        return scale_run(name, py, base, inst, opt, aws_endpoint)
    if name in ("tworuns", "awstworuns"):
        return two_runs(name, py, base, inst, opt, aws_endpoint if name == "awstworuns" else None)
    if name == "stopped":
        return stopped_run(name, py, base, inst, opt)
    if name == "rootcache":
        return root_cache(name, py, base, inst, opt)
    if name == "sbkill":
        return sb_kill(name, py, base, inst, opt)
    if name == "revive":
        return revive_run(name, py, base, inst, opt)
    if name == "aws":
        backend = f"aws:qaptest/{name}?region=eu-north-1&name=qt{int(time.time())}&endpoint={aws_endpoint}"
        r = Run(py, backend, name, inst, opt)
        r.ctl("aws-setup", *r.args)
    else:
        extra = ["--budget", "4", "--target-unit-cpu", "4", "--steal-after", "3"] if name == "kill9ckpt" else []
        extra += ["--budget", "6", "--target-unit-cpu", "6", "--steal-after", "3"] if name == "viscap" else []
        extra += ["--visibility", "private"] if name == "noub" else []
        extra += ["--merge-budget", "0.001"] if name == "capped" else []
        # fixes: a subtree run, -F in the solver flags (the units resume state
        # files, which the solver does not take together with -F)
        extra += ["--extra", " ".join(FIXES), "--trace"] if name == "fixes" else []
        r = Run(py, f"local:{os.path.join(base, name)}", name, inst, opt if name != "noub" else None, extra,
                lease=1 if name == "viscap" else 4)
    try:
        r.ctl(*r.init, log=os.path.join(r.tmp, "init.log"),
              env={"QAP_TEST_UID_PAD": "126"} if name == "longuid" else None)
        dying = dying_worker(r) if name == "solverkill" else None
        crash = name.startswith("crash_")
        # crash_*: the coordinator exits at a chosen point of its 20th merge
        # (its 3rd save for crash_saving: one save per cycle, after several merges)
        n_crash = 3 if name == "crash_saving" else 20
        c = r.coordinator(env={"QAP_COORD_CRASH": f"{name[6:]}:{n_crash}"} if crash else None)
        w = r.worker("w1", env={"QAP_TEST_VISIBILITY_CAP": "0.2"} if name == "viscap" else None)
        if name == "kill9ckpt":
            # kill once a running unit has uploaded a checkpoint
            from coord.backend import open_backend
            b = open_backend(r.backend)
            t_end = time.time() + 30
            while time.time() < t_end and not any(
                    b.exists(f"runs/{r.run_id}/units/{u['uid']}/ckpt.state")
                    for u in b.units_by_status(r.run_id, "leased")):
                time.sleep(0.1)
            time.sleep(0.3)
        if name in ("kill9", "kill9ckpt"):
            if name == "kill9":
                time.sleep(3)
            os.killpg(w.pid, signal.SIGKILL)       # the worker and its solvers
            w.wait()
            time.sleep(1)
            w = r.worker("w2")
        elif name == "coordkill":
            time.sleep(3)
            os.killpg(c.pid, signal.SIGKILL)
            c.wait()
            time.sleep(2)
            c = r.coordinator("coord2")
        elif crash:
            if c.wait(timeout=120) != 9:
                raise RuntimeError(f"{name}: the coordinator did not stop at its crash point")
            time.sleep(1)
            c = r.coordinator("coord2")
        elif name == "drain":
            time.sleep(3)
            os.killpg(w.pid, signal.SIGTERM)       # the supervisor drains; solvers get SIGUSR1
            w.wait(timeout=60)
            w = r.worker("w2")
        wait_all([c, w], 400)
        from coord.backend import open_backend
        units = open_backend(r.backend).all_units(r.run_id)
        r.stats = {"units": len(units), "retried": sum(u["attempt"] > 1 for u in units),
                   "returned": sum(u.get("outcome") == "returned" for u in units),
                   "resumed": sum(bool(u.get("resumed_from_ckpt")) for u in units)}
        r.public = public_problems(r, private=name == "noub")
        if name == "longuid":
            lens = [len(u["uid"]) for u in units]
            dead = sum(u.get("status") == "dead" for u in units)
            if not lens or max(lens) < 256 or dead:
                r.public = r.public + [f"uids up to {max(lens or [0])} characters, {dead} unit(s) dead"]
        if name == "capped":
            log = open(os.path.join(r.tmp, "coord.log")).read()
            if "(capped)" not in log:
                r.public = r.public + ["no merge round was capped at --merge-budget 0.001"]
        if dying is not None:
            tmpdirs, wd = dying
            bad = [d for d in tmpdirs if not d.startswith(wd + os.sep) or os.path.exists(d)]
            files = [os.path.join(dp, f) for dp, _, fs in os.walk(wd) for f in fs if f.startswith("qap-sb-")]
            if len(tmpdirs) < 2 or bad or files:
                r.public = r.public + [f"solverkill: {len(tmpdirs)} solvers killed; TMPDIRs outside the attempt's "
                                       f"directory or left: {bad[:1]}; files left: {files[:1]}"]
        if name == "viscap" and r.stats["retried"]:
            r.public = r.public + [f"{r.stats['retried']} unit(s) taken over by another attempt with no worker lost"]
        # a worker removes each unit attempt's directory once it is over (a
        # SIGKILLed worker cannot: kill9's and kill9ckpt's first)
        import glob
        sigkilled = {"w1"} if name in ("kill9", "kill9ckpt") else set()
        left = [d for d in glob.glob(os.path.join(r.tmp, "w*", "slot*", "*"))
                if os.path.basename(os.path.dirname(os.path.dirname(d))) not in sigkilled]
        if left:
            r.public = r.public + [f"{len(left)} unit directories left on a worker's disk, e.g. {left[0]}"]
        # the coordinator deletes a merged unit's state files once its totals are saved, and
        # the parent states once the run is over (coord/warm.py)
        if r.backend.startswith("local:"):
            store_dir = os.path.join(r.backend[len("local:"):], "store", "runs", r.run_id)
            states = glob.glob(os.path.join(store_dir, "units", "**", "*.state"), recursive=True)
            parents = glob.glob(os.path.join(store_dir, "warm", "*"))
            if states or parents:
                r.public = r.public + [f"{len(states)} unit state files and {len(parents)} parent states left in the store"]
        if name in ("rootcache", "sbkill"):
            ok = True            # against its own serial run (nug18, its own params): in r.public
        elif name == "fixes":
            # a -F run's live tree: the -F node is the root, every traced node under it
            import json
            from coord.backend import open_backend
            meta = json.loads(open_backend(r.backend).get_bytes(f"public/runs/{r.run_id}/tree/meta.json") or b"{}")
            want = totals(r.results())[0]
            if not meta or want is None or meta.get("nodes") != want[0] or meta.get("orphans") or \
                    meta.get("rootFixes") != FIXES[1] or meta.get("maxDepth", 0) <= 1:
                r.public = r.public + [f"the -F run's tree: {({k: meta.get(k) for k in ('nodes', 'orphans', 'rootFixes', 'maxDepth')})}, "
                                       f"nodes {want and want[0]}"]
            # and its whole trace (qapctl nodes, what collect.sh keeps): a line per node,
            # though its frontier pass bounded no node and left no frontier/nodes.txt
            whole = os.path.join(r.tmp, "nodes.txt")
            rc = subprocess.run([sys.executable, "-m", "coord.qapctl", "nodes", r.run_id, "--backend", r.backend,
                                 "--out", whole], cwd=ROOT, capture_output=True, text=True).returncode
            lines = sum(1 for _ in open(whole)) if os.path.exists(whole) else None
            if rc != 0 or want is None or lines != want[0]:
                r.public = r.public + [f"the -F run's qapctl nodes: exit {rc}, {lines} lines, nodes {want and want[0]}"]
        if name == "normal" and not r.public:
            # a later publish of the finished run (qapctl publish, a backfill)
            # keeps its wall time and its history
            import json
            b = open_backend(r.backend)
            key = f"public/runs/{r.run_id}/"
            before = json.loads(b.get_bytes(key + "status.json")), json.loads(b.get_bytes(key + "history.json"))
            time.sleep(2)
            r.ctl("publish", r.run_id, "--backend", r.backend, log=os.path.join(r.tmp, "publish.log"))
            r.ctl("publish", r.run_id, "--backend", r.backend, log=os.path.join(r.tmp, "publish2.log"))
            after = json.loads(b.get_bytes(key + "status.json")), json.loads(b.get_bytes(key + "history.json"))
            entry = [e for e in json.loads(b.get_bytes("public/runs/index.json"))["runs"] if e["run"] == r.run_id]
            if (after[0]["wall_s"], after[0]["busy_fraction"]) != (before[0]["wall_s"], before[0]["busy_fraction"]) or \
                    [h["wall_s"] for h in after[1]] != [h["wall_s"] for h in before[1]] or \
                    entry[0]["wall_s"] != before[0]["wall_s"]:
                r.public = [f"a re-publish changed the wall time: {before[0]['wall_s']} s, then {after[0]['wall_s']} s, "
                            f"history {len(before[1])} then {len(after[1])} samples"]
        return totals(r.results()), r
    finally:
        r.cleanup()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", default="nug17")
    ap.add_argument("--opt", type=float, default=1732)
    ap.add_argument("--only", default="normal,kill9,kill9ckpt,coordkill,crash_marked,crash_applied,crash_saving,"
                                      "drain,solverkill,viscap,longuid,revive,noub,fixes,capped,scale,aws,awsscale,tworuns,awstworuns,stopped,"
                                      "rootcache")
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args()
    ref = serial(a.instance, int(a.opt))
    print(f"serial: nodes {ref[0]}, fw {ref[1]}")
    base = tempfile.mkdtemp(prefix="coordtest-backends-")
    server = None
    endpoint = None
    bad = 0
    for name in a.only.split(","):
        if name in ("aws", "awstworuns", "awsscale") and server is None:
            try:
                import importlib
                subprocess.run([a.python, "-c", "import boto3, moto"], check=True)
                s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
                env = dict(os.environ)
                server = subprocess.Popen([a.python, "-c", f"from moto.server import ThreadedMotoServer; "
                                          f"s = ThreadedMotoServer(ip_address='127.0.0.1', port={port}); s.start(); "
                                          f"import time; time.sleep(3600)"], env=env,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                endpoint = f"http://127.0.0.1:{port}"
                time.sleep(2)
                for k, v in (("AWS_ACCESS_KEY_ID", "test"), ("AWS_SECRET_ACCESS_KEY", "test"),
                             ("NO_PROXY", "127.0.0.1,localhost"), ("no_proxy", "127.0.0.1,localhost")):
                    os.environ[k] = v
                os.environ.pop("AWS_CA_BUNDLE", None)
            except Exception as e:
                print(f"aws: skipped ({e})")
                continue
        t0 = time.time()
        got, r = scenario(name, a.python, base, a.instance, a.opt, endpoint)
        if name in ("rootcache", "sbkill"):
            ok = True            # against its own serial run (nug18, its own params): in r.public
        elif name == "fixes":
            # the subtree under FIXES against the serial run with the same -F
            # (the bound is the incumbent passed with -u: the subtree may not hold the optimum)
            sub = serial(a.instance, int(a.opt), FIXES)
            ok = got[0] == sub[0] and got[1] == sub[1]
        elif name != "rootcache":
            ok = got[2] == a.opt if name == "noub" else (got[0] == ref[0] and got[1] == ref[1] and got[2] == a.opt)
        public = getattr(r, "public", [])
        # the readout the coordinator writes at the end (coord/readout.py)
        try:
            from coord.backend import open_backend
            ro = (open_backend(r.backend).get_bytes(f"runs/{r.run_id}/readout.md") or b"").decode()
            if "**COMPLETE**: solved" not in ro:
                public = public + [f"readout.md: {ro.splitlines()[2] if len(ro.splitlines()) > 2 else 'missing'}"]
        except Exception as e:
            public = public + [f"readout.md: {e!r}"]
        ok = ok and not public
        bad += not ok
        print(f"{name:10s} {'ok ' if ok else 'BAD'} nodes {got[0]} fw {got[1]} best {got[2]}  ({time.time() - t0:.0f} s)"
              + f"  units {r.stats['units']}, retried {r.stats['retried']} ({r.stats['resumed']} from a checkpoint), "
              f"returned {r.stats['returned']}"
              + (f"  public status: {'; '.join(public)}" if public else "")
              + ("" if ok else f"  logs in {r.tmp}"))
    if server:
        server.kill()
    shutil.rmtree(base, ignore_errors=True)
    print("all coordinator scenarios passed" if not bad else f"{bad} scenario(s) failed")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
