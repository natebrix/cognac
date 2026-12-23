"""Exercise start.sh with local stand-ins for AWS, launch.sh and git."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ARMS = ["trial-base", "trial-fast"]


class StartTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        for name in ("infra/phase1/start.sh", "infra/phase1/objstep.py", "qaplib/nug12.dat"):
            dest = self.repo / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, dest)
        (self.repo / "base.par").write_text("ship.bits = 64\n")
        (self.repo / "fast.par").write_text("ship.bits = 32\n")
        (self.repo / "trial.spec").write_text(
            'PROBLEM=nug12\nRUN=trial\nARMS="base=base.par fast=fast.par"\n')
        (self.repo / "boto3.py").touch()
        (self.repo / "infra/phase1/bk.py").write_text('import os; print(os.environ["STATUS"])\n')
        self.script("aws", """
case "$3 $4" in
  "sts get-caller-identity") echo arn:aws:sts::000000000000:assumed-role/AWSReservedSSO_Test/local ;;
  "ec2 describe-instance-types") echo "8 8 32768" ;;
  "ec2 describe-instances") case "$*" in *tag:qap-role*) echo "$LIVE" ;; esac ;;
  "ec2 describe-spot-price-history") ;;
  "service-quotas get-service-quota") echo 500 ;;
  "autoscaling describe-auto-scaling-groups") echo 0 ;;
  *) exit 2 ;;
esac
""")
        self.script("git", """
case "$1" in
  rev-parse) echo 0123abcd ;;
  branch) echo origin/test ;;
  diff|ls-files) ;;
  add|commit|push) echo "$*" >> git.log ;;
  *) exit 2 ;;
esac
""")
        self.script("infra/phase1/launch.sh", """
echo "$*" >> attempts
case " $FAIL " in *" $1 "*) exit 7 ;; esac
""")
        (self.repo / "git.log").touch()

    def script(self, name, body):
        path = self.repo / name
        path.write_text("#!/bin/bash\n" + body)
        path.chmod(0o755)

    def check_launch(self, fail=(), mode="new", dry=False):
        args = ["--spec", "trial.spec"] if mode == "new" else ["nug12", "--run", "trial"]
        runs = ARMS if mode == "new" else ["trial"]
        env = dict(PATH=f"{self.repo}:{os.environ['PATH']}", HOME=str(self.repo),
                   TMPDIR=str(self.repo), STATUS="none" if mode == "new" else "running",
                   LIVE="i-example" if mode == "add" else "", FAIL=" ".join(fail))
        if dry:
            args.append("--dry-run")
        result = subprocess.run(["bash", "infra/phase1/start.sh", "--yes", *args], cwd=self.repo,
                                env=env, capture_output=True, text=True, timeout=20)
        output = result.stdout + result.stderr
        self.assertTrue((self.repo / "attempts").exists(), output)
        attempts = (self.repo / "attempts").read_text().splitlines()
        self.assertEqual([line.split()[0] for line in attempts], runs)
        self.assertTrue(all(("--dry-run" in line) == dry for line in attempts))
        self.assertTrue(all(("--worker-only" in line) == (mode == "add") for line in attempts))
        self.assertEqual(result.returncode, int(bool(fail)), output)
        if fail:
            self.assertIn("failed for " + " ".join(fail), result.stderr)
        launched = [run for run in runs if run not in fail and not dry]
        self.assertEqual([line.split()[2] for line in output.splitlines()
                          if line.startswith("Next: infra/phase1/collect.sh ")], launched)
        log = (self.repo / "git.log").read_text().splitlines()
        if launched and mode != "add":
            self.assertEqual([line.split()[0] for line in log], ["add", "commit", "push"])
            paths = [f"infra/phase1/runs/{run}" for run in launched]
            self.assertEqual(log[0].split()[2:], paths)
            self.assertEqual(log[1].split(" -- ")[1].split(), paths)
        else:
            self.assertFalse(log)
        if dry:
            self.assertFalse((self.repo / "infra/phase1/runs").exists())

    def test_success(self):
        self.check_launch()

    def test_failed_first_arm(self):
        self.check_launch(fail=["trial-base"])

    def test_failed_last_arm(self):
        self.check_launch(fail=["trial-fast"])

    def test_all_failed(self):
        self.check_launch(fail=ARMS)

    def test_failed_resume(self):
        self.check_launch(fail=["trial"], mode="resume")

    def test_resume(self):
        self.check_launch(mode="resume")

    def test_worker_only(self):
        self.check_launch(mode="add")

    def test_failed_worker_only(self):
        self.check_launch(fail=["trial"], mode="add")

    def test_dry_run(self):
        self.check_launch(dry=True)

    def test_failed_dry_run(self):
        self.check_launch(fail=["trial-fast"], dry=True)


if __name__ == "__main__":
    unittest.main()
