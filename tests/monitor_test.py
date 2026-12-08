"""The run monitor (infra/monitor/monitor.py): each tripwire opens once and clears once, after the
checks in a row it needs; the start and the tail of a run, a paused run and a stale status trip
nothing they should not; a run first seen and a run finished are noticed; the daily summary goes
once a day; the coordinator publishes when it started (coord/publish.py), which a restart changes.
Before a run's first status, from the coordinating instance's record (monitor/boot/): a launch is
noticed, a failed gate is emailed once with its steps, an instance silent for 20 minutes opens a
problem that clears, and the run's own checks take over once it is in the catalog; node.sh's boot()
writes the record the monitor reads (end to end, on the local backend).
  python3 tests/monitor_test.py
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "infra", "monitor"))
sys.path.insert(0, ROOT)
import monitor as M   # noqa: E402

T0 = datetime(2026, 12, 2, 11, 0, tzinfo=timezone.utc).timestamp()     # 3 am Pacific: before the summary
UP = T0 - 10 * 3600                                                      # the coordinator's start
RUN = "sko42-261202-base"
bad = 0


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def status(now, age=60, slots=71, leased=71, queued=50, waiting=0, wall=10 * 3600, up=None, st="running",
           disk=100.0, dead=0, cpu=1e6, capped=False, final=False):
    units = {"queued": queued, "leased": leased, "done": waiting, "merged": 1000}
    if dead:
        units["dead"] = dead
    return {"schema": 1, "run": RUN, "status": st, "final": final, "generated_at": iso(now - age),
            "started_at": iso(now - age - wall), "wall_s": wall, "instance": "sko42", "n": 42, "slots": slots,
            "units": units, "cpu_s": cpu, "nodes": {"evaluated": 5000, "open": 300},
            "coordinator": None if final else {"waiting": waiting, "capped": capped, "merged_per_min": 4.0,
                                               "finished_per_min": 6.0, "up_since": iso(up or UP)},
            "host": {"disk_free_gb": disk}}


def history(now, wall, rate, slots=71, every=300):
    """samples every 5 minutes up to now, merging rate * slots CPU seconds a second"""
    n = int(min(wall, 4 * 3600) // every)
    return [{"wall_s": wall - k * every, "cpu_s": 1e6 - k * every * rate * slots, "waiting": 0}
            for k in range(n, -1, -1)]


class Store:
    def __init__(self):
        self.d = {}

    def put(self, st, hist=None, catalog=None):
        self.d[f"public/runs/{st['run']}/status.json"] = json.dumps(st).encode()
        self.d[f"public/runs/{st['run']}/history.json"] = json.dumps(hist or []).encode()
        entry = {"run": st["run"], "instance": "sko42", "status": st["status"], "final": st["final"],
                 "started_at": st["started_at"], "slots": st["slots"], "nodes": 68312, "cpu_s": 1176912.0,
                 "wall_s": 36000.0, "incumbent": 15814}
        self.d["public/runs/index.json"] = json.dumps({"schema": 1, "runs": [entry] + (catalog or [])}).encode()

    def get(self, key):
        v = self.d.get(key)
        if isinstance(v, Exception):
            raise v
        return v

    def ls(self, prefix):
        if isinstance(self.d.get("ls:" + prefix), Exception):
            raise self.d["ls:" + prefix]
        return sorted(k for k in self.d if k.startswith(prefix))

    def boot(self, run, t, steps, ended=None, host="i-0a1"):
        """the coordinating instance's record (node.sh's boot(), launch.sh's at the launch), written at t"""
        self.d[f"monitor/boot/{run}.json"] = json.dumps({"schema": 1, "run": run, "host": host, "updated_at": iso(t),
                                                         "steps": steps, "ended": ended}).encode()


def steps(t0, *texts):
    """node.sh's steps.txt lines, a minute apart from t0"""
    return [f"{iso(t0 + 60 * k).replace('+00:00', 'Z')} {s}" for k, s in enumerate(texts)]


def expect(name, got, want):
    """got: the email or None; want: None (no email) or the words the subject and body must hold"""
    global bad
    ok = (got is None) if want is None else (got is not None and all(w in got[0] + "\n" + got[1] for w in want))
    ok = ok and (got is None or (len(got[0]) < 100 and got[0].isascii()))
    print(("ok   " if ok else "BAD  ") + name)
    if not ok:
        print("     " + ("(no email)" if got is None else got[0] + "\n     " + got[1].replace("\n", "\n     ")))
        bad += 1


