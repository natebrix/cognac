"""Recover a collection missing only its readout, with local CLI stand-ins."""
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
RUN = "tai60b-next-base"
INCOMPLETE = f"2026-12-15T22:17:01Z {RUN}: UNKNOWN; collect INCOMPLETE: no readout\n"
RESULT = ("coordinator: 100 slots, 738 units, wall 13115.65 s, CPU 211506.84 s (x16.13), "
          "slots busy 15.7%, best objective 608215054")
PAGE = f"# {RUN}\n\n**COMPLETE**: solved, best objective 608215054\n\n## Results\n\n```\n{RESULT}\n```\n"


class CollectTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.run = self.repo / "infra/phase1/runs" / RUN
        self.run.mkdir(parents=True)
        for name in ("infra/phase1/collect.sh", "infra/phase1/finish.py", "tools/tree_check.py",
                     "experiments/admm_loop/early_rc/validation/gap_report.py",
                     "experiments/admm_loop/early_rc/late/live_report.py"):
            dest = self.repo / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, dest)
        self.verdict = self.run / "collect.txt"
        self.verdict.write_text(INCOMPLETE)
        (self.run / "status.json").write_text(json.dumps(dict(run=RUN, status="finished", incumbent=608215054)))
        (self.run / "results.txt").write_text(f"Nodes: 739 / 569 / 0\n\n{RESULT}\n")
        (self.run / "compare.txt").write_text("best objective     6.08215e+08\nPASS: the optimum\n")
        (self.run / "nodes.txt.gz").write_bytes(gzip.compress(b"node 0 - 1 2 - 1.05 D - - - 0.2\n"))
        self.export = self.repo / "custom exports" / RUN
        self.export.mkdir(parents=True)
        manifest = dict(run=RUN, status="finished", dnn_missing=0, units_without_nodes=0)
        (self.export / "manifest.json").write_text(json.dumps(manifest))
        (self.export / "dnn.txt.gz").write_bytes(gzip.compress(b"pid 1 depth 0 fixes - | first lb 1.05 | cut 0\n"))
        self.readout = self.run / "readout.md"
        self.stored = self.repo / "stored"
        self.stored.write_text(PAGE)
        (self.repo / "coord").mkdir()
        (self.repo / "coord/__init__.py").touch()
        (self.repo / "coord/qapctl.py").write_text("""
import os, pathlib, sys
assert sys.argv[1:3] == ["readout", os.environ["TEST_RUN"]]
with open("calls", "a") as log:
    print("readout", file=log)
path = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
if os.environ["MODE"] == "ok":
    path.write_bytes(pathlib.Path("stored").read_bytes())
else:
    # qapctl readout --save can log an exception and still exit 0 with an empty page.
    print("fixture: could not generate readout")
    path.write_text("")
    sys.exit(int(os.environ["MODE"]))
""")
        aws = self.repo / "aws"
        aws.write_text("""#!/bin/sh
set -eu
if [ "$1" = --region ]; then shift 2; fi
echo "$1 $2" >> calls
case "$1 $2" in
  "sts get-caller-identity") echo 123456789012 ;;
  "s3 cp") [ "$3" = --only-show-errors ]
           [ "$4" = "s3://qap-coord-123456789012-eu-north-1/runs/$TEST_RUN/readout.md" ]
           cp stored "$5" ;;
  *) exit 23 ;;
esac
""")
        aws.chmod(0o755)

    def collect(self, mode="0", success=True, auto=False):
        env = dict(PATH=f"{self.repo}:{os.environ['PATH']}", HOME=str(self.repo),
                   QAP_EXPORT_DIR=str(self.export.parent), MODE=mode, TEST_RUN=RUN)
        args = ["infra/phase1/finish.py", RUN] if auto else ["infra/phase1/collect.sh", RUN, "--readout-only"]
        proc = subprocess.run(args, cwd=self.repo, env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode == 0, success, proc.stdout + proc.stderr)
        if success:
            self.assertTrue(self.verdict.read_text().endswith(f" {RUN}: COMPLETE; collect complete\n"))
            self.assertEqual(self.readout.read_text(), PAGE)
        else:
            self.assertNotIn("COMPLETE; collect complete", self.verdict.read_text())
        return proc.stdout + proc.stderr

    def test_expired_python_sso_before_download(self):
        # CLI STS succeeds but the Python backend cannot fetch the trace.
        (self.repo / "infra/phase1/bk.py").write_text("""
import sys
assert sys.argv[2:] == ["kind", "tai60b-next-base"]
sys.exit("botocore.exceptions.TokenRetrievalError: Error when retrieving token from sso: "
         "Token has expired and refresh failed")
""")
        self.verdict.write_text(INCOMPLETE.replace("no readout", "no traces node trace"))
        before = self.verdict.read_text()
        trace = (self.export / "dnn.txt.gz").read_bytes()
        output = self.collect(auto=True, success=False)
        self.assertIn("aws sso login", output)
        self.assertIn("Python", output)
        self.assertNotIn("123456789012", output)
        self.assertEqual(self.verdict.read_text(), before)
        self.assertEqual((self.export / "dnn.txt.gz").read_bytes(), trace)
        self.assertEqual((self.repo / "calls").read_text().splitlines(), ["sts get-caller-identity"])

    def test_expiry_during_export_invalidates_old_success(self):
        self.verdict.write_text(f"previous {RUN}: COMPLETE; collect complete\n")
        (self.repo / "infra/phase1/bk.py").write_text("""
import sys
print("solve" if sys.argv[2]=="kind" else "none")
""")
        (self.repo / "aws").write_text("""#!/bin/sh
case "$*" in
    *"sts get-caller-identity"*) echo 123456789012 ;;
    *"s3 cp"*) exit 1 ;;
esac
""")
        (self.repo / "coord/qapctl.py").write_text("""
import sys
with open("calls", "a") as log:
    print(sys.argv[1], file=log)
sys.exit("botocore.exceptions.UnauthorizedSSOTokenError: expired")
""")
        output = self.collect(auto=True, success=False)
        self.assertIn("aws sso login", output)
        self.assertIn("INCOMPLETE: no traces", self.verdict.read_text())
        self.assertEqual((self.repo / "calls").read_text().splitlines(), ["export"])

    def test_regenerate_only(self):
        times = self.run / "collect_times.txt"
        times.write_text("collect took 9 s: traces 9 s\n")
        self.collect(mode="ok")
        self.assertEqual(times.read_text(), "collect took 9 s: traces 9 s\n")
        self.assertEqual((self.repo / "calls").read_text().splitlines(), ["sts get-caller-identity", "readout"])

    def test_finish_reuses_export_and_checks_tree(self):
        output = self.collect(auto=True)
        self.assertIn("duplicates 0, without a parent 0", output)
        self.assertIn("Checks passed.", output)
        self.assertEqual((self.repo / "calls").read_text().splitlines(),
                         ["sts get-caller-identity", "readout", "s3 cp"])

    def test_coordinator_fallback(self):
        for mode in ("0", "1"):
            with self.subTest(exit_code=mode):
                self.verdict.write_text(INCOMPLETE)
                self.readout.write_text("stale")
                (self.repo / "calls").write_text("")
                self.collect(mode=mode)
                self.assertEqual((self.repo / "calls").read_text().splitlines(),
                                 ["sts get-caller-identity", "readout", "s3 cp"])

    def test_reject_wrong_run_verdict_or_result(self):
        for field in (RUN, "**COMPLETE**: solved", "CPU 211506.84"):
            with self.subTest(field=field):
                self.verdict.write_text(INCOMPLETE)
                self.readout.write_text(PAGE)  # even a plausible local file cannot cover a failed retry
                self.stored.write_text(PAGE.replace(field, "other"))
                self.assertIn("fixture: could not generate readout", self.collect(success=False))

    def test_requires_an_otherwise_complete_collection(self):
        self.verdict.write_text(INCOMPLETE.replace("no readout", "no traces readout"))
        self.collect(mode="ok", success=False)
        self.verdict.write_text(INCOMPLETE)
        (self.export / "manifest.json").unlink()
        self.collect(mode="ok", success=False)


if __name__ == "__main__":
    unittest.main()
