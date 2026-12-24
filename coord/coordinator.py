"""The coordinator (docs/distributed/plan.md 2.3-2.5, 4.1, 4.4, 5.3): one
process per run, holding no state that is not in the ledger or the store, so
it can be killed and restarted at any time.

Each tick:
  1. merge finished units exactly once, in merge-sequence order, the returned
     ones first and for at most merge_budget_s seconds (the rest wait for the
     next tick, so steps 2-5 keep their cadence however many wait): a unit is
     first marked merged with the next sequence number (a conditional update),
     then its result is added to the run totals and the open nodes it
     returned are split into new units (ids derived from the parent's, so
     re-creating them after a crash is idempotent); the totals are saved with
     the last sequence they include, and a restart replays every unit merged
     after it;
  2. re-queue failed units (up to max_attempts), re-send units whose message
     may be lost;
  3. verify and publish a better incumbent found by a unit (the objective
     recomputed from the original data, the permutation checked);
  4. when units are waiting for nothing to do (idle slots, empty queue), ask
     the longest-running unit to return its open nodes (control.json, read by
     the worker's heartbeat, which sends the solver SIGUSR1), the
     equivalent of parallel.py's steal, but without a global barrier;
  5. write status.json; every publish_every seconds the public status
     (publish.py); when no unit is pending, the final report.
"""
import collections
import json
import os
import tempfile
import time
from contextlib import closing

from .common import (LANES, SOLVER, State, expected_units, fmt_secs, new_unit, plan_split, read_instance,
                     require_initialized, run_key, solver_problem_id, solver_tables, unit_key,
                     verify_incumbent, write_unit_state)
from . import warm
from .backend import check_queue_name
from .guide import build_guide, format_guide, guide_active, node_matches_guide
from .publish import Publisher

PENDING = ("queued", "leased", "done", "returned", "failed")
# every status a unit can have but merged (counted by the coordinator's own units_merged)
UNMERGED = PENDING + ("dead", "cancelled")


