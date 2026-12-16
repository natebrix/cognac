#!/usr/bin/env python3
"""A run from before params version 2 (Dec 6, 2026), made under the params-v1 build and brought to main by
`qapctl params-v2` (coord/params_v1.py): what sko49-est-261204 needs before its pause can be resumed, dived again
or sampled (docs/next_runs.md, "The paused estimate and params version 2").

  python3 tests/params_v1_run_test.py [--v1 DIR] [--aws]     (make paramsv1run; about 4 minutes)

DIR is a checkout at git tag params-v1 with latest/bnbdrv built (git worktree add --detach DIR params-v1;
make -C DIR/latest); without --v1 the test makes one in a temporary directory and removes it after. --aws runs
it all on the AWS backend against a local moto server, as sko49-est-261204 is stored (boto3 and moto: run the
test with VENV/bin/python and pass --python VENV/bin/python).

Under the params-v1 build (its coord/ and its solver), nug18 under tests/par/v1/sko49_shape.par (sko49's eight
levels, the DNN bound and strong branching at depth 1, QPB below): run p is solved part-way and paused, its units
back and merged, and a dives run of it is run to the end, as sko49-est-261204 was (Dec 4-5). Then on main:
  1. coordinator, worker, resume and dives refuse p, whose params file is of version 1;
  2. a sampled run of p as it is (not converted), under an arm of version 2 with blocks of its own (the
     translation with one more), solves its sample to the end: coord/sample.py writes the arm's block count;
  3. qapctl params-v2 p --allow-legacy-state converts p, the version-1 files kept under runs/p/params-v1/; a second call has nothing
     to do;
  4. a dives run of the converted p ends with an estimate;
  5. p resumed ends with the totals of the serial solve under the translated file (nodes, fathoms, enumerated,
     Frank-Wolfe iterations) and with its nodes by block (the strategy breakdown): the statistics of the part
     solved under version 1 moved to the blocks that take the same nodes, version 1's depth-3-to-6 level split
     between two blocks.
"""
import argparse
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from coord_test import FAST, totals  # noqa: E402
import params_v1_to_v2 as pv  # noqa: E402

INST, OPT = "nug18", 1930
V1_PAR = os.path.join(ROOT, "tests", "par", "v1", "sko49_shape.par")


def breakdown(text):
    """the strategy breakdown's nodes row (the solver's RESULTS tables)"""
    m = re.search(r"^Strategy breakdown:.*?^nodes((?:\s+\d+)+)\s*$", text, re.S | re.M)
    return [int(x) for x in m.group(1).split()] if m else None


class Ctl:
    def __init__(self, py, be, tmp):
        self.py, self.be, self.tmp, self.procs = py, be, tmp, []

    def run(self, root, *a, wait=True, tag="ctl"):
        log = open(os.path.join(self.tmp, tag + ".log"), "a")
        p = subprocess.Popen([self.py, "-m", "coord.qapctl"] + list(a) + ["--backend", self.be], cwd=root,
                             stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        if wait:
            p.wait()
            return p
        self.procs.append(p)
        return p

    def out(self, tag):
        return open(os.path.join(self.tmp, tag + ".log")).read()

    def solve(self, root, run_id, tag, timeout=600):
        """its coordinator and one worker, to the end of the run"""
        ps = [self.run(root, "coordinator", run_id, "--poll", "0.3", wait=False, tag=f"{tag}-coord"),
              self.run(root, "worker", run_id, "--slots", "3", "--workdir", os.path.join(self.tmp, f"{tag}-w"),
                       wait=False, tag=f"{tag}-worker")]
        t0 = time.time()
        for p in ps:
            p.wait(timeout=max(1, timeout - (time.time() - t0)))
        return ps

    def cleanup(self):
        for p in self.procs:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)


def wait_for(cond, timeout, what):
    t_end = time.time() + timeout
    while time.time() < t_end:
        if cond():
            return
        time.sleep(0.2)
    raise RuntimeError(f"timed out: {what}")