def ok(name, cond, detail=""):
    global bad
    print(("ok   " if cond else "BAD  ") + name + ("" if cond else f": {detail}"))
    bad += not cond


def watched(store, now=T0):
    """the run watched once already, healthy, 5 minutes before now: its state"""
    store.put(status(now - 300), history(now - 300, 10 * 3600, 0.98))
    state = {}
    M.check(store.get, state, now - 300)
    return state


def aws_handler():
    """the Lambda handler on moto: S3 read, its state written and read back, the email through SNS (an SQS
    queue subscribed to the topic reads it); a second check says nothing. Skipped without boto3 and moto."""
    try:
        import boto3
        from moto import mock_aws
    except ImportError:
        print("skip the Lambda handler on moto (no boto3 and moto: python3 -m pip install boto3 moto)")
        return
    env = {"AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x", "AWS_DEFAULT_REGION": "eu-north-1"}
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    try:
        with mock_aws():
            s3, sns, sqs = (boto3.client(x, region_name="eu-north-1") for x in ("s3", "sns", "sqs"))
            bucket = "qap-coord-test-eu-north-1"
            s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": "eu-north-1"})
            topic = sns.create_topic(Name="qap-run-monitor")["TopicArn"]
            q = sqs.create_queue(QueueName="mail")["QueueUrl"]
            qarn = sqs.get_queue_attributes(QueueUrl=q, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
            sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=qarn)
            st = Store()
            now = datetime.now(timezone.utc).timestamp()
            st.put(status(now), history(now, 10 * 3600, 0.98))
            st.boot("sko49-261208", now, steps(now, "launched from the laptop: c7a.8xlarge, on-demand, at fabe7c54"))
            for k, v in st.d.items():
                s3.put_object(Bucket=bucket, Key=k, Body=v)
            os.environ.update({"BUCKET": bucket, "TOPIC_ARN": topic})
            r1, r2 = M.handler({}, None), M.handler({}, None)
            msgs = sqs.receive_message(QueueUrl=q, MaxNumberOfMessages=10).get("Messages", [])
            mail = [json.loads(m["Body"]) for m in msgs]
            state = json.loads(s3.get_object(Bucket=bucket, Key=M.STATE_KEY)["Body"].read())
            ok("the Lambda handler on moto: one email, its state kept, a second check silent",
               len(mail) == 1 and "now watching" in mail[0]["Subject"] and RUN in state["runs"]
               and r1["emailed"] and r2["emailed"] is None, (r1, r2, [m.get("Subject") for m in mail]))
            ok("  a launch's record listed and read (monitor/boot/)", r1.get("starting") == ["sko49-261208"]
               and "sko49-261208: starting, no status yet" in mail[0]["Message"], (r1, mail and mail[0]["Message"]))
            r3 = M.handler({"summary": True}, None)
            ok("  a summary on request", r3["emailed"] and "summary: 1 run going" in r3["emailed"], r3)
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for k in ("BUCKET", "TOPIC_ARN"):
            os.environ.pop(k, None)