class Coordinator:
    def __init__(self, backend, run_id, log=print, replay=True):
        self.b = backend
        self.run_id = run_id
        self.log = log
        self.replay = replay   # False: the saved totals as they are (qapctl stop: no unit files fetched)
        self.run = self.b.get_run(run_id)
        if self.run is None:
            raise SystemExit(f"no run {run_id}")
        self.cfg = self.run["config"]
        self.tmp = tempfile.mkdtemp(prefix=f"qapcoord-{run_id}-")
        inst_text = self.b.get_bytes(run_key(run_id, "instance.dat")).decode()
        self.inst = read_instance(inst_text)
        self.spent = []   # units merged since the totals were last saved: their state files go after the save
        self._threads = None   # the store's round trips side by side (_pool), made at first use
        self._load_totals()
        self.last_status = 0
        self.last_merge = None     # the last tick's merge round: {"s", "units", "capped"}
        self.last_tick_s = None    # the last tick's whole wall time
        self.last_tick_parts = {}  # and by part: merge, repair, counts, status, cleanup, publish
        self.last_warm_gc = time.time()
        self.t0 = self.run.get("started_at") or time.time()
        self.up_since = time.time()   # this coordinator's own start: a later one in status.json is a restart
        self.publisher = Publisher(self)

    def _initialize(self):
        """Replay the first split. Unlike a returned unit, it has no merged parent to replay."""
        if self.cfg.get("kind") == "dives":
            from .dives import queue_dives
            key = run_key(self.run_id, "initial.json")
            data = self.b.get_bytes(key)
            if not data:
                raise SystemExit(f"run {self.run_id}: missing initial dives plan, cannot continue")
            n = queue_dives(self.b, self.run_id, json.loads(data))
        else:
            key = run_key(self.run_id, "initial.state")
            path = self._path("initial.state")
            if not self.b.get_file(key, path):
                raise SystemExit(f"run {self.run_id}: missing initial frontier, cannot continue")
            frontier = State(path)
            frontier.bind_problem(self.totals.problem)
            n = self._make_units(frontier.nodes, parent=None)

        # Publish readiness last. An operator may have stopped the run during a long split.
        run = self.b.update_run(self.run_id, {"status": "running", "initial_units": n},
                                expect={"status": "initializing"})
        if run is None:
            raise SystemExit(f"run {self.run_id} changed during initialization")
        self.run = run
        try:
            self.b.delete(key)
        except Exception:
            pass  # an unused copy of the initial frontier is harmless

    def _check_legacy_split(self):
        """Before the initialization record, only the split plan and its ledger rows survive."""
        data = self.b.get_bytes(unit_key(self.run_id, "root", "split.json"))
        if data is None:
            raise SystemExit(f"run {self.run_id}: missing initial split plan, cannot verify this frontier")
        sizes = json.loads(data)["sizes"]
        self._check_root_rows(sizes)
        self.run = self.b.update_run(self.run_id, {"initial_units": len(sizes)})

    def _check_root_rows(self, sizes, allow_missing=False):
        """Only an interrupted split with a saved frontier can replace missing rows."""
        for k, size in enumerate(sizes):
            u = self.b.get_unit(self.run_id, f"u{k}")
            if u is None and allow_missing:
                continue
            if not u or u["nodes"] != size or u.get("parent") is not None:
                raise SystemExit(f"run {self.run_id}: incomplete initial split at u{k}, start a new run")

    def _path(self, name):
        return os.path.join(self.tmp, name)

    def _pool(self):
        """threads for the store's round trips (cfg merge_threads, 16): a split's units and the merges' prefetched
        outputs. Each thread mostly waits on a request in flight; the S3, SQS and DynamoDB clients keep as many
        connections (coord/backend.py)."""
        if self._threads is None:
            from concurrent.futures import ThreadPoolExecutor
            self._threads = ThreadPoolExecutor(max(1, int(self.cfg.get("merge_threads", 16))),
                                               thread_name_prefix="coord")
        return self._threads

    # ------------------------------------------------------------ totals
    def _load_totals(self):
        # totals.json names the totals file that matches its last_seq (written
        # last, in one put, so the pair is always consistent; runs created
        # before Nov 5 have no totals_key and use totals.state)
        meta = json.loads(self.b.get_bytes(run_key(self.run_id, "totals.json")) or b"{}")
        self.totals_key = meta.get("totals_key", run_key(self.run_id, "totals.state"))
        p = self._path("totals.state")
        if not self.b.get_file(self.totals_key, p):
            raise SystemExit(f"run has no {self.totals_key}")
        self.totals = State(p)
        # the header new units are written with; before the replay, which may
        # create units (a restart once crashed here and left the workers idle)
        self.template = State(p)
        self.template.zero_stats()
        self.last_seq = meta.get("last_seq", 0)
        self.busy_wall = meta.get("busy_wall", 0.0)
        self.units_merged = meta.get("units_merged", 0)
        self.dirty = False
        if self.replay and self.run["status"] == "initializing":
            self._initialize()
        if self.replay and self.run["status"] in ("running", "paused"):
            require_initialized(self.run)
            if "initial_units" not in self.run and self.cfg.get("kind") != "dives":
                self._check_legacy_split()
        # A status index can briefly show an empty queue on AWS. Count planned units in
        # the same checkpoint as the merge count, including splits reapplied on restart.
        self.units_expected = expected_units(self.run, meta)
        # replay units merged after the saved totals (a crash between marking a
        # unit merged and saving the totals): their stats are not in the file
        replay = self.b.units_merged_after(self.run_id, self.last_seq) if self.replay else []
        with closing(self._prefetching(sorted(replay, key=lambda d: d["merged_seq"]))) as ahead:
            for u, out in ahead:
                self.log(f"coordinator: replaying unit {u['uid']} (merge {u['merged_seq']})")
                self._apply(u, out)

    def _save_totals(self):
        """the totals go to a new file named by the last merge they include, then
        totals.json points at it: one put switches both, so a coordinator killed
        in between restarts from the old pair and replays the merges after it
        (two separate puts once let a kill double-count three units)"""
        if not self.dirty:
            return
        p = self._path("totals.state.out")
        self.totals.write(p, [])
        key = run_key(self.run_id, f"totals-{self.last_seq}.state")
        self.b.put_file(key, p)
        self._crash_point("saving")
        self.b.put_bytes(run_key(self.run_id, "totals.json"), json.dumps(
            {"last_seq": self.last_seq, "totals_key": key, "busy_wall": self.busy_wall,
             "units_merged": self.units_merged, "units_expected": self.units_expected}).encode())
        if self.totals_key != key:
            try:
                self.b.delete(self.totals_key)
            except Exception:
                pass                      # an orphan file is harmless
            self.totals_key = key
        self.dirty = False
        self._drop_spent()

    def _drop_spent(self):
        """a merged unit's state files (its input, checkpoint and output) are
        in the saved totals and its open nodes in the units made from them:
        delete them (cfg keep_unit_states keeps them). Results, solver logs and
        node traces stay."""
        spent, self.spent = self.spent, []
        if self.run.get("retain_states") or self.cfg.get("keep_unit_states"):
            return
        keys = [key for u in spent
                for key in (u.get("in_key"), unit_key(self.run_id, u["uid"], "ckpt.state"),
                            unit_key(self.run_id, u["uid"], "ckpt.nodes.txt"),
                            unit_key(self.run_id, u["uid"], f"a{u['attempt']}", "out.state")) if key]
        # 1,000 keys a request (S3's DeleteObjects; a key missing is no error): one delete a key was 4 round
        # trips a merged unit, about 95 ms, 70% of a done unit's merge on tai60b-261205 and tho40-261210
        # (docs/coordinator_throughput.md, Dec 15)
        try:
            self.b.delete_many(keys)
        except Exception:
            pass                          # left for purge-states

    def _warm_gc(self, force=False):
        """every warm_gc_every seconds (default 600): the parent states nothing can need go"""
        if self.run.get("retain_states"):
            return  # the retained inputs of merged units can still name these parents
        every = self.cfg.get("warm_gc_every", 600)
        if not force and time.time() - self.last_warm_gc < every:
            return
        self.last_warm_gc = time.time()
        # the units not yet merged, each status on the status index: gc skips merged units, and reading every
        # unit of the run took a median 30 s (up to 265 s) every 10 minutes on wil50-261126 (123,000 units)
        units = [u for s in UNMERGED for u in self.b.units_by_status(self.run_id, s)]
        kept, deleted, failed = warm.gc(self.b, self.run_id, units)
        if deleted or failed:
            self.log(f"coordinator: parent states: {deleted} deleted, {kept} kept"
                     + (f", {len(failed)} not deleted, for the next cleanup (first {failed[0][0]}: {failed[0][1]})"
                        if failed else ""))

    def _crash_point(self, where):
        """tests only (tests/coord_test.py, crash_*): QAP_COORD_CRASH=WHERE:N exits
        the coordinator at once the Nth time it reaches WHERE: marked (a unit
        marked merged, nothing applied), applied (applied, totals not saved),
        saving (the totals file written, totals.json not)"""
        spec = os.environ.get("QAP_COORD_CRASH")
        if not spec or spec.split(":")[0] != where:
            return
        self._crash_hits = getattr(self, "_crash_hits", 0) + 1
        if self._crash_hits >= int(spec.split(":")[1]):
            self.log(f"coordinator: QAP_COORD_CRASH at {where}")
            os._exit(9)

    # ------------------------------------------------------------ merging
    def merge_ready(self, budget=None):
        """merge the finished units, the returned ones first: their open nodes are the queue's next work,
        while a done unit only adds to the totals. For at most budget seconds (cfg merge_budget_s, 60 by
        default; 0: no limit); the units left wait for the next tick, so the status, the lease repair and
        the public status keep their cadence however many units wait (wil50-261126, Nov 30: rounds of
        2,000 units ran three hours and published nothing, done units first while the queue ran down)."""
        budget = self.cfg.get("merge_budget_s", 60) if budget is None else budget
        t0 = time.time()
        n, capped, left = 0, False, 0
        # where a round's time goes (docs/coordinator_throughput.md, "profile a merge"): marking units merged,
        # fetching their output, adding it to the totals, writing the units made from their open nodes, saving
        self.prof = {"mark": 0.0, "fetch": 0.0, "apply": 0.0, "new_units": 0.0, "save": 0.0}
        for status in ("returned", "done"):
            units = self.b.units_by_status(self.run_id, status)
            with closing(self._prefetching(units)) as ahead:
                for i, (u, out) in enumerate(ahead):
                    # one unit at least a round, whatever reading the lists cost: progress every tick
                    if budget and n and time.time() - t0 >= budget:
                        capped, left = True, left + len(units) - i
                        break
                    tm = time.time()
                    seq = self.b.next_seq(self.run_id)
                    doc = self.b.update_unit(self.run_id, u["uid"], {"status": "merged", "outcome": status,
                                                                      "merged_seq": seq},
                                             expect={"status": status, "attempt": u["attempt"]})
                    self.prof["mark"] += time.time() - tm
                    if doc is None:
                        continue           # changed under us; next tick (its prefetched output is dropped)
                    self._crash_point("marked")
                    self._apply(doc, out)
                    self._crash_point("applied")
                    n += 1
            if capped and status == "returned":
                left += self.b.count_status(self.run_id, "done")
                break
        if n:
            ts = time.time()
            self._save_totals()
            self.prof["save"] = time.time() - ts
        self.last_merge = {"s": time.time() - t0, "units": n, "capped": capped,
                           "parts": {k: round(v, 2) for k, v in self.prof.items()}}
        if capped:
            self.log(f"coordinator: merge round capped at {budget:g} s: {n} units merged in {time.time() - t0:.1f} s, "
                     f"{left} left for the next tick")
        return n

    def counts(self):
        """the run's units by status: each status but merged counted on the status index, merged as
        the totals count them. count_by_status reads every unit of the run (wil50-261126: 100,000 and
        more, seconds a read and the query DynamoDB once failed on), which a tick must not."""
        out = {}
        for s in UNMERGED:
            k = self.b.count_status(self.run_id, s)
            if k:
                out[s] = k
        out["merged"] = self.units_merged
        return out

    def _out_key(self, u):
        return unit_key(self.run_id, u["uid"], f"a{u['attempt']}", "out.state")

    def _prefetching(self, units):
        """(unit, the read of its out.state under way) for each unit in order, the reads running up to
        cfg merge_prefetch (32) units ahead of the merges: one after another, a merge waited 26 ms a unit on its
        output's read (docs/coordinator_throughput.md, Dec 15). An attempt's output never changes once the
        worker has recorded it (outputs go to the store before the ledger), so the read made ahead is the one the
        merge would make; a unit whose mark fails drops it. A dives run reads no output."""
        if self.cfg.get("kind") == "dives":
            for u in units:
                yield u, None
            return
        ahead, pool = max(1, int(self.cfg.get("merge_prefetch", 32))), self._pool()
        queue, rest = collections.deque(), iter(units)
        try:
            while True:
                while len(queue) < ahead:
                    u = next(rest, None)
                    if u is None:
                        break
                    queue.append((u, pool.submit(self.b.get_bytes, self._out_key(u))))
                if not queue:
                    return
                yield queue.popleft()
        finally:
            for _, f in queue:            # a round cut short by its budget: the reads not started are dropped
                f.cancel()

    def _apply(self, u, out=None):
        """add a merged unit's result to the totals and queue its open nodes (out: the read of its out.state,
        made ahead by _prefetching)"""
        if self.cfg.get("kind") == "dives":
            # a dives unit (coord/dives.py) adds no nodes and returns none; its state file is the
            # source run's, which must keep it (never in self.spent); `qapctl estimate` reads its dives
            self.busy_wall += u.get("wall", 0.0)
            self.units_merged += 1
            self.last_seq = max(self.last_seq, u["merged_seq"])
            self.dirty = True
            return
        prof = getattr(self, "prof", None) or {}
        t0 = time.time()
        p = self._path("out.state")
        key = self._out_key(u)
        data = None
        if out is not None:
            try:
                data = out.result()
            except Exception:
                data = None               # read again below, as without the read ahead
        if data is None:
            data = self.b.get_bytes(key)
        if data is None:
            raise RuntimeError(f"unit {u['uid']} merged without {key}")
        with open(p, "wb") as f:
            f.write(data)
        t1 = time.time()
        st = warm.rebase(State(p), self.tmp)
        level = self.cfg.get("sample", {}).get("level")
        if not level and st.nodes and u.get("outcome") != "returned":
            raise ValueError(f"completed unit {u['uid']} still has open nodes")
        self.totals.add_stats(st)
        self.busy_wall += u.get("wall", 0.0)
        self.units_merged += 1
        if not level:
            self._candidate(st, u["uid"])
        t2 = time.time()
        # Surveys hold the cutoff fixed. Row comparisons draw once, tail
        # surveys draw again at each branching node down to the leaves.
        pending = st.nodes
        if level and pending:
            from .row_sample import followups
            survey = self.cfg["sample"]
            depth = u["depth_min"]
            if survey.get("tail"):
                sizes = survey["tail"]
                # sizes[0] was used at init for the source's existing children.
                count = sizes[min(depth - level + 1, len(sizes) - 1)]
                pending = followups(st, dict(survey, level=depth, follow=count))
            else:
                pending = followups(st, survey) if survey.get("follow") and depth == level else []
        if pending:
            made = self._make_units(pending, parent=u["uid"])
            if self.units_expected is not None:
                self.units_expected += made
        if prof:
            prof["fetch"] += t1 - t0
            prof["apply"] += t2 - t1
            prof["new_units"] += time.time() - t2
        self.last_seq = max(self.last_seq, u["merged_seq"])
        self.spent.append(u)
        self.dirty = True

    def _make_units(self, nodes, parent):
        """split nodes into units parent.0, parent.1, ... The split is recorded
        first (split.json) and reused on a replay, and an existing unit is
        never rewritten, so a restart re-creates exactly the same units."""
        plan_key = unit_key(self.run_id, parent or "root", "split.json")
        plan = self.b.get_bytes(plan_key)
        if plan is not None:
            pdoc = json.loads(plan)
            sizes, prio_k = pdoc["sizes"], pdoc.get("prio")
            if sum(sizes) != len(nodes) or any(size <= 0 for size in sizes):
                raise ValueError(f"invalid split of {parent or 'root'} for {len(nodes)} nodes")
            if parent is None:
                self._check_root_rows(sizes, allow_missing=True)
        else:
            # the queued units alone, counted on the status index: count_by_status here read every unit of the
            # run at each returned unit's merge, which on wil50-261126 (90,000 units) was most of a merge's 4.7 s
            queued = self.b.count_status(self.run_id, "queued")
            prio_idx = None
            if guide_active(self.run):
                guide, n = self.run["guide"], self.inst[0]
                for i, node in enumerate(nodes):
                    if node_matches_guide(node, guide, n):
                        prio_idx = i
                        break
            if self.cfg.get("sample", {}).get("level"):
                sizes, prio_k = [1] * len(nodes), None
                pdoc = {"sizes": sizes}
            elif prio_idx is not None:
                # keep contiguous slices so siblings stay together and split.json replays identically
                sizes = [len(c) for c in plan_split(nodes[:prio_idx], self.totals, self.cfg, queued)]
                prio_k = len(sizes)
                sizes.append(1)
                sizes += [len(c) for c in plan_split(nodes[prio_idx + 1:], self.totals, self.cfg, queued + len(sizes))]
                pdoc = {"sizes": sizes, "prio": prio_k}
            else:
                sizes, prio_k = [len(c) for c in plan_split(nodes, self.totals, self.cfg, queued)], None
                pdoc = {"sizes": sizes}
            self.b.put_bytes(plan_key, json.dumps(pdoc).encode())
        assert sum(sizes) == len(nodes), (parent, sizes, len(nodes))
        # split.json is written before any of its units, so a split read back as new has none yet; a replay's may
        fresh = plan is None
        # tests only (tests/coord_test.py, longuid): QAP_TEST_UID_PAD=N gives the first units
        # N generations' worth of uid at once, as a run 40-odd hours old has
        pad = "".join(".0" for _ in range(int(os.environ.get("QAP_TEST_UID_PAD", "0") or 0)))
        children, pos = [], 0
        for k, size in enumerate(sizes):
            children.append((k, f"{parent}.{k}" if parent else f"u{k}{pad}", nodes[pos:pos + size]))
            pos += size
        self.template.obj, self.template.perm, self.template.found = \
            self.totals.obj, self.totals.perm, self.totals.found

        def create(child):
            """a unit's state file, then its ledger row (a worker can only find it after that), unless it exists"""
            k, uid, chunk = child
            have = None if fresh else self.b.get_unit(self.run_id, uid)
            if have is None:
                doc = new_unit(self.run_id, uid, parent, chunk, self.cfg, lane="prio" if k == prio_k else None)
                doc["warm"] = warm.node_refs(chunk)   # the parent states it starts from (coord/warm.py)
                path = self._path(f"in-{k}.state")   # beside the read states: their warm references stay "@warm/..."
                write_unit_state(self.template, chunk, path)
                self.b.put_file(doc["in_key"], path)
                os.remove(path)
                # put_unit is conditional: a unit already there is never rewritten
                have = doc if self.b.put_unit(self.run_id, doc) else (self.b.get_unit(self.run_id, uid) or doc)
            return k, uid, have

        def send(item):
            _, uid, have = item
            if not have.get("sent_at"):
                self.b.send(self.run_id, have["lane"], {"run": self.run_id, "uid": uid})
                self.b.update_unit(self.run_id, uid, {"sent_at": time.time()})

        # each unit's calls in order, the units side by side: one after another they were 6 round trips a unit,
        # about 60 ms, and a returned unit split one node a unit in a run's tail took 2.7 to 3.4 s
        # (docs/coordinator_throughput.md, Dec 15). Every unit is made before any is sent, as before.
        created = list(self._pool().map(create, children))
        # send the priority unit first so an idle worker starts the guided dive immediately
        order = sorted(created, key=lambda x: (0 if x[0] == prio_k else 1, x[0]))
        if getattr(self.b, "ordered_queue", True):
            # a queue that keeps its order (the local backend's) gets them in this order, as it always has:
            # sent side by side, they reached it in any order and changed which units the workers ran first
            for item in order:
                send(item)
        else:
            if order and order[0][0] == prio_k:
                send(order.pop(0))
            list(self._pool().map(send, order))
        return len(sizes)

    # ------------------------------------------------------------ incumbent
    def _candidate(self, st, uid):
        inc = self.run.get("incumbent", {})
        if st.obj >= inc.get("obj", float("inf")):
            return
        ok, msg = verify_incumbent(self.inst, st.obj, st.perm)
        if not ok:
            self.log(f"coordinator: unit {uid} reports {st.obj} but {msg}; not published")
            return
        new = {"version": inc.get("version", 0) + 1, "obj": st.obj, "perm": [int(x) for x in st.perm],
               "found_by": uid, "found_at": time.time()}
        self.b.put_bytes(run_key(self.run_id, "incumbent.json"), json.dumps(new).encode())
        self.run = self.b.update_run(self.run_id, {"incumbent": new})
        self.totals.obj, self.totals.perm, self.totals.found = st.obj, st.perm, st.found
        self.log(f"New objective value: {st.obj:.17g} (unit {uid}, verified, version {new['version']})")

    # ------------------------------------------------------------ repair
    def repair(self):
        now = time.time()
        for u in self.b.units_by_status(self.run_id, "failed"):
            if u["attempt"] < self.cfg["max_attempts"]:
                if self.b.update_unit(self.run_id, u["uid"], {"status": "queued", "sent_at": now},
                                      expect={"status": "failed", "attempt": u["attempt"]}):
                    self.b.send(self.run_id, u["lane"], {"run": self.run_id, "uid": u["uid"]})
                    self.log(f"coordinator: unit {u['uid']} failed (rc {u.get('rc')}), re-queued")
            else:
                self.b.update_unit(self.run_id, u["uid"], {"status": "dead"}, expect={"status": "failed"})
                self.log(f"coordinator: unit {u['uid']} failed {u['attempt']} times; marked dead")
        lease = self.cfg["lease_s"]
        for u in self.b.units_by_status(self.run_id, "queued"):
            if not u.get("sent_at"):        # created, crash before the send
                self.b.send(self.run_id, u["lane"], {"run": self.run_id, "uid": u["uid"]})
                self.b.update_unit(self.run_id, u["uid"], {"sent_at": now}, expect={"status": "queued"})
        for u in self.b.units_by_status(self.run_id, "leased"):
            # a lease that ran out long ago: its message should have come back;
            # send another in case it was lost (duplicates are harmless)
            if u.get("lease_until", now) < now - 2 * lease and u.get("resent_for") != u["attempt"]:
                self.b.send(self.run_id, u["lane"], {"run": self.run_id, "uid": u["uid"]})
                self.b.update_unit(self.run_id, u["uid"], {"resent_for": u["attempt"]},
                                   expect={"status": "leased", "attempt": u["attempt"]})
                self.log(f"coordinator: unit {u['uid']} lease expired at attempt {u['attempt']}; re-sent")

    # ------------------------------------------------------------ load balancing
    def balance(self, counts):
        """steal: idle slots and an empty queue -> ask the longest-running
        unit(s) to return their open nodes"""
        if self.run.get("status") == "paused":
            for u in self.b.units_by_status(self.run_id, "leased"):
                self._ask_return(u)
            return
        if self.last_merge and self.last_merge["capped"]:
            # the merge round ran out of time: finished units wait, the returned ones first, whose open nodes
            # are the queue's next work, and a steal now would only add to what waits (stealing must never
            # outrun merging: early returns can come at up to slots per steal_after)
            return
        leased = self.b.units_by_status(self.run_id, "leased")
        idle = self.cfg["slots"] - len(leased)
        queued = sum(self.b.depth(self.run_id, l) for l in LANES)
        if idle <= 0 or queued > 0:
            return
        asked = sum(1 for u in leased if u.get("return_requested"))
        now = time.time()
        cand = sorted((u for u in leased if not u.get("return_requested")
                       and now - u.get("leased_at", now) >= self.cfg["steal_after"]),
                      key=lambda u: u.get("leased_at", now))
        for u in cand[:max(0, idle - asked)]:
            self._ask_return(u)

    def requeue_leased(self):
        """after a crash of every worker (a machine restart): give their units
        back at once instead of waiting for the leases to run out"""
        n = 0
        for u in self.b.units_by_status(self.run_id, "leased"):
            if self.b.update_unit(self.run_id, u["uid"], {"status": "queued", "worker": None, "sent_at": time.time()},
                                  expect={"status": "leased", "attempt": u["attempt"]}):
                self.b.send(self.run_id, u["lane"], {"run": self.run_id, "uid": u["uid"]})
                n += 1
        self.log(f"coordinator: {n} leased units re-queued")
        return n

    def _ask_return(self, u):
        if u.get("return_requested") == u["attempt"]:
            return
        self.b.put_bytes(unit_key(self.run_id, u["uid"], "control.json"),
                         json.dumps({"return_now": True, "attempt": u["attempt"]}).encode())
        self.b.update_unit(self.run_id, u["uid"], {"return_requested": u["attempt"]},
                           expect={"status": "leased", "attempt": u["attempt"]})

    # ------------------------------------------------------------ status
    def status(self, counts, force=False):
        now = time.time()
        if not force and now - self.last_status < self.cfg.get("status_every", 30):
            return
        self.last_status = now
        t = self.totals
        dc = t.arrays.get("dnn_counts", [0, 0])
        wall = now - self.t0
        lanes = LANES if self.run.get("guide") else ("large", "small")
        doc = {"run": self.run_id, "status": self.run.get("status"), "updated": now, "wall_s": wall,
               "units": counts, "queue": {l: self.b.depth(self.run_id, l) for l in lanes},
               "nodes": t.counters[0], "fathomed": t.counters[1], "dnn_nodes": dc[0], "dnn_fathomed": dc[1],
               "cpu_s": t.times[0], "busy_wall_s": self.busy_wall, "units_merged": self.units_merged,
               "busy_fraction_merged": self.busy_wall / (self.cfg["slots"] * wall) if wall > 0 else 0,
               "incumbent": self.run.get("incumbent", {}).get("obj"), "coordinator": self.pace(counts)}
        if self.run.get("retain_states"):
            doc["retain_states"] = True
        self.b.put_bytes(run_key(self.run_id, "status.json"), json.dumps(doc, indent=1).encode())
        m = self.last_merge
        parts = lambda d: ", ".join(f"{k} {v:.1f}" for k, v in d.items() if v >= 0.05)
        self.log(f"coordinator: {fmt_secs(wall)} units {counts} nodes {t.counters[0]} "
                 f"(DNN {dc[0]}, fathomed {dc[1]}) CPU {t.times[0]:.0f} s"
                 + (f"; last merge round {m['units']} units in {m['s']:.1f} s" + (" (capped)" if m["capped"] else "")
                    + (f" ({parts(m['parts'])})" if parts(m.get("parts", {})) else "") if m else "")
                 + (f"; last tick {self.last_tick_s:.1f} s ({parts(self.last_tick_parts)})"
                    if self.last_tick_s is not None and parts(self.last_tick_parts) else ""))

    def pace(self, counts):
        """the coordinator's own pace: the finished units waiting to be merged, the last tick's merge
        round (units, seconds, whether merge_budget_s cut it short) and the last tick's whole wall"""
        m = self.last_merge
        return {"waiting": counts.get("done", 0) + counts.get("returned", 0),
                "merge_round_units": m["units"] if m else None, "merge_round_s": round(m["s"], 1) if m else None,
                "capped": bool(m and m["capped"]), "merge_budget_s": self.cfg.get("merge_budget_s", 60),
                "tick_s": round(self.last_tick_s, 1) if self.last_tick_s is not None else None,
                "merge_round_parts": m.get("parts") if m else None, "tick_parts": self.last_tick_parts or None}

    def _solver_tables(self, state_path):
        """the solver's per-level tables for the merged statistics (the
        solver reprints a state file with no open nodes); "" without a solver"""
        sol = self.run.get("solver", {})
        params = self._path(sol.get("params") or "params.par")
        inst = self._path(sol.get("instance") or "instance.dat")
        for key, path in ((run_key(self.run_id, "params.par"), params), (run_key(self.run_id, "instance.dat"), inst)):
            if not os.path.exists(path) and not self.b.get_file(key, path):
                return ""
        return solver_tables(SOLVER, params, state_path, inst, sol.get("flags", []))

    def report(self, state_path, wall):
        """the solver's RESULTS block for the merged statistics written at
        state_path: the head, the solver's own tables, the coordinator's line"""
        t = self.totals
        inc = self.run.get("incumbent", {})
        node, fathom, enum, fw = t.counters
        lines = ["  ---- RESULTS ----", "",
                 f"    Total Time: {t.times[0]:.6f} seconds ",
                 f"         Nodes: {node} / {fathom} / {enum}",
                 f"    root bound: {t.root_bound}",
                 f" fw iterations: {fw}"]
        dc = t.arrays.get("dnn_counts", [0, 0])
        if dc[0]:
            lines.append(f"     DNN bound: {dc[0]} nodes, {dc[1]} fathomed, {t.arrays['dnn_time'][0]:.2f} s")
        if sum(t.arrays.get("cut_n_level", [])):   # state version 7
            a = t.arrays
            lines.append(f"     cut phase: {sum(a['cut_n_level'])} nodes, {sum(a['cut_f_level'])} fathomed, "
                         f"{sum(a['cut_t_level']):.2f} s")
        if sum(t.arrays.get("sb_n_level", [])):   # state version 10
            a = t.arrays
            lines.append(f" strong branch: {sum(a['sb_n_level'])} nodes, {sum(a['sb_s_level'])} child solves, "
                         f"{sum(a['sb_i_level'])} iterations, {sum(a['sb_t_level']):.2f} s")
        tables = self._solver_tables(state_path)
        if tables:
            lines += [""] + tables.rstrip("\n").split("\n")
        busy = self.busy_wall / (self.cfg["slots"] * wall) if wall > 0 else 0
        lines += ["", f"coordinator: {self.cfg['slots']} slots, {self.units_merged} units, wall {wall:.2f} s, "
                      f"CPU {t.times[0]:.2f} s (x{t.times[0] / wall if wall else 0:.2f}), slots busy {100 * busy:.1f}%, "
                      f"best objective {inc.get('obj', t.obj):.17g}"]
        return "\n".join(lines)

    def write_partial(self, why):
        """results.txt's RESULTS block for a solve its operation left unfinished (paused for an estimate,
        stopped), from the merged statistics as they stand: runs/RUN/results_partial.txt, led by a PARTIAL
        line that says why. results.txt stays the finished solve's alone (readouts, collect's acceptance
        check and the site read it so). The wall is the last status's, the solve's own."""
        last = json.loads(self.b.get_bytes(run_key(self.run_id, "status.json")) or b"{}")
        wall = last.get("wall_s") or (time.time() - self.t0)
        t = self.totals
        inc = self.run.get("incumbent", {})
        if inc.get("perm"):
            t.obj, t.perm = inc["obj"], [str(x) for x in inc["perm"]]
        p = self._path("partial.state")
        t.write(p, [])
        counts = self.b.count_by_status(self.run_id)
        open_units = sum(v for k, v in counts.items() if k != "merged")
        text = (f"PARTIAL: {why}. {self.units_merged} units merged, {open_units} not "
                f"({', '.join(f'{k} {v}' for k, v in sorted(counts.items()) if k != 'merged') or 'none'}); "
                f"written {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}\n\n" + self.report(p, wall))
        self.b.put_bytes(run_key(self.run_id, "results_partial.txt"), (text + "\n").encode())
        self.log(f"coordinator: run {self.run_id}: results_partial.txt ({why})")
        return text

    def finish(self):
        require_initialized(self.run)
        if not self.replay or self.run["status"] not in ("running", "paused"):
            raise RuntimeError(f"run {self.run_id} is not ready to finish")
        if self.units_expected is not None and self.units_merged != self.units_expected:
            raise RuntimeError(f"run {self.run_id}: only {self.units_merged} of {self.units_expected} units merged")
        now = time.time()
        wall = now - self.t0
        t = self.totals
        inc = self.run.get("incumbent", {})
        if inc.get("perm"):
            t.obj, t.perm = inc["obj"], [str(x) for x in inc["perm"]]
        p = self._path("final.state")
        t.write(p, [])
        self.b.put_file(run_key(self.run_id, "final.state"), p)
        if self.cfg.get("kind") == "dives":
            from .dives import estimate_run, report as dives_report
            report = dives_report(estimate_run(self.b, self.run_id, log=lambda *_: None))
        else:
            report = self.report(p, wall)
            if self.cfg.get("sample", {}).get("tail"):
                report = "TAIL SURVEY ONLY. Unweighted sample totals. No optimality claim.\n" + report
            elif self.cfg.get("sample", {}).get("follow"):
                report = "LINE COMPARISON ONLY. Overlapping alternatives, sampled descendants.\n" + report
            elif self.cfg.get("sample", {}).get("level"):
                report = "SINGLE-LEVEL SAMPLE ONLY. Descendants were not solved.\n" + report
        self.b.put_bytes(run_key(self.run_id, "results.txt"), (report + "\n").encode())
        self.run = self.b.update_run(self.run_id, {"status": "finished", "finished_at": now, "wall_s": wall})
        try:
            drop_queues(self.b, self.run_id)   # its workers see it finished; nothing is sent to it again
        except Exception as e:
            self.log(f"coordinator: deleting the run's queues failed: {e!r}")
        if not self.run.get("retain_states"):
            for key in self.b.list(run_key(self.run_id, "warm") + "/"):
                try:
                    self.b.delete(key)
                except Exception:
                    pass
        # the last status.json says finished, with the final totals (a run
        # shorter than status_every would otherwise leave its first one)
        counts = self.b.count_by_status(self.run_id)
        self.status(counts, force=True)
        try:
            self.publisher.publish(counts, final=True)
        except Exception as e:
            self.log(f"coordinator: publishing the final status failed: {e!r}")
        # the readout (coord/readout.py), from the final status: this run's, or for a dives run its
        # source's, with the estimate
        from .readout import write_readout
        write_readout(self.b, self.run_id, log=self.log)
        self.log(report)
        return report

    # ------------------------------------------------------------ loop
    def tick(self):
        t0 = time.time()
        parts, t = {}, [t0]

        def lap(name):                  # the tick's time by part, for the status line (the last tick's)
            now = time.time()
            parts[name] = round(now - t[0], 2)
            t[0] = now
        self.run = self.b.get_run(self.run_id)
        if self.run.get("status") == "stopped":
            return self.counts()   # loop returns at its next look
        merged = self.merge_ready()
        lap("merge")
        self.repair()
        lap("repair")
        counts = self.counts()
        lap("counts")
        self.balance(counts)
        self.status(counts, force=merged > 0 and self.cfg.get("status_on_merge", False))
        lap("status")
        try:
            self._warm_gc()
        except Exception as e:          # the store must never stop a run
            self.log(f"coordinator: the parent-state cleanup failed: {e!r}")
        lap("cleanup")
        if self.publisher.due():
            try:
                self.publisher.publish(counts)
            except Exception as e:      # the public status must never stop a run
                self.log(f"coordinator: publishing the status failed: {e!r}")
        lap("publish")
        self.last_tick_s = time.time() - t0
        self.last_tick_parts = parts
        return counts

    def loop(self, poll=2.0, max_wall=None, check=None):
        """coordinate to the end (the results), or None: stopped, max_wall seconds passed, or check
        (called with the unit counts after every tick: the estimate-flow's decision point) said to stop"""
        if not self.run.get("started_at"):
            self.run = self.b.update_run(self.run_id, {"started_at": self.t0})
        if self.run.get("status") in ("running", "paused"):
            ensure_queues(self.b, self.run_id, log=self.log)
            self.run = self.b.get_run(self.run_id)
        while True:
            if self.run.get("status") == "stopped":
                self.log(f"coordinator: run {self.run_id} was stopped (qapctl stop)")
                return None
            if self.run.get("status") == "finished":
                return self.b.get_bytes(run_key(self.run_id, "results.txt")).decode()
            counts = self.tick()
            if counts.get("dead"):
                self._save_totals()
                raise SystemExit(f"coordinator: {counts['dead']} unit(s) dead; see the ledger")
            if not any(counts.get(s, 0) for s in UNMERGED) and (
                    self.units_expected is None or self.units_merged >= self.units_expected):
                self._save_totals()
                return self.finish()
            if max_wall and time.time() - self.t0 > max_wall:
                self._save_totals()
                return None
            if check is not None and check(counts):
                self._save_totals()
                return None
            time.sleep(poll)


