"""The run monitor (infra/monitor/monitor.py): each tripwire opens once and clears once, after the
checks in a row it needs; the start and the tail of a run, a paused run and a stale status trip
nothing they should not; a run first seen and a run finished are noticed; the daily summary goes
once a day; the coordinator publishes when it started (coord/publish.py), which a restart changes.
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