def main():
    # a new run, then nothing to say
    s = Store()
    s.put(status(T0), history(T0, 10 * 3600, 0.98))
    state = {}
    expect("a run first seen is noticed", M.check(s.get, state, T0), ["watching", RUN, "now watching"])
    expect("then nothing while it runs well", M.check(s.get, state, T0 + 300), None)

    # idle slots: the third check in a row; then stale, which holds it; then both clear
    s = Store()
    state = watched(s)
    s.put(status(T0, leased=40), history(T0, 10 * 3600, 0.98))
    r = [M.check(s.get, state, T0 + k * 300) for k in range(3)]
    expect("idle slots: nothing on the first two checks", r[0] or r[1], None)
    expect("idle slots with units queued: the third check", r[2], ["PROBLEM", "40 units running on 71 slots, with 50 queued"])
    s.put(status(T0 + 1800, age=1500, leased=40), history(T0, 10 * 3600, 0.98))
    expect("a status 25 minutes old", M.check(s.get, state, T0 + 1800), ["PROBLEM", "no status for 25 minutes"])
    expect("stale, again: no second email", M.check(s.get, state, T0 + 2100), None)
    s.put(status(T0 + 2400), history(T0 + 2400, 10 * 3600, 0.98))
    got = M.check(s.get, state, T0 + 2400)
    expect("fresh again: stale clears", got, ["cleared", "no status for"])
    ok("  idle waits for a second clean check", got and "40 units running" not in got[1].split("Runs going")[0],
       got and got[1])
    expect("idle clears on the second clean check", M.check(s.get, state, T0 + 2700), ["cleared", "40 units running"])

    # idle: not at the start, not in the tail, not within the slots between units, not paused
    for name, kw in (("the first 30 minutes", {"wall": 1200}), ("the tail: nothing queued", {"queued": 0}),
                     ("3 slots between units", {"leased": 68}), ("a paused run", {"st": "paused"}),
                     ("a coordinator just restarted", {"up": T0 - 600})):
        s = Store()
        state = watched(s)
        s.put(status(T0, **{"leased": 40, **kw}), history(T0, kw.get("wall", 10 * 3600), 0.98))
        r = [M.check(s.get, state, T0 + k * 300) for k in range(4)]
        if "up" in kw:      # the restart itself is emailed; nothing after it
            r = r[1:]
        expect(f"idle slots: nothing in {name}", next((x for x in r if x), None), None)

    # behind: three checks in a row
    s = Store()
    state = watched(s)
    s.put(status(T0, waiting=150, capped=True), history(T0, 10 * 3600, 0.98))
    r = [M.check(s.get, state, T0 + k * 300) for k in range(3)]
    expect("behind: nothing on the first two checks", r[0] or r[1], None)
    expect("behind: the third", r[2], ["PROBLEM", "150 finished units waiting to merge", "ran out of time",
                                        "4.0 merged a minute"])

    # merged CPU: judged once the slots have all been running 90 minutes (CPU_FULL_S), on two checks
    def checks(s, state, start, n, rate, **kw):
        """n checks 5 minutes apart from start, the status fresh at each: the times that emailed, and the emails"""
        out = []
        for k in range(n):
            t = start + k * 300
            s.put(status(t, **kw), history(t, kw.get("wall", 10 * 3600), rate))
            got = M.check(s.get, state, t)
            if got:
                out.append((round((t - start) / 60), got))
        return out
    s = Store()
    state = watched(s)                       # full since T0 - 300
    got = checks(s, state, T0, 20, 0.5)
    ok("merged CPU at half the slots: emailed on the second check after 90 minutes full",
       [m for m, _ in got] == [90] and "36 CPU h merged in the last hour, with the 71 slots all running for 95 minutes"
       in got[0][1][1], [(m, e[0]) for m, e in got])
    s = Store()
    state = watched(s)
    got = checks(s, state, T0, 20, 0.85)
    ok("merged CPU at 85% of the slots: nothing", not got, [(m, e[0]) for m, e in got])
    # Dec 2, sko42: two hours of 12 units, one long depth-1 node each, nothing queued and little merged;
    # then the slots fill, the last hour's merged CPU still low: nothing, the check not yet judging it
    s = Store()
    state = watched(s)
    got = checks(s, state, T0, 24, 0.0, leased=12, queued=0, wall=2 * 3600)
    got += checks(s, state, T0 + 24 * 300, 12, 0.3, wall=4 * 3600)
    ok("merged CPU: nothing while the first long units fill the slots (sko42, Dec 2)", not got,
       [(m, e[0]) for m, e in got])
    # a spell of slots not all running starts the 90 minutes again
    s = Store()
    state = watched(s)
    got = checks(s, state, T0, 12, 0.5)
    got += checks(s, state, T0 + 3600, 1, 0.5, leased=40, queued=0)
    got += checks(s, state, T0 + 3900, 20, 0.5)
    ok("  slots not all running start the 90 minutes again", [m for m, _ in got] == [95],
       [(m, e[0]) for m, e in got])

    # a restart, dead units, the disk: the first check
    s = Store()
    state = watched(s)
    s.put(status(T0, up=T0 - 120), history(T0, 10 * 3600, 0.98))
    expect("a coordinator restart", M.check(s.get, state, T0), ["PROBLEM", "restarted at 2:58 am", "up since Dec 1"])
    expect("  once", M.check(s.get, state, T0 + 300), None)
    for name, kw, words in (("dead units", {"dead": 2}, ["2 dead unit(s)", "qapctl revive"]),
                            ("low disk", {"disk": 3.2}, ["3.2 GB of disk free"])):
        s = Store()
        state = watched(s)
        s.put(status(T0, **kw), history(T0, 10 * 3600, 0.98))
        expect(name, M.check(s.get, state, T0), ["PROBLEM"] + words)
        expect("  once", M.check(s.get, state, T0 + 300), None)

    # the run finishes: a notice with what to do, its open problems closed, the run dropped
    s = Store()
    state = watched(s)
    s.put(status(T0, disk=3.2), history(T0, 10 * 3600, 0.98))
    M.check(s.get, state, T0)
    s.put(status(T0 + 300, st="finished", final=True))
    got = M.check(s.get, state, T0 + 300)
    expect("a run finished", got, ["finished: 68,312 nodes", "327 h CPU", "collect.sh " + RUN, "open when it ended",
                                   "No runs going"])
    ok("  and is no longer watched", not state["runs"], state["runs"])

    # the catalog unreadable: the second check; readable again: cleared. A status unreadable likewise.
    s = Store()
    state = watched(s)
    s.d["public/runs/index.json"] = OSError("throttled")
    expect("the catalog unreadable once: nothing", M.check(s.get, state, T0), None)
    expect("twice: the monitor's own problem", M.check(s.get, state, T0 + 300), ["PROBLEM", "the monitor", "catalog"])
    s.put(status(T0 + 600), history(T0 + 600, 10 * 3600, 0.98))
    expect("readable again", M.check(s.get, state, T0 + 600), ["cleared", "catalog"])
    s.d[f"public/runs/{RUN}/status.json"] = OSError("AccessDenied")
    expect("a status unreadable once: nothing", M.check(s.get, state, T0 + 900), None)
    expect("  twice", M.check(s.get, state, T0 + 1200), ["PROBLEM", "could not be read: AccessDenied"])
    del s.d[f"public/runs/{RUN}/status.json"]
    got = M.check(s.get, state, T0 + 1500)
    ok("  missing: said so", got is None and "there is none" in state["runs"][RUN]["open"]["unreadable"]["text"],
       state["runs"][RUN]["open"])

    # before the first status: the coordinating instance's record (monitor/boot/; launch.sh, node.sh)
    def unpublished():
        s = Store()
        s.d["public/runs/index.json"] = json.dumps({"schema": 1, "runs": []}).encode()
        return s
    GATES = ("gates: bruteforce pass 54s resume pass 8s parallel pass 16s regression pass 6s dnncheck pass 59s "
             "coord FAIL 53s")
    START = ("start: run " + RUN + ", role all, host i-0a1", "machine: instance_type c7a.2xlarge",
             "toolchain: g++ (GCC) 11.5.0 Python 3.11.18", "build ok: fabe7c54")
    s, state = unpublished(), {}
    s.boot(RUN, T0, steps(T0, "launched from the laptop: c7a.2xlarge, on-demand, at fabe7c54"))
    got = M.check(s.get, state, T0, ls=s.ls)
    expect("a launch is noticed before its first status", got,
           [RUN + ": starting, no status yet: launched from the laptop: c7a.2xlarge", "Runs starting", "last word 1 minute"])
    ok("  without a link to a page it does not have yet", got and f"{M.SITE}/{RUN}" not in got[1], got and got[1])
    s.boot(RUN, T0 + 300, steps(T0 + 60, *START[:3]))
    expect("  then nothing while it builds", M.check(s.get, state, T0 + 300, ls=s.ls), None)
    s.boot(RUN, T0 + 900, steps(T0 + 60, *START, GATES, "a gate failed: stopping (out/gate_*.log)",
                                f"worker group qap-{RUN}: 0 instances", "end (exit 1)"), ended="exit 1")
    expect("a failed gate before the first status (Dec 7, sko42-261207)", M.check(s.get, state, T0 + 900, ls=s.ls),
           ["PROBLEM", "stopped before the first status (exit 1)", "coord FAIL 53s; a gate failed: stopping",
            "collect.sh " + RUN])
    expect("  once", M.check(s.get, state, T0 + 1200, ls=s.ls), None)
    got = M.check(s.get, state, T0 + 1500, ls=s.ls, summary=True)
    ok("  and no longer starting", got and "Runs starting" not in got[1] and "No runs going" in got[1], got and got[1])

    s, state = unpublished(), {}
    s.boot(RUN, T0, steps(T0, "launched from the laptop: c7a.2xlarge, on-demand, at fabe7c54"))
    M.check(s.get, state, T0, ls=s.ls)
    s.boot(RUN, T0 + 300, steps(T0 + 60, *START, GATES.replace("FAIL", "pass"),
                                "init: run " + RUN + " from recipes/sko42.sh, incumbent 15814, 71 slots: the frontier pass"))
    expect("a long init, the record written every 5 minutes: nothing", M.check(s.get, state, T0 + 600, ls=s.ls), None)
    expect("  19 minutes without a word: nothing", M.check(s.get, state, T0 + 300 + 1140, ls=s.ls), None)
    expect("  25 minutes: the instance is silent", M.check(s.get, state, T0 + 1800, ls=s.ls),
           ["PROBLEM", "no word from its coordinating instance for 25 minutes", "its last step: init: run"])
    expect("  once", M.check(s.get, state, T0 + 2100, ls=s.ls), None)
    s.put(status(T0 + 2400), history(T0 + 2400, 10 * 3600, 0.98))
    got = M.check(s.get, state, T0 + 2400, ls=s.ls)
    expect("the first status: the silence clears, the run's own checks take over", got,
           ["cleared", "no word from its coordinating instance", "now watching it"])
    ok("  and it is no longer starting", got and "Runs starting" not in got[1], got and got[1])
    s.boot(RUN, T0 + 2700, steps(T0 + 60, *START, "coordinator and worker (8 slots) running"))
    expect("  its record written as it runs: nothing", M.check(s.get, state, T0 + 2700, ls=s.ls), None)
    s.put(status(T0 + 3000), history(T0 + 3000, 10 * 3600, 0.98))
    s.boot(RUN, T0 + 3000, steps(T0 + 60, *START, "the run did not finish (worker 1, coordinator 1): see out/worker.log",
                                 "end (exit 1)"), ended="exit 1")
    expect("its instance stops with a failure after the first status", M.check(s.get, state, T0 + 3000, ls=s.ls),
           ["PROBLEM", "its coordinating instance stopped (exit 1): ", "the run did not finish"])
    s, state = Store(), {}
    state = watched(s)
    s.boot(RUN, T0, steps(T0, *START, "run " + RUN + " exists (running): resuming"), host="i-0b2")
    expect("a relaunch of a run in the catalog: no notice", M.check(s.get, state, T0, ls=s.ls), None)
    s.boot(RUN, T0 + 300, steps(T0, *START, "coordinator and worker (8 slots) running", "end (exit 0)"),
           ended="exit 0", host="i-0b2")
    expect("  a normal end: nothing", M.check(s.get, state, T0 + 300, ls=s.ls), None)

    s, state = unpublished(), {}
    s.boot(RUN, T0 - 1500, steps(T0 - 1500, *START))
    M.check(s.get, state, T0, ls=s.ls)
    expect("a silent launch 2 days on: closed, no longer watched", M.check(s.get, state, T0 - 1500 + 2 * 86400 + 60, ls=s.ls),
           ["cleared", "no longer watched", "no word from its coordinating instance"])
    s, state = unpublished(), {}
    s.boot(RUN, T0 - 3 * 86400, steps(T0 - 3 * 86400, *START), host="i-0old")
    expect("a record not written for 3 days: not read", M.check(s.get, state, T0, ls=s.ls), None)
    ok("  nor kept", not state.get("boots"), state.get("boots"))
    s.d["ls:monitor/boot/"] = OSError("AccessDenied")
    expect("the records of launches unreadable once: nothing", M.check(s.get, state, T0 + 300, ls=s.ls), None)
    expect("  twice: the monitor's own problem", M.check(s.get, state, T0 + 600, ls=s.ls),
           ["PROBLEM", "the monitor", "records of launches", "AccessDenied"])

    seven = datetime(2026, 12, 2, 15, 5, tzinfo=timezone.utc).timestamp()
    s, state = unpublished(), {}
    s.boot(RUN, seven - 600, steps(seven - 600, "launched from the laptop: c7a.2xlarge, on-demand, at fabe7c54"))
    M.check(s.get, state, seven - 600, ls=s.ls)
    s.boot(RUN, seven - 60, steps(seven - 540, *START))
    expect("the daily summary with a run starting", M.check(s.get, state, seven, ls=s.ls),
           ["summary: 0 runs going, 1 starting, all clear", "build ok: fabe7c54"])

    # node.sh's boot() writes the record the monitor reads, through bk.py (the local backend here)
    with tempfile.TemporaryDirectory() as d:
        funcs = subprocess.run(["sed", "-n", "/^boot() {/,/^}/p", os.path.join(ROOT, "infra", "phase1", "node.sh")],
                               capture_output=True, text=True).stdout

        def node(lines, ended="", role="all"):
            sh = (f'set -uo pipefail\nOUT={d}/out; RUN={RUN}; HOST=i-0e2e; ROLE={role}; ENDED="{ended}"; HAVE_BK=1; LOCAL=1\n'
                  f'TMPDIR={d}/tmp; PY={sys.executable}; BK=local:{d}/bk; mkdir -p "$OUT" "$TMPDIR"\n'
                  f'bk() {{ $PY {ROOT}/infra/phase1/bk.py "$BK" "$@"; }}\n{funcs}\n'
                  + "".join(f'echo "{x}" >> "$OUT/steps.txt"\n' for x in lines) + "boot\n")
            return subprocess.run(["bash", "-c", sh], capture_output=True, text=True)
        store = os.path.join(d, "bk", "store")

        def sget(key):
            p = os.path.join(store, key)
            return open(p, "rb").read() if os.path.exists(p) else None

        def sls(prefix):
            p = os.path.join(store, prefix)
            return [prefix + f for f in os.listdir(p)] if os.path.isdir(p) else []
        node(steps(T0, START[0])[:1], role="worker")
        ok("node.sh: a worker writes no record", not sls("monitor/boot/"), sls("monitor/boot/"))
        r = node(steps(T0, START[0]))
        state, now = {}, datetime.now(timezone.utc).timestamp()
        got = M.check(sget, state, now, ls=sls)
        ok("node.sh's record, read by the monitor: a launch noticed", r.returncode == 0 and got is not None
           and "starting, no status yet: start: run " + RUN in got[1], (r.stderr, got))
        r = node(steps(T0 + 60, *START[1:], GATES, "a gate failed: stopping (out/gate_*.log)", "end (exit 1)"),
                 ended="exit 1")
        got = M.check(sget, state, now + 60, ls=sls)
        ok("  its gate failure emailed", got is not None and "stopped before the first status (exit 1): " + GATES in got[1],
           (r.stderr, got))

    # the daily summary: once, at 7 am Pacific, while a run is going
    seven = datetime(2026, 12, 2, 15, 5, tzinfo=timezone.utc).timestamp()
    s = Store()
    state = watched(s)
    s.put(status(seven), history(seven, 10 * 3600, 0.98))
    expect("the daily summary", M.check(s.get, state, seven), ["summary: 1 run going, all clear", "71 units running"])
    expect("  once a day", M.check(s.get, state, seven + 300), None)
    expect("  not with no run going", M.check(Store().get, {}, seven), None)
    expect("  on request (setup.sh --test)", M.check(s.get, state, seven + 600, summary=True), ["summary: 1 run going", RUN])

    # Pacific time without a time zone database: the rule agrees with the database, at the changes too
    if M.PT is not None:
        for y in (2026, 2027, 2028):
            for t in range(int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp()),
                           int(datetime(y + 1, 1, 1, tzinfo=timezone.utc).timestamp()), 1800):
                if M.us_pacific_offset(t) * 3600 != datetime.fromtimestamp(t, M.PT).utcoffset().total_seconds():
                    ok(f"the Pacific rule at {datetime.fromtimestamp(t, timezone.utc)}", False)
                    break
            else:
                continue
            break
        else:
            ok("the Pacific rule matches the time zone database, 2026 to 2028, every half hour", True)

    # the coordinator publishes its start (coord/publish.py), and it is this process's
    from coord.publish import Publisher

    class C:
        up_since, units_merged = T0, 10

        def pace(self, counts):
            return {"waiting": 0}
    p = Publisher.__new__(Publisher)
    p.c, p.history = C(), []
    pace = p.pace({}, 100.0)
    ok("status.json's coordinator.up_since is the coordinator's start", M.parse(pace.get("up_since")) == T0, pace)

    # the command line, against a store on disk
    with tempfile.TemporaryDirectory() as d:
        s = Store()
        s.put(status(T0), history(T0, 10 * 3600, 0.98))
        for k, v in s.d.items():
            os.makedirs(os.path.dirname(os.path.join(d, k)), exist_ok=True)
            with open(os.path.join(d, k), "wb") as f:
                f.write(v)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "infra", "monitor", "monitor.py"), "--store", d,
                            "--state", os.path.join(d, "state.json")], capture_output=True, text=True)
        ok("the command line, against a store on disk", r.returncode == 0 and "Subject: [qap]" in r.stdout
           and RUN in r.stdout and os.path.exists(os.path.join(d, "state.json")), r.stdout + r.stderr)

    aws_handler()
    print("run monitor: all checks passed" if not bad else f"run monitor: {bad} check(s) failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
