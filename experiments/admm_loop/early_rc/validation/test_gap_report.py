"""Offline checks for gap_report.py. Run with python3 -I test_gap_report.py."""
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def probe(depth, best, hit, cpu):
    # Neither the returned lb nor the later cutoff is the one used for the test.
    return (f"pid 1 depth {depth} fixes | first lb 10001 retry 1 rlb 9700 frozen_it 110 "
            f"frozen_ready 1 frozen_best {best} frozen_gl 9800 frozen_visits 200 "
            f"frozen_hit {hit} frozen_cpu {cpu} frozen_cutoff 10000 | cut 0 | cutoff 9600\n")


class GapReportTest(unittest.TestCase):
    def report(self, trace, *flags):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dnn.txt.gz"
            with gzip.open(path, "wt") as out:
                out.write(trace)
            return subprocess.run([sys.executable, "-I", Path(__file__).with_name("gap_report.py"), path, *flags],
                                  capture_output=True, text=True)

    def test_threshold_and_totals(self):
        run = self.report(probe(3, 9995, 1, .5) + probe(3, 9994, 0, .25)
                          + probe(4, 9993, 1, 1) + probe(4, "-inf", 0, 2))
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = [line.split() for line in run.stdout.splitlines()[-3:]]
        self.assertEqual(rows[0], ["3", "2", "1", "1", "0.750000", "0", "1", "0", "0.250000"])
        self.assertEqual(rows[2], ["total", "4", "2", "2", "3.750000", "1", "2", "1", "1.250000"])

    def test_no_first_probe(self):
        old = "pid 1 depth 4 fixes | first lb 9900 | cut 0 | cutoff 9700\n"
        self.assertIn("No frozen probes", self.report(old).stdout)
        self.assertEqual(self.report(old, "--if-present").stdout, "")

    def test_incomplete_probe(self):
        run = self.report(probe(3, 9994, 1, 1).replace(" frozen_cutoff 10000", ""))
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("DNN line 1", run.stderr)


if __name__ == "__main__":
    unittest.main()