def ensure_queues(b, run_id, log=print, resend=False):
    """the run's queues, created if missing (idempotent). A run from before per-run queues (its
    record has no "queues": its messages are in the old shared lanes, which no worker reads now),
    a run whose queues were deleted, or resend: each queued unit is sent again. A unit sent twice
    is harmless: the second copy finds it taken and is deleted (coord/worker.py, _lease)."""
    run = b.get_run(run_id)
    lanes = LANES if (run and run.get("guide")) else ("large", "small")
    b.create_queues(run_id, lanes=lanes)
    if run is None or (run.get("queues") == "run" and not resend):
        return 0
    n = 0
    for u in b.units_by_status(run_id, "queued"):
        b.send(run_id, u["lane"], {"run": run_id, "uid": u["uid"]})
        n += 1
    b.update_run(run_id, {"queues": "run"})
    if n:
        log(f"coordinator: run {run_id}: {n} queued units sent to its queues")
    return n


def drop_queues(b, run_id):
    """delete a run's queues (finished or stopped: nothing will run again); the record says so,
    so that a later ensure_queues sends its queued units again"""
    b.delete_queues(run_id)
    if b.get_run(run_id) is not None:
        b.update_run(run_id, {"queues": None})


def cache_key(key, name=""):
    """the root cache's prefix: under runs/, which every role may read and write, as .cache (a run
    name has no dot)"""
    return f"runs/.cache/frontier/{key}" + (f"/{name}" if name else "")


