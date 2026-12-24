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
  "ec2 describe-instance-types") case "$*" in *r7a.12xlarge*) echo "48 48 393216" ;; *) echo "8 8 32768" ;; esac ;;
  "ec2 describe-instances") case "$*" in *tag:qap-role*|*tag:qap-phase1*) echo "$LIVE" ;; esac ;;
  "ec2 describe-spot-price-history") ;;
  "service-quotas get-service-quota") echo 500 ;;
  "autoscaling describe-auto-scaling-groups") echo "${DESIRED:-0}" ;;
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

    def test_tail_survey(self):
        (self.repo / "coord").symlink_to(ROOT / "coord", target_is_directory=True)
        for name in ("qaplib/tai80b.dat", "infra/phase1/recipes/tai80b_hyper.par"):
            dest = self.repo / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, dest)
        (self.repo / "infra/phase1/bk.py").write_text(
            'import os, sys\nprint({"tai80b-hyper-frontier": "running", '
            '"tai80b-hyper-depth2": os.environ["PRIOR"]}.get(sys.argv[3], "none"))\n')
        spec = (ROOT / "infra/phase1/specs/tai80b-hyper-tail.spec").read_text()

        def dry_run(extra="", **overrides):
            (self.repo / "trial.spec").write_text(spec + "\n" + extra)
            env = dict(PATH=f"{self.repo}:{os.environ['PATH']}", HOME=str(self.repo),
                       TMPDIR=str(self.repo), PRIOR="finished", LIVE="", FAIL="")
            return subprocess.run(["bash", "infra/phase1/start.sh", "--yes", "--dry-run",
                                   "--spec", "trial.spec"], cwd=self.repo, env={**env, **overrides},
                                  capture_output=True, text=True, timeout=20)

        for changed in (dict(PRIOR="running"), dict(LIVE="i-example"), dict(DESIRED="1"),
                        dict(extra="VISIBILITY=public"), dict(extra="GUIDE=guide"),
                        dict(extra="UNITS='--budget 60'"), dict(extra="SAMPLE_BY=trial"),
                        dict(extra="SAMPLE=tail:tai80b-hyper-depth2:2:1:2")):
            with self.subTest(changed=changed):
                self.assertNotEqual(dry_run(**changed).returncode, 0)
                self.assertFalse((self.repo / "attempts").exists())
        result = dry_run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("--large-depth 2", result.stdout)
        attempt, = (self.repo / "attempts").read_text().splitlines()
        for option in ("--dry-run", "--private", "--run-slots 242", "--workers 10",
                       "--worker-slots 24", "--limit 1080", "--disk 150", "QAP_SAMPLE_SEED=20261224",
                       "QAP_FROM=tai80b-hyper-frontier", "QAP_SAMPLE=tail:tai80b-hyper-depth2:2:12:8:6:4:2"):
            self.assertIn(option, attempt)


if __name__ == "__main__":
    unittest.main()
