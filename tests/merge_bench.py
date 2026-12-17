#!/usr/bin/env python3
"""The coordinator's merge round with AWS's round trips put back (docs/coordinator_throughput.md, Dec 15).

On the local backend a call takes microseconds, so a merge's cost there says nothing about EC2, where
every call to S3, SQS or DynamoDB is a round trip and the coordinator made them one after another. This
wraps the local backend so that each call sleeps for its AWS round trip, measured on the coordinators of
tai60b-261205, tho40-261210 and sko49-est-261204 (their logs' merge-round profiles): a DynamoDB call
4.4 ms, an S3 read of a unit's out.state 26 ms, an S3 delete 24 ms; a write and an SQS send are set so
that a returned unit's split costs what it did there, about 60 ms a child. A sleep lets other threads run,
as a request in flight does.

  python3 tests/merge_bench.py build DIR [--depth 2] [--instance nug17 --ub 1732] [--budget 0.3]
                                                        # a run whose first units finished unmerged
  python3 tests/merge_bench.py merge DIR [--copy-to D]  # one merge round (no budget) over them, timed

`build` makes the store once; `merge` copies it (so that the same units wait every time) and merges them
with the coordinator of the tree it is run from. Run `merge` from two checkouts to compare them: each
prints the round's time by part and a digest of what the merge left (the totals' counters, the units it
made with their node counts) that must be equal between them. The stores of Dec 15: the defaults (1,514
done units), and --depth 1 --instance nug20 --ub 2570 with --budget 0.3 (66 returned units, 566 made from
them) or --budget 2 (13 returned, 322 made: about 25 each, nearer a tail's 50).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DDB = 0.0044
LATENCY = {   # seconds a call; update_unit and update_run are a read and a conditional write
    "get_run": DDB, "put_run": DDB, "update_run": 2 * DDB, "next_seq": DDB, "get_unit": DDB, "put_unit": DDB,
    "update_unit": 2 * DDB, "count_status": DDB, "units_by_status": DDB, "units_merged_after": DDB,
    "all_units": DDB, "count_by_status": DDB, "list_runs": DDB,
    "get_bytes": 0.026, "get_file": 0.026, "get_if_changed": 0.026, "exists": 0.026,
    "put_bytes": 0.030, "put_file": 0.030, "delete": 0.024, "list": 0.030, "list_meta": 0.030,
    "send": 0.012, "receive": 0.012, "depth": 0.012, "extend": 0.012, "delete_message": 0.012,
    "create_queues": 0.012, "delete_queues": 0.012,
}


class Slow:
    """the local backend, each call sleeping for its AWS round trip (delete_many: one per 1,000 keys,
    S3's DeleteObjects); counts the calls. Its queue stands in for SQS's, which keeps no order."""
    ordered_queue = False

    def __init__(self, b):
        self._b, self.calls = b, {}

    def __getattr__(self, name):
        f = getattr(self._b, name)
        if not callable(f) or name.startswith("_"):
            return f

        def call(*a, **k):
            if name == "delete_many":
                keys = list(a[0])
                time.sleep(0.05 * ((len(keys) + 999) // 1000))
                a = (keys,) + a[1:]
            else:
                time.sleep(LATENCY.get(name, 0))
            self.calls[name] = self.calls.get(name, 0) + 1
            return f(*a, **k)
        return call


def build(d, slots, depth, inst, ub, budget):
    """a run with its frontier at depth (each open node a unit while slots x reserve is more), units of
    budget CPU seconds, one worker and no coordinator: the units finish and wait, unmerged"""
    sys.path.insert(0, ROOT)
    from coord.backend import open_backend
    if os.path.exists(d):
        raise SystemExit(f"{d} exists")
    be = f"local:{os.path.join(d, 'store')}"
    q = [sys.executable, "-m", "coord.qapctl"]
    subprocess.run(q + ["init", "mb", "--backend", be, "--instance", os.path.join(ROOT, "qaplib", inst + ".dat"),
                        "--ub", str(ub), "--slots", str(slots), "--frontier-depth", str(depth), "--budget", str(budget),
                        "--target-unit-cpu", "0.5", "--checkpoint-every", "0.2", "--ckpt-upload", "0.5",
                        "--heartbeat", "0.5", "--visibility", "private"],
                   cwd=ROOT, check=True, capture_output=True)
    b = open_backend(be)
    w = subprocess.Popen(q + ["worker", "mb", "--backend", be, "--slots", str(min(4, os.cpu_count() or 1)),
                              "--workdir", os.path.join(d, "w")], cwd=ROOT,
                         stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        t_end = time.time() + 600
        while time.time() < t_end and (b.count_status("mb", "queued") or b.count_status("mb", "leased")):
            time.sleep(0.5)
    finally:
        w.terminate()
        w.wait(timeout=120)
    n = {s: b.count_status("mb", s) for s in ("done", "returned", "queued", "leased")}
    print(f"{d}: units waiting {n}")


def digest(b, c):
    """what a merge leaves, independent of how it got there: the totals' counters and every unit the
    merges made, with its open nodes, its lane and the SHA-256 of its input state (the nodes themselves);
    read after the timed merge"""
    made = sorted((u["uid"], u["nodes"], u["lane"], hashlib.sha256(b.get_bytes(u["in_key"]) or b"").hexdigest())
                  for u in b.units_by_status("mb", "queued"))
    h = hashlib.sha256(json.dumps([list(c.totals.counters), made]).encode()).hexdigest()[:16]
    return h, len(made)


def merge(d, copy_to):
    sys.path.insert(0, os.getcwd())          # the coordinator under test: the tree this is run from
    from coord.backend import open_backend
    from coord.coordinator import Coordinator
    # the store merged is a copy, in a directory this makes: never one that exists (an existing --copy-to was
    # deleted first, whatever it held: the input store, a checkout)
    if copy_to and os.path.lexists(copy_to):
        sys.exit(f"--copy-to {copy_to} exists: give a path that does not")
    tmp = None if copy_to else tempfile.mkdtemp(prefix="merge-bench-")
    work = copy_to or os.path.join(tmp, "store-copy")
    shutil.copytree(d, work)
    b = Slow(open_backend(f"local:{os.path.join(work, 'store')}"))
    c = Coordinator(b, "mb", log=lambda *a: None)
    waiting = {s: b.count_status("mb", s) for s in ("done", "returned")}
    b.calls.clear()
    t0 = time.time()
    n = c.merge_ready(budget=0)
    s = time.time() - t0
    h, made = digest(open_backend(f"local:{os.path.join(work, 'store')}"), c)
    parts = ", ".join(f"{k} {v:.1f}" for k, v in c.last_merge["parts"].items())
    print(f"merged {n} units ({waiting['done']} done, {waiting['returned']} returned) in {s:.1f} s, "
          f"{1000 * s / max(n, 1):.0f} ms a unit ({parts}); {made} units made; {sum(b.calls.values())} calls; "
          f"digest {h}")
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("build", "merge"))
    ap.add_argument("dir")
    ap.add_argument("--slots", type=int, default=260)
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--instance", default="nug17")
    ap.add_argument("--ub", type=int, default=1732)
    ap.add_argument("--budget", type=float, default=0.3)
    ap.add_argument("--copy-to")
    a = ap.parse_args()
    build(a.dir, a.slots, a.depth, a.instance, a.ub, a.budget) if a.what == "build" else merge(a.dir, a.copy_to)