def frontier_key(solver, sdir, instance, params, flags, env, ub, depth, trace):
    """what a frontier pass's output depends on: the solver binary, the CPU (OpenBLAS picks its kernels
    by it, and the rounding with them), the data, the files the flags name (a symmetry file), the
    flags, the incumbent, the depth, the traces, and the solver's resolved settings under the params
    file and the environment (bnbdrv --print-settings: every setting but the run class, with where
    it came from)"""
    import hashlib
    import subprocess
    h = hashlib.sha256()

    def file(path):
        with open(path, "rb") as f:
            h.update(hashlib.sha256(f.read()).digest())
    file(solver)
    file(os.path.abspath(instance))
    # Include implicit SYM/<name>.sym as well as an explicit -s.
    h.update(solver_problem_id(solver, instance, flags).encode())
    for tok in flags:
        p = tok if os.path.isabs(tok) else os.path.join(sdir, tok)
        if os.path.isfile(p):
            file(p)
    cpu = ""
    try:
        with open("/proc/cpuinfo") as f:
            cpu = next((l.split(":", 1)[1].strip() for l in f if l.startswith("model name")), "")
    except OSError:
        pass
    r = subprocess.run([solver, "--print-settings", "-p", params] + flags, cwd=sdir, capture_output=True, text=True, env=env)
    # the run class (paths, traces, the estimator's) does not change the tree, as for the settings hash
    settings = [l for l in r.stdout.splitlines() if l.startswith("settings ") or
                (l.startswith("setting ") and not l.endswith(" run") and not l.startswith("setting par.file "))]
    h.update(json.dumps([cpu, flags, repr(ub), depth, trace, settings]).encode())
    return h.hexdigest()[:32]