def arm_file(v2_text, path):
    """the translation with one more block: the catch-all's values for depths 12-20 before it"""
    i = v2_text.rindex("[block ")
    last = v2_text[i:].split("\n")
    body = [l for l in last[1:] if l.strip() and not l.startswith("#")]
    extra = "[block deep]\nwhen = depth 12:20\n" + "\n".join(body) + "\n\n"
    with open(path, "w") as f:
        f.write(v2_text[:i] + extra + v2_text[i:])


def make_v1_tree(tmp):
    d = os.path.join(tmp, "v1tree")
    subprocess.run(["git", "fetch", "-q", "origin", "tag", "params-v1"], cwd=ROOT)
    subprocess.run(["git", "worktree", "add", "--detach", d, "params-v1"], cwd=ROOT, check=True,
                   capture_output=True)
    subprocess.run(["make", "-j8", "-C", os.path.join(d, "latest")], check=True, capture_output=True)
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--v1", help="a checkout at git tag params-v1 with latest/bnbdrv built")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--keep", action="store_true", help="keep the temporary directory (its logs)")
    ap.add_argument("--aws", action="store_true", help="the AWS backend, against a local moto server")
    a = ap.parse_args()
    from coord.backend import open_backend
    from coord.params_v1 import is_v2
    from coord.sample import strata_sizes
    tmp = tempfile.mkdtemp(prefix="params-v1-run-")
    made = None
    v1 = a.v1
    if not v1:
        v1 = made = make_v1_tree(tmp)
    v1 = os.path.abspath(v1)
    if not os.path.exists(os.path.join(v1, "latest", "bnbdrv")):
        sys.exit(f"{v1}/latest/bnbdrv: build it first (make -C {v1}/latest)")
    server = None
    if a.aws:
        # as tests/coord_test.py's aws scenarios: a moto server on a free port, the store's three services in it
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        server = subprocess.Popen([a.python, "-c", "from moto.server import ThreadedMotoServer; "
                                   f"s = ThreadedMotoServer(ip_address='127.0.0.1', port={port}); s.start(); "
                                   "import time; time.sleep(3600)"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        for k, v in (("AWS_ACCESS_KEY_ID", "test"), ("AWS_SECRET_ACCESS_KEY", "test"),
                     ("NO_PROXY", "127.0.0.1,localhost"), ("no_proxy", "127.0.0.1,localhost")):
            os.environ[k] = v
        os.environ.pop("AWS_CA_BUNDLE", None)
        be = f"aws:qaptest/pv1?region=eu-north-1&name=pv{int(time.time())}&endpoint=http://127.0.0.1:{port}"
    else:
        be = f"local:{os.path.join(tmp, 'store')}"
    b = open_backend(be)
    c = Ctl(a.python, be, tmp)
    if a.aws:
        c.run(ROOT, "aws-setup", tag="aws-setup")
    inst = os.path.join(ROOT, "qaplib", INST + ".dat")
    problems = []
    t_start = time.time()
    try:
        # the serial reference under the translated file, meanwhile
        v2_path = os.path.join(tmp, "translated.par")
        v2_text = pv.translate(V1_PAR)
        with open(v2_path, "w") as f:
            f.write(v2_text)
        ref_out = open(os.path.join(tmp, "serial.log"), "w")
        ref = subprocess.Popen([os.path.join(ROOT, "latest", "bnbdrv"), "-p", v2_path, "-u", str(OPT), inst],
                               cwd=os.path.join(ROOT, "latest"), stdout=ref_out, stderr=subprocess.STDOUT)

        # under params-v1: run p part-way, paused with its units merged; its dives run to the end
        c.run(v1, "init", "p", "--instance", inst, "--params", V1_PAR, "--ub", str(OPT), "--lease", "4", *FAST,
              tag="v1-init")
        pc = c.run(v1, "coordinator", "p", "--poll", "0.3", wait=False, tag="v1-coord")
        pw = c.run(v1, "worker", "p", "--slots", "3", "--workdir", os.path.join(tmp, "v1-w"), wait=False,
                   tag="v1-worker")
        wait_for(lambda: b.count_by_status("p").get("merged", 0) >= 60, 300, "60 units of p merged")
        c.run(v1, "pause", "p", tag="v1-pause")
        pw.send_signal(signal.SIGTERM)
        pw.wait(timeout=120)

        def settled():
            n = b.count_by_status("p")
            if any(n.get(k) for k in ("leased", "done", "returned", "failed")):
                return False
            meta = json.loads(b.get_bytes("runs/p/totals.json") or b"{}")
            return not b.units_merged_after("p", meta.get("last_seq", 0))
        wait_for(settled, 120, "p's units back and merged, its totals saved")
        os.killpg(pc.pid, signal.SIGKILL)
        pc.wait()
        queued = b.count_by_status("p").get("queued", 0)
        if not queued:
            raise RuntimeError(f"p was paused with nothing queued ({b.count_by_status('p')}): try a larger tree")
        c.run(v1, "dives", "p", "--as", "p-dives", "--dive-b", "a0.03", "--budget", "2", tag="v1-dives")
        c.solve(v1, "p-dives", "v1-dives")
        print(f"under params-v1: p paused with {queued} units queued, its dives run "
              f"{(b.get_run('p-dives') or {}).get('status')} ({time.time() - t_start:.0f} s)")

        # 1. main refuses the version-1 run until it is converted
        for cmd in (["coordinator", "p"], ["worker", "p", "--slots", "1"], ["resume", "p"],
                    ["dives", "p", "--as", "p-x"]):
            tag = "refuse-" + cmd[0]
            r = c.run(ROOT, *cmd, tag=tag)
            if r.returncode == 0 or "params version 1" not in c.out(tag):
                problems.append(f"main's qapctl {cmd[0]} did not refuse the version-1 run p ({tag}.log)")
        if b.get_run("p").get("status") != "paused":
            problems.append(f"p is {b.get_run('p').get('status')} after the refusals, not paused")

        # 2. a sampled run of p as it is, under an arm with a block more than the translation
        arm = os.path.join(tmp, "arm.par")
        arm_file(v2_text, arm)
        depths = {}
        for s in strata_sizes(b, "p-dives").values():
            depths[s["depth"]] = depths.get(s["depth"], 0) + 1
        plan = ",".join(f"{d}:3" for d, _ in sorted(depths.items(), key=lambda x: -x[1])[:2])
        sample = ["init", "s", "--instance", inst, "--params", arm, "--ub", str(OPT), "--lease", "4",
                  "--sample-from", "p", "--sample", plan, "--sample-by", "p-dives", *FAST]
        r = c.run(ROOT, *sample, tag="sample-refuse")
        if not r.returncode or "--allow-legacy-state" not in c.out("sample-refuse") or b.get_run("s"):
            problems.append("sample accepted an unbound legacy source (sample-refuse.log)")
        r = c.run(ROOT, *sample, "--allow-legacy-state", tag="sample-init")
        if r.returncode:
            problems.append("the sampled run of the version-1 p did not start (sample-init.log)")
        else:
            c.solve(ROOT, "s", "sample")
            st = b.get_run("s").get("status")
            res = (b.get_bytes("runs/s/results.txt") or b"").decode()
            bd = breakdown(res)
            if st != "finished" or bd is None or len(bd) != 10 or sum(bd) != (totals(res)[0] or (None,))[0]:
                problems.append(f"the sampled run of p: {st}, nodes by block {bd} against {totals(res)} "
                                "(10 blocks, summing to its nodes)")

        # 3. Old states have no problem ID. Require explicit trust before changing anything.
        totals_key = json.loads(b.get_bytes("runs/p/totals.json"))["totals_key"]
        original = b.get_bytes(totals_key)
        r = c.run(ROOT, "params-v2", "p", tag="convert-refuse")
        if not r.returncode or "--allow-legacy-state" not in c.out("convert-refuse") or b.get_bytes(totals_key) != original:
            problems.append("conversion accepted unbound legacy states (convert-refuse.log)")
        r = c.run(ROOT, "params-v2", "p", "--allow-legacy-state", tag="convert")
        log = c.out("convert")
        if r.returncode or "converted" not in log:
            problems.append("qapctl params-v2 p failed (convert.log)")
        if not is_v2(b.get_bytes("runs/p/params.par").decode()):
            problems.append("p's params.par is not of version 2 after the conversion")
        if b.get_bytes("runs/p/params-v1/params.par") != open(V1_PAR, "rb").read():
            problems.append("the version-1 params file is not kept under runs/p/params-v1/")
        conv = b.get_run("p").get("params_v2") or {}
        if conv.get("levels") != 8 or conv.get("blocks") != 9:
            problems.append(f"the run record's params_v2 says {conv}, not 8 levels to 9 blocks")
        from coord.common import SOLVER, solver_problem_id
        problem = solver_problem_id(SOLVER, inst)
        if conv.get("problem") != problem or not b.get_bytes(totals_key).splitlines()[1].endswith(
                f" problem {problem}".encode()):
            problems.append("wrong problem identity on conversion")
        c.run(ROOT, "params-v2", "p", tag="convert2")
        if "version 2 already" not in c.out("convert2"):
            problems.append("a second qapctl params-v2 p did not say it had nothing to do (convert2.log)")

        # 4. a dives run of the converted p, and its estimate
        c.run(ROOT, "dives", "p", "--as", "p-d2", "--dive-b", "a0.03", "--budget", "2", tag="dives2")
        c.solve(ROOT, "p-d2", "dives2")
        est_dir = os.path.join(tmp, "est")
        c.run(ROOT, "estimate", "p-d2", "--out", est_dir, tag="estimate")
        try:
            e = json.load(open(os.path.join(est_dir, "estimate.json")))
            if not e.get("total", {}).get("nodes"):
                problems.append(f"the converted p's dives gave no estimate: {e.get('total')}")
        except (OSError, ValueError) as ex:
            problems.append(f"no estimate from the converted p's dives run ({ex}; estimate.log)")

        # 5. p resumed to the end: the serial totals, and its nodes by block
        c.run(ROOT, "resume", "p", tag="resume")
        c.solve(ROOT, "p", "resume")
        ref.wait(timeout=600)
        ref_out.close()
        serial = open(os.path.join(tmp, "serial.log")).read()
        res = (b.get_bytes("runs/p/results.txt") or b"").decode()
        if b.get_run("p").get("status") != "finished":
            problems.append(f"p resumed is {b.get_run('p').get('status')}, not finished")
        if totals(res)[:2] != totals(serial)[:2]:
            problems.append(f"p's totals {totals(res)[:2]} are not the serial solve's {totals(serial)[:2]}")
        if breakdown(res) != breakdown(serial):
            problems.append(f"p's nodes by block {breakdown(res)} are not the serial solve's {breakdown(serial)}")
        print(f"p resumed on main: totals {totals(res)[:2]}, nodes by block {breakdown(res)}; "
              f"serial {totals(serial)[:2]}, {breakdown(serial)}")
    except (RuntimeError, subprocess.TimeoutExpired) as ex:
        problems.append(str(ex))
    finally:
        c.cleanup()
        if server:
            server.kill()
        if made:
            subprocess.run(["git", "worktree", "remove", "--force", made], cwd=ROOT, capture_output=True)
    for pb in problems:
        print("FAIL:", pb)
    print(("PASS" if not problems else "FAIL") + f": a run from before params version 2 on main "
          f"({time.time() - t_start:.0f} s; logs in {tmp})")
    if not problems and not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
