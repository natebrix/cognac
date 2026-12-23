#!/usr/bin/env python3
"""Interrupt the first split, then reopen the run as a relaunched coordinator would."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from subprocess import CompletedProcess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coord import dives, qapctl
from coord.backend import LocalBackend
from coord.common import run_key
from coord.coordinator import Coordinator
from coord.readout import readout
from coord.worker import Worker


class InitialSplit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.b = LocalBackend(tmp.name)
        for p in (patch.object(tempfile, "tempdir", tmp.name), patch.dict(os.environ, QAP_ROOT_CACHE="off"),
                  patch.object(qapctl, "open_backend", return_value=self.b), patch.object(qapctl, "log")):
            p.start()
            self.addCleanup(p.stop)

    def init(self, run, instance="nug17", ub=1732, depth=0):
        # Emulate process exit on failure. If a split runs in parallel, let its pending
        # writes finish before removing the fault injection or reopening the store.
        args = ["init", run, "--backend", "local:unused", "--visibility", "private", "--slots", "2",
                "--instance", str(ROOT / "qaplib" / (instance + ".dat")), "--ub", str(ub),
                "--frontier-depth", str(depth)]
        with ThreadPoolExecutor() as pool, patch("concurrent.futures.ThreadPoolExecutor", return_value=pool):
            qapctl.main(args)

    def frontier(self, run):
        return {u["uid"]: [line for line in self.b.get_bytes(u["in_key"]).splitlines()
                           if line.startswith(b"node ")] for u in self.b.all_units(run)}

    def test_failed_frontier(self):
        result = CompletedProcess([], 7, stdout="", stderr="solver diagnostics")
        with patch("subprocess.run", return_value=result):
            with self.assertRaisesRegex(SystemExit, "solver diagnostics"):
                self.init("failed")
        self.assertIsNone(self.b.get_run("failed"))
        self.assertEqual(list(Path(tempfile.tempdir).glob("qapinit-*")), [])

    def test_recover_split(self):
        self.init("control")
        self.assertEqual(list(Path(tempfile.tempdir).glob("qapinit-*")), [])
        expected = self.frontier("control")
        self.assertEqual(sum(map(len, expected.values())), 17)
        put, send = self.b.put_unit, self.b.send

        def interrupt(run, doc):
            if doc["uid"] == ("u0" if run == "first" else "u2"):
                raise OSError("interrupted insert")
            return put(run, doc)

        def lost_ack(run, lane, body):
            send(run, lane, body)
            raise OSError("interrupted send")

        for run, method, fail in (("first", "put_unit", interrupt), ("middle", "put_unit", interrupt),
                                  ("sent", "send", lost_ack)):
            with self.subTest(run=run):
                with patch.object(self.b, method, fail), self.assertRaisesRegex(OSError, "interrupted"):
                    self.init(run)
                self.assertEqual(list(Path(tempfile.tempdir).glob("qapinit-*")), [])
                self.assertEqual(self.b.get_run(run)["status"], "initializing")
                for command in ("pause", "resume"):
                    with self.assertRaises(SystemExit):
                        qapctl.main([command, run, "--backend", "local:unused"])
                with patch("coord.coordinator._frontier_pass", side_effect=AssertionError("reran root")):
                    Coordinator(self.b, run, log=qapctl.log).loop(poll=0, check=lambda _: True)
                self.assertEqual(self.b.get_run(run)["status"], "running")
                self.assertFalse(self.b.exists(run_key(run, "initial.state")))
                self.assertFalse(self.b.exists(run_key(run, "results.txt")))
                self.assertEqual(self.frontier(run), expected)
                # A lost acknowledgement can leave duplicate messages. Every unit must be reachable.
                queued = set()
                while msg := self.b.receive(run, ["large", "small"], 60):
                    queued.add(msg.body["uid"])
                self.assertEqual(queued, set(expected))

    def test_legacy_split(self):
        for run in ("complete", "incomplete"):
            if run == "complete":
                self.init(run)
            else:
                with patch.object(self.b, "put_unit", side_effect=OSError), self.assertRaises(OSError):
                    self.init(run)
            # Older coordinators made the run visible before inserting its first unit.
            doc = self.b.get_run(run)
            doc.pop("initial_units", None)
            doc["status"] = "running"
            self.b.put_run(run, doc)
            self.b.delete(run_key(run, "initial.state"))
        self.assertGreater(Coordinator(self.b, "complete").counts()["queued"], 0)
        with self.assertRaisesRegex(SystemExit, "incomplete initial split"):
            Coordinator(self.b, "incomplete", log=qapctl.log).loop(poll=0, check=lambda _: True)
        self.assertFalse(self.b.exists(run_key("incomplete", "results.txt")))

    def test_missing_frontier(self):
        with patch.object(self.b, "put_unit", side_effect=OSError), self.assertRaises(OSError):
            self.init("missing")
        self.b.delete(run_key("missing", "initial.state"))
        with self.assertRaisesRegex(SystemExit, "missing initial frontier"):
            Coordinator(self.b, "missing")
        self.assertEqual(self.b.get_run("missing")["status"], "initializing")

    def test_inconsistent_ledger(self):
        with patch.object(self.b, "send", side_effect=OSError), self.assertRaises(OSError):
            self.init("bad")
        self.b.update_unit("bad", "u0", {"nodes": 99})
        with self.assertRaisesRegex(SystemExit, "incomplete initial split at u0"):
            Coordinator(self.b, "bad")
        self.assertEqual(self.b.get_run("bad")["status"], "initializing")

    def test_stop_during_initialization(self):
        update = self.b.update_run

        def stop_first(run, fields, **kw):
            if fields.get("status") == "running":
                update(run, {"status": "stopped"})
            return update(run, fields, **kw)

        with patch.object(self.b, "update_run", stop_first), self.assertRaisesRegex(SystemExit, "changed"):
            self.init("halt")
        with self.assertRaises(SystemExit):
            dives.estimate_flow(self.b, "halt", 1, 1)
        with self.assertRaises(SystemExit):
            qapctl.main(["resume", "halt", "--backend", "local:unused"])
        self.assertEqual(self.b.get_run("halt")["status"], "stopped")
        self.assertFalse(self.b.exists(run_key("halt", "results.txt")))

    def test_interrupted_dives(self):
        self.init("src")
        self.b.update_run("src", {"status": "paused"})
        queued = self.b.units_by_status("src", "queued")
        with patch.object(self.b, "units_by_status", return_value=queued[:-1]), self.assertRaisesRegex(
                SystemExit, "incomplete queue"):
            dives.init_dives(self.b, "src", "dv")
        self.assertIsNone(self.b.get_run("dv"))
        send = self.b.send

        def interrupt(run, lane, body):
            send(run, lane, body)
            raise OSError("lost send acknowledgement")

        with patch.object(self.b, "send", interrupt), self.assertRaises(OSError):
            dives.init_dives(self.b, "src", "dv")
        self.assertIn("INITIALIZING", readout(self.b, "src"))
        with self.assertRaises(SystemExit):
            dives.estimate_run(self.b, "dv")
        # A worker following the source may have discovered the new run already.
        w = Worker(self.b, "dv", 1, workdir=os.path.join(tempfile.tempdir, "worker"))
        with patch("coord.worker.time.sleep", side_effect=w.drain), patch.object(self.b, "receive") as receive:
            w._slot(0)
            receive.assert_not_called()
        plan = json.loads(self.b.get_bytes(run_key("dv", "initial.json")))
        Coordinator(self.b, "dv", log=qapctl.log)
        actual = {u["uid"]: u for u in self.b.all_units("dv")}
        self.assertEqual(set(actual), {u["uid"] for u in self.b.all_units("src")})
        for u in plan:
            row = actual[u["uid"]]
            self.assertGreater(row.pop("sent_at"), 0)
            self.assertEqual(row, u)
        self.assertEqual(self.b.get_run("dv")["initial_units"], len(plan))
        self.assertEqual(self.b.get_run("src")["status"], "paused")

    def test_stale_status_index(self):
        self.init("stale")
        c = Coordinator(self.b, "stale", log=qapctl.log)
        with patch.object(self.b, "count_status", return_value=0):
            self.assertIsNone(c.loop(poll=0, check=lambda _: True))
        # estimate-flow can call finish directly instead of going through loop.
        with self.assertRaises(RuntimeError):
            c.finish()
        self.assertFalse(self.b.exists(run_key("stale", "results.txt")))

    def test_closed_frontier(self):
        self.init("closed", "nug12", 578, 12)
        self.assertEqual(self.b.all_units("closed"), [])
        Coordinator(self.b, "closed", log=lambda _: None).loop(poll=0)
        self.assertEqual(self.b.get_run("closed")["status"], "finished")


if __name__ == "__main__":
    unittest.main()