def frontier_to_cache(b, key, tmp, traces, stdout):
    """the frontier pass's state file, the parent states it names, its traces and its report"""
    frontier = os.path.join(tmp, "frontier.state")
    for name in warm.refs_in(frontier):
        b.put_file(cache_key(key, f"warm/{name}"), os.path.join(tmp, "warm", name))
    for name in traces:
        if os.path.exists(os.path.join(tmp, name)):
            b.put_file(cache_key(key, name), os.path.join(tmp, name))
    b.put_bytes(cache_key(key, "stdout.txt"), stdout.encode())
    b.put_file(cache_key(key, "frontier.state"), frontier)   # last: its presence says the rest is there


def frontier_from_cache(b, key, tmp, traces):
    """True when the cache had it: tmp then holds what the frontier pass would have written"""
    frontier = os.path.join(tmp, "frontier.state")
    if not b.get_file(cache_key(key, "frontier.state"), frontier):
        return False
    os.makedirs(os.path.join(tmp, "warm"), exist_ok=True)
    for name in warm.refs_in(frontier):
        if not b.get_file(cache_key(key, f"warm/{name}"), os.path.join(tmp, "warm", name)):
            os.remove(frontier)
            return False
    for name in traces:
        b.get_file(cache_key(key, name), os.path.join(tmp, name))
    return True


