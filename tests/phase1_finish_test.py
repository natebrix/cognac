"""Offline collection and publication checks using a local bare Git remote."""
import csv
import gzip
import json
import os
from datetime import datetime, timedelta, timezone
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
                     "experiments/admm_loop/early_rc/late/live_report.py",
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
        return result

    def test_geo_summary(self):
        with gzip.open(self.export / "dnn.txt.gz", "wt") as out:
            for i, removed in enumerate((0, 4)):
                out.write(f"pid 9 depth 1 fixes 0:{i} | first lb 1 | cut 0 | cutoff 9 "
                          f"| geo region line c2 tested 4 removed {removed} iters 10 "
                          f"lb {6+removed} target 9 cpu 1.5 ids 1 2 3 4\n")
        result = self.finish(RUN, "--collected", "--push")
        self.assertIn("2 attempts, 4 children removed, 3.000 CPU s", result.stdout)
        saved = self.git("show", f"HEAD:{RECORD}/geo.txt")
        self.assertIn("depth 1 fixes 0:1 | region line c2", saved)
        self.assertNotIn("pid 9", saved)

    def test_collect_checks_active_session_not_sso_cache(self):
        # Run the real collector against a CLI stub. Stop at the first EC2
        # read, before it needs the backend, a network or any AWS credentials.
        shutil.copy(ROOT / "infra/phase1/collect.sh", self.repo / "infra/phase1")
        cache = self.repo / ".aws/sso/cache"
        cache.mkdir(parents=True)
        expires = datetime.now(timezone.utc) + timedelta(minutes=21)
        (cache / "other.json").write_text(json.dumps({"accessToken": "fixture", "expiresAt": expires.isoformat()}))
        cli = self.repo / "aws"
        cli.write_text("""#!/bin/sh
echo "$AWS_PROFILE $*" >> calls
case "$*" in
    *"sts get-caller-identity"*) [ "$SESSION" = valid ] || exit 1; echo 123456789012 ;;
    *"ec2 describe-instances"*) exit 42 ;;
    *) exit 2 ;;
esac
""")
        cli.chmod(0o755)
        env = dict(HOME=str(self.repo), PATH=f"{self.repo}:{os.environ['PATH']}", AWS_PROFILE="research")
        for session in ("valid", "invalid"):
            calls = self.repo / "calls"
            calls.write_text("")
            result = subprocess.run(["infra/phase1/collect.sh", RUN], cwd=self.repo, text=True,
                                    env=dict(env, SESSION=session), capture_output=True)
            log = calls.read_text().splitlines()
            self.assertEqual(len(log), 2 if session == "valid" else 1, result.stdout + result.stderr)
            self.assertIn("research --region eu-north-1 sts get-caller-identity", log[0])
            self.assertNotIn("123456789012", result.stdout + result.stderr)
            if session == "valid":
                self.assertIn("ec2 describe-instances", log[1])
                self.assertEqual(result.returncode, 42)
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("research", result.stderr)

    def test_collect_check_push_and_repeat(self):
        (self.repo / "unrelated").write_text("staged")
        self.git("add", "unrelated")
        (self.run / "collect_times.txt").write_text("collect took 9 s: traces 9 s\n")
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
        self.assertIn(str(RECORD / "collect_times.txt"), files)
        self.assertNotIn(str(RECORD / "live.txt"), files)
        self.assertIn(str(RECORD / "nodes.txt.gz"), files)
        self.assertFalse(any(k in f for f in files for k in ("bucket", "userdata", "private")))
        self.assertEqual(self.git("show", f"HEAD:{RECORD}/hosts/i-example/out/node.log"), "account <account>")
        self.assertIn("123456789012", (self.run / "bucket.txt").read_text())
        self.finish(RUN, "--collected", "--push")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertEqual((self.repo / "collected").read_text().splitlines(), [RUN])

    def test_live_probes(self):
        prefix = ("pid 1 depth 2 fixes 0:2 1:0 | first lb 9950 | cut 1 best 10001 "
                  "gaveup 0 frozen 9950 probe10 0 probe50 0 ")
        with gzip.open(self.export / "dnn.txt.gz", "at") as out:
            out.write(prefix + "probe_hit 250 probe_cpu 1.25 "
                      "probe100 0 leaves100 0 cpu100 0.25 ready100 0 gl100 -inf best100 9998 "
                      "probe250 32 leaves250 1 cpu250 1 ready250 1 gl250 9999 best250 9999 "
                      "probe_updated 1 probe_cutoff 10000 | cutoff 9999\n")
            out.write(prefix + "probe_hit 100 probe_cpu 2 probe100 78 leaves100 0 cpu100 2 ready100 1\n")
            out.write(prefix + "probe_hit 0 probe_cpu 3 probe1000 100000 leaves1000 0 cpu1000 3 ready1000 1\n")
        result = self.finish(RUN, "--collected")
        self.assertIn("Live RC probes", result.stdout)
        self.assertFalse((self.run / "live.txt").exists())
        self.assertFalse((self.run / "live_progress.csv").exists())
        self.finish(RUN, "--collected", "--push")
        report = self.git("show", f"HEAD:{RECORD}/live.txt")
        rows = [line.split() for line in report.splitlines()[-6:]]
        self.assertEqual([r[0] for r in rows], ["100", "250", "500", "750", "1000", "total"])
        self.assertEqual(rows[0], ["100", "2", "1", "0", "1", "78", "2.250000", "0.250000"])
        self.assertEqual(rows[1], ["250", "1", "0", "1", "0", "32", "1.000000", "0.000000"])
        self.assertEqual(rows[-1], ["total", "4", "1", "1", "2", "100110", "6.250000", "3.250000"])
        files = self.git("diff", "--name-only", self.base, "HEAD").splitlines()
        self.assertIn(str(RECORD / "frozen.txt"), files)
        self.assertTrue(all(f.startswith(str(RECORD) + "/") for f in files))
        self.assertNotIn("fixes", report)
        data = self.git("show", f"HEAD:{RECORD}/live_progress.csv")
        rows = list(csv.DictReader(data.splitlines()))
        self.assertEqual([r["outcome"] for r in rows], ["miss", "exact", "cutoff", "miss"])
        self.assertEqual([r["gl"] for r in rows], ["", "9999.0", "", ""])
        self.assertEqual([r["node"] for r in rows], ["2", "2", "3", "4"])
        self.assertEqual((rows[1]["best"], rows[1]["cutoff"], rows[1]["depth"]),
                         ("9999.0", "10000.0", "2"))
        self.assertNotIn("0:2", data)
        self.assertNotIn("pid", data)

    def test_live_probes_with_hyper_cuts(self):
        trace = self.export / "dnn.txt.gz"
        legacy = ("pid 1 depth 2 fixes 0:2 1:0 | first lb 9 | cut 1 best 9 rounds 1 iters 100 "
                  "cpu 1 status limit cp 1 active 12 stalled 0 gaveup 0 hyper 7 active 3 "
                  "swap 1/2 frozen 9 probe10 0 probe50 0 probe_hit 100 probe_cpu 0.2 "
                  "probe100 42 leaves100 0 cpu100 0.2 ready100 1 | cutoff 10\n")
        current = legacy.replace("hyper 7 active", "hyper 7 hyper_active")
        for bad in (legacy.replace("probe_hit 100", "probe_hit 100 probe_hit 100"),
                    legacy.replace("active 3", "active 3 active 4"),
                    legacy.replace("hyper 7", "other 7"),
                    legacy.replace("probe_hit 100", "probe_hit 250"),
                    legacy.replace("ready100 1", "ready100 0")):
            with gzip.open(trace, "wt") as out:
                out.write(bad)
            result = self.finish(RUN, "--collected", "--push", success=False)
            self.assertIn("DNN line 1", result.stderr)
            self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        with gzip.open(trace, "wt") as out:
            out.write("pid 1 depth 1 fixes 0:2 | first lb 9 | cut 0\n" * 22)
            out.write(legacy)
            out.write(current)
        self.finish(RUN, "--collected", "--push")
        report = self.git("show", f"HEAD:{RECORD}/live.txt")
        self.assertEqual(report.splitlines()[-1].split(),
                         ["total", "2", "2", "0", "0", "84", "0.400000", "0.000000"])
        data = self.git("show", f"HEAD:{RECORD}/live_progress.csv")
        rows = list(csv.DictReader(data.splitlines()))
        self.assertEqual([(r["node"], r["outcome"]) for r in rows], [("23", "cutoff"), ("24", "cutoff")])

    def test_probe_cutoff_before_update(self):
        with gzip.open(self.export / "dnn.txt.gz", "at") as out:
            trace = ("frozen_cutoff 10000 frozen_hit 0 frozen_cpu 0.1 frozen_best 9950 "
                     "frozen_ready 1 frozen_it 110 frozen_visits 20 frozen_gl 9952")
            for first in (trace, ""):
                out.write(f"pid 1 depth 1 fixes 0:2 | first lb 9950 {first} | cut 1 "
                          "probe_hit 250 probe_updated 1 ready100 1 probe100 20 cpu100 0.2 "
                          "ready250 1 probe250 4 cpu250 0.1 | cutoff 9999\n")
        self.finish(RUN, "--collected", "--push")
        data = self.git("show", f"HEAD:{RECORD}/live_progress.csv")
        rows = list(csv.DictReader(data.splitlines()))
        self.assertEqual([r["cutoff"] for r in rows], ["10000.0", "10000.0", "", ""])

    def test_policy_skips_with_and_without_attempts(self):
        trace = self.export / "dnn.txt.gz"
        with gzip.open(trace, "wt") as out:
            out.write("pid 1 depth 2 fixes 0:2 1:0 | first lb 9950 | cut 1 probe_hit 0 "
                      "skip100 cp ready100 0 probe100 0 leaves100 0 cpu100 0 gl100 -inf "
                      "skip250 gl ready250 0 probe250 0 leaves250 0 cpu250 0.1 gl250 9970 "
                      "skip500 record ready500 0 probe500 0 leaves500 0 cpu500 0.2 gl500 9969 "
                      "| cutoff 10000\n")
        self.finish(RUN, "--collected", "--push")
        report = self.git("show", f"HEAD:{RECORD}/live.txt")
        totals = [line.split() for line in report.splitlines() if line.startswith("total")]
        self.assertEqual(totals, [
            ["total", "0", "0", "0", "0", "0", "0.000000", "0.000000"],
            ["total", "1", "1", "1", "0.300000", "0.300000"],
        ])
        data = self.git("show", f"HEAD:{RECORD}/live_progress.csv")
        rows = list(csv.DictReader(data.splitlines()))
        self.assertEqual([r["outcome"] for r in rows], ["skip_cp", "skip_gl", "skip_record"])
        self.assertEqual([r["gl"] for r in rows], ["", "9970.0", "9969.0"])
        self.assertEqual([r["cpu_s"] for r in rows], ["0.0", "0.1", "0.2"])

        with gzip.open(trace, "at") as out:
            out.write("pid 1 depth 1 fixes 0:2 | first lb 9950 | cut 1 probe_hit 500 "
                      "ready100 0 probe100 0 leaves100 0 cpu100 0.4 gl100 -inf "
                      "skip250 gl ready250 0 probe250 0 leaves250 0 cpu250 0.5 gl250 9970 "
                      "ready500 1 probe500 12 leaves500 1 cpu500 1 gl500 9998 "
                      "probe_updated 1 probe_cutoff 10000 | cutoff 9999\n")
        self.finish(RUN, "--collected", "--push")
        report = self.git("show", f"HEAD:{RECORD}/live.txt")
        totals = [line.split() for line in report.splitlines() if line.startswith("total")]
        self.assertEqual(totals, [
            ["total", "2", "0", "1", "1", "12", "1.400000", "0.400000"],
            ["total", "1", "2", "1", "0.800000", "2.200000"],
        ])
        data = self.git("show", f"HEAD:{RECORD}/live_progress.csv")
        rows = list(csv.DictReader(data.splitlines()))
        self.assertEqual([r["outcome"] for r in rows[-3:]], ["miss", "skip_gl", "exact"])
        self.assertEqual([r["cutoff"] for r in rows[-3:]], ["10000.0"] * 3)

    def test_invalid_policy_skips(self):
        valid = "probe_hit 0 skip100 gl ready100 0 probe100 0 leaves100 0 cpu100 0.2 gl100 9"
        for old, new in (("probe_hit 0", "probe_hit 100"), ("probe100 0", "probe100 1"),
                         ("leaves100 0", "leaves100 1"), ("ready100 0", "ready100 1"),
                         ("ready100 0", ""), ("skip100 gl", "skip100 other"),
                         ("skip100 gl", "skip100 cp"), ("gl100 9", "gl100 -inf"),
                         ("gl100 9", "gl100 nan"), ("skip100 gl", "skip250 gl")):
            with self.subTest(old=old, new=new):
                with gzip.open(self.export / "dnn.txt.gz", "wt") as out:
                    out.write(f"pid 1 depth 1 fixes 0:2 | first lb 9 | cut 1 {valid.replace(old, new)} | cutoff 10\n")
                result = self.finish(RUN, "--collected", "--push", success=False)
                self.assertIn("DNN line 1", result.stderr)
                self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_legacy_trace_and_invalid_live_fields(self):
        trace = self.export / "dnn.txt.gz"
        with gzip.open(trace, "wt") as out:
            out.write("pid 1 depth 1 fixes 0:2 | first lb 9 | cut 1 probe10 12 probe50 0 "
                      "probe_hit 10 probe_cpu 0.2 ready10 1 | cutoff 10\n")
        self.assertNotIn("Live RC probes", self.finish(RUN, "--collected").stdout)
        for bad in ("probe_hit 100 ready100 0 cpu100 0.1", "probe_hit 0 ready100 1 cpu100 nan",
                    "probe_hit 0 ready100 1", "probe_hit 0 ready100 1 cpu100 1 probe_updated 1"):
            with gzip.open(trace, "wt") as out:
                out.write(f"pid 1 depth 1 fixes 0:2 | first lb 9 | cut 1 probe100 4 {bad} | cutoff 10\n")
            result = self.finish(RUN, "--collected", "--push", success=False)
            self.assertIn("DNN line 1", result.stderr)
            self.assertEqual(self.git("rev-parse", "HEAD"), self.base)

    def test_short_tree_stays_local(self):
        with gzip.open(self.run / "nodes.txt.gz", "wt") as out:
            out.write("node 0 - 1 2 - 10.05 B 0 r0 1 0.2\n"
                      "node 1 0:2 2 5 - 10.05 B 0 c1 2 0.3\n"
                      "node 2 0:2,1:1 - - - 8.05 P - - - 0.0\n")
        result = self.finish(RUN, "--collected", "--push", success=False)
        self.assertIn("fixes 0:2, line c1, expected 2, found 1", result.stderr)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base)
        self.assertEqual(self.git("rev-parse", "origin/research/example"), self.base)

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
