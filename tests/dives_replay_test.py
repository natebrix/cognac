"""Local replay of three archived units, including one empty draw and one retry."""
import json
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from coord.backend import LocalBackend  # noqa: E402
from coord.common import run_key, unit_key  # noqa: E402
from coord.coordinator import Coordinator  # noqa: E402
from coord.dives import dive_seed, estimate_run, init_dives  # noqa: E402
from coord.worker import Worker  # noqa: E402


def draw(key, cpu):
    rows = [dict(type="sample", open=1, kept=int(bool(cpu)), fraction=0.5, weights="unif", depths="")]
    if cpu:
        rows.append(dict(type="stratum", key=key, depth=1, pi=0.5, survivors=0, exact_nodes=1,
                         exact_cpu=cpu, setup_cpu=cpu, exact_by_depth={"1": 1}, exact_cpu_by_depth={"1": cpu}))
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


class ReplayTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        scratch = patch.object(tempfile, "tempdir", tmp.name)
        scratch.start()
        self.addCleanup(scratch.stop)
        self.b = b = LocalBackend(tmp.name)
        b.put_run("src", dict(run_id="src", status="paused", config=dict(slots=1, budget=10, lease_s=60, heartbeat_s=5),
                              solver=dict(instance="data.dat", params="params.par", flags=[])))
        b.put_bytes("runs/src/instance.dat", b"3\n" + b"0 " * 18)
        b.put_bytes("runs/src/params.par", b"[block]\n")
        b.put_bytes("runs/src/incumbent.json", b'{"obj":0,"perm":[0,1,2]}')
        b.put_bytes("runs/src/totals.json", b'{"last_seq":1,"units_merged":1}')
        b.put_bytes("runs/src/totals.state", b"""QAP-STATE 9
n 3 levels 3 strategies 1
incumbent 0 1 0 1 2
root_bound 0
counters 1 0 0 0
times 4 0
n_level 1 0 0
t_level 4 0 0
nodes 0
end
""")
        for uid in ("keep", "empty", "retry"):
            path = unit_key("src", uid, "in.state")
            b.put_bytes(path, uid.encode())
            b.put_unit("src", dict(uid=uid, run="src", status="queued", in_key=path, nodes=1,
                                   depth_min=1, depth_max=1, by_depth={"1": 1}))
        init_dives(b, "src", "old", sample=0.5, log=lambda _: None)
        for i, (uid, attempt, cpu) in enumerate([("keep", 1, 2), ("empty", 1, 0), ("retry", 2, 100)]):
            b.put_bytes(unit_key("old", uid, f"a{attempt}", "dives.jsonl"), draw(f"0:{i}", cpu))
            b.update_unit("old", uid, dict(status="merged", attempt=attempt, merged_seq=i + 1, cpu=cpu, wall=cpu))
        b.update_run("old", {"status": "finished"})
        b.delete_queues("old")

    def originals(self):
        return [(self.b.get_run(r), self.b.all_units(r),
                 {k: self.b.get_bytes(k) for k in self.b.list(run_key(r) + "/")}) for r in ("src", "old")]

    def replay(self, sample=0.5):
        init_dives(self.b, "src", "new", replay="old", sample=sample, log=lambda _: None)

    def test_estimate_scratch(self):
        before = self.originals()
        cache = {}
        for _ in range(2):
            estimate = estimate_run(self.b, "old", cache=cache, save=False, log=lambda _: None)
            self.assertEqual(estimate["total"]["cpu"], 4 + (2 + 100) / 0.5)
            self.assertEqual(list(Path(tempfile.tempdir).glob("qapest-*")), [])
        cache[("src", "runs/src/totals.state")] = b"QAP-STATE 9\ninvalid header\n"
        with self.assertRaisesRegex(ValueError, "src.state: invalid state header"):
            estimate_run(self.b, "old", cache=cache, save=False, log=lambda _: None)
        self.assertEqual(list(Path(tempfile.tempdir).glob("qapest-*")), [])
        self.assertEqual(self.originals(), before)

    def test_replay(self):
        b = self.b
        before = self.originals()
        self.replay()
        self.assertEqual(b.get_run("new")["config"]["dive"]["replay"], "old")
        self.assertEqual(b.count_by_status("new"), {"queued": 1, "done": 2})
        for uid in ("keep", "empty"):
            u = b.get_unit("new", uid)
            self.assertEqual((u["attempt"], u["cpu"], u["wall"]), (1, 0, 0))
            self.assertEqual(b.get_bytes(unit_key("new", uid, "a1", "dives.jsonl")),
                             b.get_bytes(unit_key("old", uid, "a1", "dives.jsonl")))

        # A second interruption during recovery must still reproduce the original first draw.
        self.assertEqual(b.depth("new", "large"), 1)
        msg = b.receive("new", ["large"], 60)
        self.assertEqual(msg.body["uid"], "retry")
        b.update_unit("new", "retry", {"attempt": 1})
        w = Worker(b, "new", 1, workdir=b.root)

        def solver(cmd, *, env, **kwargs):
            self.assertEqual(int(env["QAP_EST_SEED"]), zlib.crc32(b"old/retry/1"))
            Path(env["QAP_EST_DIVES"]).write_bytes(draw("0:2", 5))
            return Mock(**{"wait.return_value": 0})

        with patch("coord.worker.subprocess.Popen", solver):
            self.assertEqual(w._run_unit(0, msg, w._lease(msg)), "done")
        self.assertEqual(dive_seed("old", "retry"), zlib.crc32(b"old/retry/1"))
        coord = Coordinator(b, "new", log=lambda _: None)
        self.assertEqual(coord.merge_ready(), 3)
        coord.finish()
        self.assertTrue(b.exists("runs/new/readout.md"))
        e = json.loads(b.get_bytes("runs/new/estimate.json"))
        self.assertEqual((e["open_nodes"], e["open_sampled"], e["units_pending"]), (3, 2, 0))
        self.assertEqual(e["total"]["cpu"], 4 + (2 + 5) / 0.5)
        self.assertEqual(e["estimator"]["merged_cpu"], 5)
        self.assertEqual(self.originals(), before)

    def test_changed_sampling(self):
        with self.assertRaises(SystemExit):
            self.replay(sample=1)
        self.assertIsNone(self.b.get_run("new"))

    def test_interrupted_replay(self):
        # A partial replay plan can contain both queued units and completed draws.
        # Restart must never send the latter to a worker, even if their first put succeeded.
        b = self.b
        before = self.originals()
        put = b.put_unit

        def interrupt(run, doc):
            inserted = put(run, doc)
            if doc.get("reused"):
                raise OSError("lost acknowledgement")
            return inserted

        with patch.object(b, "put_unit", interrupt), self.assertRaisesRegex(OSError, "lost acknowledgement"):
            self.replay()
        self.assertEqual(b.get_run("new")["status"], "initializing")
        c = Coordinator(b, "new", log=lambda _: None)
        self.assertEqual(c.units_expected, 3)
        self.assertEqual(b.count_by_status("new"), {"queued": 1, "done": 2})
        self.assertEqual(b.depth("new", "large"), 1)
        self.assertEqual(b.receive("new", ["large"], 60).body["uid"], "retry")
        self.assertEqual(c.merge_ready(), 2)
        with self.assertRaisesRegex(RuntimeError, "only 2 of 3"):
            c.finish()
        self.assertEqual(self.originals(), before)

    def test_different_pause(self):
        self.b.put_bytes("runs/src/totals.json", b'{"last_seq":2,"units_merged":2}')
        with self.assertRaises(SystemExit):
            self.replay()
        self.assertIsNone(self.b.get_run("new"))

    def test_missing_archive(self):
        self.b.delete(unit_key("old", "empty", "a1", "dives.jsonl"))
        with self.assertRaises(SystemExit):
            self.replay()
        self.assertIsNone(self.b.get_run("new"))


if __name__ == "__main__":
    unittest.main()