def init_run(backend, run_id, instance, params, flags, env, ub, cfg, solver, frontier_depth=0, log=print,
             visibility="public", sample=None, guide_sln=None):
    """the frontier pass, run here (as bench/parallel.py does): the root, or the
    -F node, expanded to frontier_depth; its open nodes become the first units.
    sample (coord/sample.py): {"src", "by", "plan", "seed", "mix"}: no frontier pass; the first units
    are a sample of run src's open nodes, sized by the dives run by (src's own by default)"""
    if backend.get_run(run_id):
        raise SystemExit(f"run {run_id} exists")
    check_queue_name(run_id)   # before the frontier pass, which can take hours
    guide = None
    if guide_sln:
        if sample:
            raise SystemExit("guide: --guide does not apply to sampled runs")
        guide = build_guide(read_instance(os.path.abspath(instance)), guide_sln)
        log(f"coordinator: guide {guide['sln']}: target {guide['obj']}, {len(guide['perms'])} optimal image(s)")
    with tempfile.TemporaryDirectory(prefix=f"qapinit-{run_id}-") as tmp:
        sdir = os.path.dirname(os.path.abspath(solver))
        frontier = os.path.join(tmp, "frontier.state")
        picked = None
        summary = {}
        if sample:
            # a sampled run: the same problem as its source (its data and flags), its own params
            from .sample import sample_frontier, save_sample, settings_record
            import hashlib
            src = backend.get_run(sample["src"])
            if src is None:
                raise SystemExit(f"sample: no run {sample['src']}")
            require_initialized(src)
            sd = backend.get_bytes(run_key(sample["src"], "instance.dat")) or b""
            with open(os.path.abspath(instance), "rb") as f:
                if hashlib.sha256(f.read()).digest() != hashlib.sha256(sd).digest():
                    raise SystemExit(f"sample: {instance} is not {sample['src']}'s data file")
            if list(src.get("solver", {}).get("flags", [])) != list(flags):
                raise SystemExit(f"sample: the flags {flags} are not {sample['src']}'s {src.get('solver', {}).get('flags')}")
            sub = src.get("solver", {}).get("ub")
            if (sub is None) != (ub is None) or (ub is not None and float(ub) != float(sub)):
                raise SystemExit(f"sample: the incumbent {ub} is not {sample['src']}'s {sub} (the subtrees depend on it)")
            e = dict(os.environ)
            e.update(env)
            record = settings_record(solver, sdir, params, flags, e)
            problem = solver_problem_id(solver, instance, flags)
            allow_legacy = sample.get("allow_legacy_state", False)
            if sample.get("level"):
                from .level import level_frontier
                if not cfg.get("trace") or visibility != "private":
                    raise SystemExit("level sample requires --trace --visibility private")
                if src.get("guide") or env != src["solver"].get("env", {}):
                    raise SystemExit("level sample requires a guide-free source and unchanged environment")
                row_plan = sample if sample.get("rows") or sample.get("lines") else None
                tail_plan = sample if sample.get("tail") else None
                if row_plan and flags:
                    raise SystemExit("rows: use an unrestricted source without extra flags")
                frontier, picked, summary = level_frontier(backend, sample["src"], sample["level"],
                                                           sample.get("per_parent"), sample["seed"], tmp, record,
                                                           log=log, row_plan=row_plan, tail_plan=tail_plan, problem=problem,
                                                           allow_legacy=allow_legacy)
                by = "tail" if tail_plan else "rows" if row_plan else "parent"
                cfg = dict(cfg, sample=dict(sample, by=by, count=len(picked)))
            else:
                from .params_v1 import block_count, print_settings
                frontier, picked, by = sample_frontier(backend, sample["src"], sample.get("by"), sample["plan"],
                                                       sample.get("seed", 1), sample.get("mix", 0.2), tmp, record, log=log,
                                                       power=sample.get("power", 0.5),
                                                       strategies=block_count(print_settings(solver, sdir, params, flags, e)),
                                                       problem=problem, allow_legacy=allow_legacy)
                cfg = dict(cfg, sample={"src": sample["src"], "by": by, "plan": {str(k): v for k, v in sample["plan"].items()},
                                        "seed": sample.get("seed", 1), "mix": sample.get("mix", 0.2),
                                        "power": sample.get("power", 0.5)})
            frontier_depth = None
        else:
            _frontier_pass(backend, run_id, solver, sdir, instance, params, flags, env, ub, cfg, frontier_depth, tmp,
                           frontier, log)
        if picked is not None:
            save_sample(backend, run_id, picked, cfg["sample"], summary)
        nodes = _init_from_frontier(backend, run_id, solver, sdir, instance, params, flags, env, ub, cfg, frontier_depth,
                                    tmp, frontier, log, visibility, guide=guide)
    # The initial state and its warm parents are now in the store, ready for restart.
    c = Coordinator(backend, run_id, log=log)
    n = c.run["initial_units"]
    log(f"coordinator: run {run_id}: " + (f"a sample of {cfg['sample']['src']}'s open nodes, {nodes} of them"
                                          if picked is not None else
                                          f"frontier at depth {frontier_depth} has {nodes} open nodes") +
        f", {n} units, {cfg['slots']} slots")
    return c


