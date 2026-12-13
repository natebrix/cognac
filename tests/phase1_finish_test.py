"""Offline collection and publication checks using a local bare Git remote."""
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RUN = "demo-rc"
RECORD = Path("infra/phase1/runs") / RUN


class FinishTest(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name) / "checkout"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("checkout", "-qb", "research/example")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
        for name in (".gitignore", "infra/phase1/finish.py", "tools/tree_check.py",
                     "experiments/admm_loop/early_rc/validation/gap_report.py"):
            dest = self.repo / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, dest)
        collector = self.repo / "infra/phase1/collect.sh"
        collector.write_text('#!/bin/sh\nset -eu\necho "$1" >> collected\n')
        collector.chmod(0o755)
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        self.git("init", "--bare", "-q", "../origin")
        self.git("remote", "add", "origin", "../origin")
        self.git("push", "-q", "origin", "HEAD")
        self.base = self.git("rev-parse", "HEAD")
        self.run = self.repo / RECORD
        host = self.run / "hosts/i-example/out"
        host.mkdir(parents=True)
        (host / "node.log").write_text("account 123456789012\n")
        (self.run / "bucket.txt").write_text("qap-coord-123456789012-eu-north-1\n")
        (self.run / "userdata_c.sh").write_text("local only")
        (self.run / "private.txt").write_text("unrelated")
        (self.run / "collect.txt").write_text(f"2026-12-13T00:00:00Z {RUN}: COMPLETE; collect complete\n")
        (self.run / "readout.md").write_text(f"# {RUN}\n\n**COMPLETE**: solved\n")
        (self.run / "results.txt").write_text("Nodes: 1 / 1 / 0\n")
        (self.run / "compare.txt").write_text("PASS: the optimum\n")
        (self.run / "status.json").write_text(json.dumps(dict(status="finished", run=RUN)))
        with gzip.open(self.run / "nodes.txt.gz", "wt") as out:
            out.write("node 0 - 1 2 - 1.05 D - - - 0.2\n")
        self.export = self.repo / "infra/phase1/exports" / RUN
        self.export.mkdir(parents=True)
        self.manifest = dict(run=RUN, status="finished", dnn_missing=0, units_without_nodes=0)
        (self.export / "manifest.json").write_text(json.dumps(self.manifest))
        with gzip.open(self.export / "dnn.txt.gz", "wt") as out:
            out.write("pid 1 depth 1 fixes 0:2 | first lb 10001 frozen_it 110 frozen_best 9999 "
                      "frozen_ready 1 frozen_gl 9998 frozen_visits 56 "
                      "frozen_hit 1 frozen_cpu 0.25 frozen_cutoff 10000 | cut 0\n")

    def finish(self, *args, success=True):
        result = subprocess.run(["infra/phase1/finish.py", *args], cwd=self.repo, text=True,
                                env=dict(os.environ, QAP_EXPORT_DIR=str(self.export.parent)),
                                capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)

    def test_collect_check_push_and_repeat(self):
        (self.repo / "unrelated").write_text("staged")
        self.git("add", "unrelated")
        self.finish(RUN)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.finish(RUN, "--collected", "--push")
        head = self.git("rev-parse", "HEAD")
        self.assertNotEqual(head, self.base)
        self.assertEqual(self.git("rev-parse", "origin/research/example"), head)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "unrelated")
        files = self.git("diff", "--name-only", self.base, head).splitlines()
        self.assertTrue(all(f.startswith(str(RECORD) + "/") for f in files))
        self.assertIn(str(RECORD / "frozen.txt"), files)
        self.assertIn(str(RECORD / "nodes.txt.gz"), files)
        self.assertFalse(any(k in f for f in files for k in ("bucket", "userdata", "private")))
        self.assertEqual(self.git("show", f"HEAD:{RECORD}/hosts/i-example/out/node.log"), "account <account>")
        self.assertIn("123456789012", (self.run / "bucket.txt").read_text())
        self.finish(RUN, "--collected", "--push")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual((self.repo / "collected").read_text().splitlines(), [RUN])

    def test_incomplete_or_failed(self):
        self.finish("../oops", "--push", success=False)
        self.assertFalse((self.repo / "collected").exists())
        for path, invalid in [
            (self.run / "collect.txt", f"now {RUN}: COMPLETE; collect INCOMPLETE: no traces"),
            (self.run / "compare.txt", "FAIL:\n"),
            (self.run / "status.json", json.dumps(dict(run=RUN, status="running"))),
            (self.export / "manifest.json", json.dumps(dict(self.manifest, dnn_missing=1))),
        ]:
            old = path.read_text()
            path.write_text(invalid)
            self.finish(RUN, "--collected", "--push", success=False)
            self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
            path.write_text(old)

    def test_unrelated_unpushed_commit(self):
        (self.repo / "other").write_text("local")
        self.git("add", "other")
        self.git("commit", "-qm", "unrelated")
        self.finish(RUN, "--collected", "--push", success=False)
        self.assertEqual(self.git("rev-parse", "origin/research/example"), self.base)


if __name__ == "__main__":
    unittest.main()