def _frontier_pass(backend, run_id, solver, sdir, instance, params, flags, env, ub, cfg, frontier_depth, tmp, frontier,
                   log):
    """the root, or the -F node, expanded to frontier_depth into frontier (or read from the root cache)"""
    import subprocess
    cmd = [solver, "-p", params] + flags + (["-u", repr(ub)] if ub is not None else []) + \
          ["-d", str(frontier_depth), "-o", frontier, os.path.abspath(instance)]
    e = dict(os.environ)
    e.update(env)
    traces = {"QAP_NODE_TRACE": "nodes.txt", "QAP_DNN_TRACE": "trace.txt"} if cfg.get("trace") else {}
    for var, name in traces.items():
        e[var] = os.path.join(tmp, name)   # the frontier's nodes are in no unit's trace
    e["QAP_DNN_WARM_DIR"] = os.path.join(tmp, "warm")   # the frontier's parents, once each (coord/warm.py)
    # the solver's temporary files (strong branching's stage-1 states at m > 20) in the pass's own
    # directory, which init_run removes, not loose in the coordinator's TMPDIR (as a unit's, coord/worker.py)
    e["TMPDIR"] = os.path.join(tmp, "tmp")
    os.makedirs(e["TMPDIR"], exist_ok=True)
    # the root cache: a frontier pass already made on this solver, CPU, data, flags, settings and
    # incumbent is read back instead of being run again (tai50b's root: 72 minutes, tai60b's: hours;
    # a relaunch after an interruption during init, or another estimate of the same problem)
    key = None if os.environ.get("QAP_ROOT_CACHE", "on") == "off" else \
        frontier_key(solver, sdir, instance, params, flags, e, ub, frontier_depth, bool(traces))
    if key and frontier_from_cache(backend, key, tmp, list(traces.values())):
        stdout = (backend.get_bytes(cache_key(key, "stdout.txt")) or b"").decode()
        log(f"coordinator: the frontier pass from the root cache ({cache_key(key)}), not run again")
    else:
        r = subprocess.run(cmd, cwd=sdir, capture_output=True, text=True, env=e)
        if r.returncode != 0:
            raise SystemExit(f"frontier pass failed (rc={r.returncode}):\n{r.stdout[-2000:]}{r.stderr}")
        stdout = r.stdout
        if key:
            try:
                frontier_to_cache(backend, key, tmp, list(traces.values()), stdout)
            except Exception as ex:      # the cache must never stop a run
                log(f"coordinator: writing the root cache failed: {ex!r}")
    log(stdout.split("  ---- RESULTS ----")[0].rstrip())
    for name in traces.values():
        if os.path.exists(os.path.join(tmp, name)):
            backend.put_file(run_key(run_id, "frontier", name), os.path.join(tmp, name))


def _init_from_frontier(backend, run_id, solver, sdir, instance, params, flags, env, ub, cfg, frontier_depth, tmp,
                        frontier, log, visibility, guide=None):
    """the run's record and files from its frontier state (the frontier pass's, or a sample's)"""
    warm.push(backend, run_id, frontier, set(), log=log)
    st = State(frontier)
    backend.put_file(run_key(run_id, "instance.dat"), os.path.abspath(instance))
    params_path = params if os.path.isabs(params) else os.path.join(sdir, params)
    backend.put_file(run_key(run_id, "params.par"), params_path)
    if guide:
        backend.put_bytes(run_key(run_id, "guide.txt"), format_guide(guide).encode())
    st.write(os.path.join(tmp, "totals.state"), [])
    backend.put_file(run_key(run_id, "totals.state"), os.path.join(tmp, "totals.state"))
    backend.put_bytes(run_key(run_id, "totals.json"), json.dumps({"last_seq": 0}).encode())
    inc = {"version": 0, "obj": st.obj}
    if st.perm and all(x != "-1" for x in st.perm):
        inc["perm"] = [int(x) for x in st.perm]
    backend.put_bytes(run_key(run_id, "incumbent.json"), json.dumps(inc).encode())
    backend.create_queues(run_id, lanes=LANES if guide else ("large", "small"))
    backend.put_file(run_key(run_id, "initial.state"), frontier)
    doc = {"run_id": run_id, "status": "initializing", "initial_units": None, "created": time.time(), "incumbent": inc,
           "visibility": visibility, "queues": "run",
           "config": cfg, "solver": {"flags": flags, "env": env, "ub": ub,
                                     "params": os.path.basename(params),
                                     "instance": os.path.basename(instance)}}
    if guide:
        doc["guide"] = guide
    backend.put_run(run_id, doc)
    return len(st.nodes)
