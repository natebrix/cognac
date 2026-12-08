"""The run monitor (infra/monitor/README.md): an AWS Lambda function that EventBridge runs every 5
minutes. It reads the run catalog and each live run's public status (public/runs/ in the run
bucket, what coord/publish.py writes every 5 minutes) and emails, through an SNS topic, when one
of CLAUDE.md's tripwires ("Watching a run") trips or clears:

  stale    the newest status more than 20 minutes old
  disk     under 5 GB free on the coordinating host
  dead     dead units (failed every attempt): the coordinator exits on them, so they show as restarts
  idle     fewer units running than slots while units wait in the queue
  behind   more finished units waiting to merge than slots (the coordinator falls behind)
  cpu      merged CPU in the last hour under 80% of the slots, the slots all running for 90 minutes
  restart  a coordinator that started since the last check (status.json's coordinator.up_since)

and once each when it first sees a run, and when a run it watched finishes or is stopped. A
problem is emailed once when it opens and once when it clears; a daily summary goes at 7 am
Pacific while a run is going. What it remembers between checks is monitor/state.json in the
bucket. It reads public/runs/, which names no account, and monitor/.

Before a run's first status (its build, gates and init: hours, for a root with strong branching) it
reads the coordinating instance's record, monitor/boot/RUN.json: launch.sh writes it at the launch,
infra/phase1/node.sh at each step, every 5 minutes and at its end. From it:

  starting  a launch first seen (a notice)
  silent    no word from the instance for 20 minutes, before the run's first status
  boot      the instance's node.sh ended with a failure (a gate, the build, init, a crash loop), before
            the first status or after it; emailed once, with its last steps

The GitHub workflow .github/workflows/monitor.yml is the slow backup: GitHub ran its 15-minute
schedule 2 to 4 times a day (Nov 2026).

Locally, against a coordinator's local store (prints the email, sends nothing):
  python3 infra/monitor/monitor.py --store DIR [--state FILE] [--summary]
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

STALE_S = 1200            # CLAUDE.md: the newest status more than 20 minutes old
LOW_DISK_GB = 5
CPU_FRACTION = 0.8        # merged CPU an hour "well below" the slots
SETTLE_S = 1800           # a run, or a coordinator, younger than this: workers still starting
# merged CPU lags the work by a unit's length (a unit's CPU counts when it is merged), so it is judged
# only once the slots have all been running this long, by the monitor's own checks: the hour, and the
# unit's 20 minutes with room. sko42-261202's first units, one depth-1 node each with strong branching,
# ran 0.5 to 2.2 CPU hours, and the slots filled only as they returned (Dec 2).
CPU_FULL_S = 5400
SUMMARY_HOUR = 7          # Pacific
# checks in a row a condition must hold before it is emailed, and clean checks before it clears
NEED = {"idle": 3, "behind": 3, "cpu": 2, "unreadable": 2, "catalog": 2, "boots": 2}
CLEAR = {"idle": 2, "behind": 2, "cpu": 2}
SITE = os.environ.get("SITE", "https://nathanbrixius.com/projects/qap")
NOT_LIVE = ("finished", "stopped")
BOOT = "monitor/boot/"    # the coordinating instances' records (launch.sh, node.sh)
BOOT_PAST_S = 2 * 86400   # a record not written for 2 days is of a launch long over: not read
# node.sh's steps that say nothing of where it is
QUIET = ("worker group ", "left the worker group", "leaving the worker group", "end (")

try:
    from zoneinfo import ZoneInfo
    PT = ZoneInfo("America/Los_Angeles")
except Exception:                       # no time zone database (Lambda's images may have none): the rule below
    PT = None


def us_pacific_offset(t):
    """hours from UTC in Pacific time at epoch t: daylight time from 2 am on the second Sunday of March
    to 2 am on the first Sunday of November"""
    y = datetime.fromtimestamp(t, timezone.utc).year

    def sunday(month, n):
        first = datetime(y, month, 1).weekday()            # Monday 0
        return 1 + (6 - first) % 7 + 7 * (n - 1)
    start = datetime(y, 3, sunday(3, 2), 10, tzinfo=timezone.utc).timestamp()     # 2 am PST
    end = datetime(y, 11, sunday(11, 1), 9, tzinfo=timezone.utc).timestamp()      # 2 am PDT
    return -7 if start <= t < end else -8


def local(t):
    """epoch t as a Pacific datetime"""
    return datetime.fromtimestamp(t, PT or timezone(timedelta(hours=us_pacific_offset(t))))


def parse(iso):
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def pt(t, day=False):
    """an epoch time in Pacific: '11:05 am', or 'Dec 2, 11:05 am'"""
    d = local(t)
    s = d.strftime("%I:%M %p").lstrip("0").lower()
    return (d.strftime("%b ") + str(d.day) + ", " + s) if day else s


def ago(s):
    m = max(1, round(s / 60))
    return f"{m} minute{'s' if m != 1 else ''}" if s < 7200 else f"{s / 3600:.1f} hours"


def hours(s):
    return f"{s / 3600:,.1f} h" if s < 360000 else f"{s / 3600:,.0f} h"


def is_live(entry):
    return not entry.get("final") and entry.get("status") not in NOT_LIVE


def cpu_rate(history, span=3600):
    """CPU seconds merged a second over the last span seconds of history.json (CPU hours an hour), or None"""
    if not history:
        return None
    h1 = history[-1]
    for h0 in reversed(history[:-1]):
        dt = h1["wall_s"] - h0["wall_s"]
        if dt >= span:
            return (h1["cpu_s"] - h0["cpu_s"]) / dt
    return None


def conditions(st, history, now, ent=None):
    """the tripwires a run's status.json and history.json trip now: {key: text}, and the keys whose
    numbers are too old to judge (held as they were). ent, the run's monitor state, keeps full_since:
    since when the slots have all been running, check after check."""
    c, hold = {}, set()
    age = now - (parse(st.get("generated_at")) or 0)
    if age > STALE_S:
        c["stale"] = f"no status for {ago(age)} (the coordinator publishes every 5 minutes)"
    disk = (st.get("host") or {}).get("disk_free_gb")
    if disk is not None and disk < LOW_DISK_GB:
        c["disk"] = f"{disk} GB of disk free on the coordinating host"
    units = st.get("units") or {}
    if units.get("dead"):
        c["dead"] = (f"{units['dead']} dead unit(s): the coordinator exits on them; find why, then "
                     f"qapctl revive")
    if "stale" in c:
        return c, {"idle", "behind", "cpu"}       # the numbers are old: judge them when it publishes again
    if st.get("status") != "running":
        if ent is not None:
            ent.pop("full_since", None)
        return c, hold                            # paused: idle slots are expected
    slots = st.get("slots") or 0
    leased, queued = units.get("leased", 0), units.get("queued", 0)
    co = st.get("coordinator") or {}
    up = parse(co.get("up_since"))
    settled = (st.get("wall_s") or 0) > SETTLE_S and (up is None or now - up > SETTLE_S)
    room = max(2, slots // 20)                    # slots between one unit and the next at any moment
    if ent is not None:
        if leased + room >= slots:
            ent.setdefault("full_since", now)
        else:
            ent.pop("full_since", None)
    full_for = now - ent["full_since"] if ent is not None and "full_since" in ent else 0
    if settled and queued > 0 and leased + room < slots:
        c["idle"] = f"{leased} units running on {slots} slots, with {queued} queued"
    waiting = co.get("waiting")
    if waiting is not None and slots and waiting > slots:
        rates = (("merged a minute", co.get("merged_per_min")), ("finished a minute", co.get("finished_per_min")))
        pace = ", ".join(f"{v} {k}" for k, v in rates if v is not None)
        c["behind"] = (f"{waiting} finished units waiting to merge, more than the {slots} slots"
                       + (f" ({pace})" if pace else "") + ("; the last merge round ran out of time" if co.get("capped") else ""))
    rate = cpu_rate(history)
    if settled and full_for >= CPU_FULL_S and rate is not None and slots and rate < CPU_FRACTION * slots:
        c["cpu"] = (f"{rate:.0f} CPU h merged in the last hour, with the {slots} slots all running for "
                    f"{ago(full_for)}")
    return c, hold


def step(ent, conds, hold, now):
    """open and clear an entity's problems (a run's, or the monitor's own) from this check's conditions"""
    events = []
    streak, calm, opened = ent.setdefault("streak", {}), ent.setdefault("calm", {}), ent.setdefault("open", {})
    for k, text in conds.items():
        streak[k] = streak.get(k, 0) + 1
        calm.pop(k, None)
        if k in opened:
            opened[k]["text"] = text
        elif streak[k] >= NEED.get(k, 1):
            opened[k] = {"since": now, "text": text}
            events.append(("open", k, text))
    for k in [k for k in streak if k not in conds and k not in hold]:
        del streak[k]
    for k in [k for k in opened if k not in conds and k not in hold]:
        calm[k] = calm.get(k, 0) + 1
        if calm[k] >= CLEAR.get(k, 1):
            p = opened.pop(k)
            del calm[k]
            events.append(("clear", k, f"{p['text']} (from {pt(p['since'])}, {ago(now - p['since'])})"))
    return events


def line(st, now):
    """one run in a sentence: where it stands"""
    if st is None:
        return "status unreadable"
    u = st.get("units") or {}
    co = st.get("coordinator") or {}
    age = now - (parse(st.get("generated_at")) or 0)
    n = st.get("nodes") or {}
    return (f"{st.get('status')}, status {ago(age)} old; {u.get('leased', 0)} units running on {st.get('slots')} slots, "
            f"{u.get('queued', 0)} queued, {co.get('waiting', 0)} waiting to merge; {hours(st.get('cpu_s') or 0)} CPU, "
            f"{n.get('evaluated', 0):,} nodes, {n.get('open', 0):,} open; up {hours(st.get('wall_s') or 0)}")


def last_steps(rec, n=1):
    """the last n steps of an instance's record that say where it is, without their times"""
    got = []
    for s in reversed(rec.get("steps") or []):
        t, _, text = s.partition(" ")
        text = text if parse(t) is not None else s
        if text.startswith(QUIET):
            continue
        got.append(text)
        if len(got) == n:
            break
    return "; ".join(reversed(got)) or "no step yet"


def read_boots(get, ls):
    """the coordinating instances' records under BOOT: {run: record}; raises if they cannot be listed or read"""
    recs = {}
    for key in ls(BOOT):
        if key.endswith(".json"):
            raw = get(key)
            if raw:
                rec = json.loads(raw)
                recs[rec.get("run") or key[len(BOOT):-5]] = rec
    return recs


def boot_check(recs, boots, entries, now):
    """the records of launches: (events, the launches not yet publishing {run: (record, its state)}).
    boots is the monitor's state of each, by run: the instance it is of (a relaunch is another), when
    first seen, whether its run has been in the catalog, whether its failure was emailed."""
    out, starting = [], {}
    for run, rec in sorted(recs.items()):
        upd = parse(rec.get("updated_at"))
        if upd is None or now - upd > BOOT_PAST_S:
            continue
        b = boots.get(run)
        fresh = b is None or b.get("host") != rec.get("host")
        if fresh:
            b = boots[run] = {"host": rec.get("host"), "first_seen": now}
        if run in entries:                # in the catalog: the coordinator publishes, the run's checks take over
            b["published"] = True
        ended = rec.get("ended")
        if ended or b.get("published"):
            out += [(k, run, key, t) for k, key, t in step(b, {}, set(), now)]    # an open silence clears
            if ended:
                b["ended"] = ended
            if ended and ended != "exit 0" and not b.get("reported"):
                b["reported"] = True
                out.append(("open", run, "boot",
                            f"its coordinating instance stopped{'' if b.get('published') else ' before the first status'} "
                            f"({ended}): {last_steps(rec, 2)}. Its logs: infra/phase1/collect.sh {run}"))
            continue
        if fresh:
            out.append(("note", run, "starting", f"starting, no status yet: {last_steps(rec)}"))
        conds = {}
        if now - upd > STALE_S:
            conds["silent"] = (f"no word from its coordinating instance for {ago(now - upd)}, before the first status; "
                               f"its last step: {last_steps(rec)}. Its logs: infra/phase1/collect.sh {run}")
        out += [(k, run, key, t) for k, key, t in step(b, conds, set(), now)]
        starting[run] = (rec, b)
    for run in [r for r in boots if r not in recs or now - (parse(recs[r].get("updated_at")) or 0) > BOOT_PAST_S]:
        left = "; ".join(p["text"] for p in boots.pop(run).get("open", {}).values())    # its record gone, or long over
        if left:
            out.append(("clear", run, "silent", f"no longer watched (its record is gone or 2 days old); open: {left}"))
    return out, starting


def check(get, state, now, summary=False, ls=None):
    """one check. get(key) returns an object's bytes, None if there is none, and raises if it cannot be
    read; ls(prefix), the keys under prefix (None: no launch records read). Returns the email (subject,
    body) or None; state is updated in place."""
    state.setdefault("schema", 1)
    runs = state.setdefault("runs", {})
    mon = state.setdefault("monitor", {})
    out = []                                    # (kind, run, key, text); run None: the monitor itself
    try:
        cat = json.loads(get("public/runs/index.json") or b'{"runs": []}')["runs"]
        mon_conds = {}
    except Exception as e:
        cat, mon_conds = None, {"catalog": f"the run catalog (public/runs/index.json) could not be read: {e!r}"}
    recs = None
    if ls is not None:
        try:
            recs = read_boots(get, ls)
        except Exception as e:
            mon_conds["boots"] = f"the records of launches ({BOOT}) could not be read: {e!r}"
    out += [(k, None, key, t) for k, key, t in step(mon, mon_conds, set(), now)]
    statuses, starting = {}, {}
    if cat is not None:
        entries = {e["run"]: e for e in cat if e.get("run")}
        for run, e in entries.items():
            if not is_live(e):
                continue
            ent = runs.get(run)
            if ent is None:
                ent = runs[run] = {"first_seen": now}
                out.append(("note", run, "watching", f"now watching it: {e.get('instance')}, {e.get('slots')} slots"
                            + (f", started {pt(parse(e['started_at']), day=True)}" if parse(e.get("started_at")) else "")))
            try:
                raw = get(f"public/runs/{run}/status.json")
                if raw is None:
                    raise FileNotFoundError("there is none")
                st = json.loads(raw)
                hist = json.loads(get(f"public/runs/{run}/history.json") or b"[]")
            except Exception as ex:
                statuses[run] = None
                conds = {"unreadable": f"its status could not be read: {ex}"}
                hold = set(ent.get("open", {})) | set(ent.get("streak", {}))    # judged again once it reads
            else:
                statuses[run] = st
                conds, hold = conditions(st, hist, now, ent)
                up = (st.get("coordinator") or {}).get("up_since")
                if up and ent.get("up_since") and up != ent["up_since"]:
                    out.append(("open", run, "restart", f"the coordinator restarted at {pt(parse(up))} "
                                f"(the one before had been up since {pt(parse(ent['up_since']), day=True)})"))
                if up:
                    ent["up_since"] = up
            out += [(k, run, key, t) for k, key, t in step(ent, conds, hold, now)]
        for run in [r for r in runs if r not in entries or not is_live(entries[r])]:
            ent = runs.pop(run)
            e = entries.get(run)
            left = "; ".join(p["text"] for p in ent.get("open", {}).values())
            if e is None:
                out.append(("note", run, "gone", "no longer in the run catalog (unpublished)"))
            else:
                inc = e.get("incumbent")
                out.append(("note", run, e.get("status") or "over",
                            f"{e.get('status')}: {e.get('nodes', 0):,} nodes, {hours(e.get('cpu_s') or 0)} CPU, "
                            f"{hours(e.get('wall_s') or 0)} wall" + (f", incumbent {inc:g}" if inc is not None else "")
                            + (". Collect it: infra/phase1/collect.sh " + run if e.get("status") == "finished" else "")))
            if left:
                out.append(("clear", run, "over", f"open when it ended: {left}"))
        if recs is not None:              # judged only against a catalog read: it says which runs publish
            ev, starting = boot_check(recs, state.setdefault("boots", {}), entries, now)
            out += ev
    day = local(now)
    if day.hour >= SUMMARY_HOUR and state.get("summary_day") != day.date().isoformat():
        state["summary_day"] = day.date().isoformat()
        summary = summary or bool(runs) or bool(starting)
    if not out and not summary:
        return None
    return compose(out, runs, statuses, now, summary, starting)


BOOT_KEYS = ("starting", "silent", "boot")    # a launch's events: its run has no page before its first status


def compose(out, runs, statuses, now, summary, starting=None):
    starting = starting or {}
    def name(run):
        return run or "the monitor"
    opens = [o for o in out if o[0] == "open"]
    clears = [o for o in out if o[0] == "clear"]
    notes = [o for o in out if o[0] == "note"]
    first = (opens or clears or notes or [None])[0]
    if first is None:
        nopen = sum(len(e.get("open", {})) for e in runs.values())
        nopen += sum(len(b.get("open", {})) for _, b in starting.values())
        subject = (f"summary: {len(runs)} run{'s' if len(runs) != 1 else ''} going, "
                   + (f"{len(starting)} starting, " if starting else "")
                   + (f"{nopen} problem{'s' if nopen != 1 else ''} open" if nopen else "all clear"))
    else:
        kind, run, key, text = first
        subject = ({"open": "PROBLEM: ", "clear": "cleared: "}.get(kind, "") + f"{name(run)}: {text}")
        more = len(out) - 1
        if more:
            subject = f"{subject[:70]} (+{more} more)"
    subject = ("[qap] " + subject).encode("ascii", "replace").decode()
    subject = subject if len(subject) < 100 else subject[:96] + "..."
    body = []
    for title, group in (("New problems", opens), ("Cleared", clears), ("Notices", notes)):
        if group:
            body.append(title)
            for _, run, key, text in group:
                body.append(f"- {name(run)}: {text}")
                if run and key not in BOOT_KEYS:
                    body.append(f"  {SITE}/{run}")
            body.append("")
    if runs:
        body.append(f"Runs going ({pt(now)} Pacific)")
        for run, ent in sorted(runs.items()):
            body.append(f"- {run}: {line(statuses.get(run), now)}")
            for key, p in ent.get("open", {}).items():
                body.append(f"    open since {pt(p['since'])}: {p['text']}")
        body.append("")
    if starting:
        body.append("Runs starting, no status yet (monitor/boot/: the coordinating instance's steps)")
        for run, (rec, b) in sorted(starting.items()):
            age = now - (parse(rec.get("updated_at")) or now)
            body.append(f"- {run}: {last_steps(rec)} (first seen {pt(b['first_seen'])}; last word {ago(age)} ago)")
            for key, p in b.get("open", {}).items():
                body.append(f"    open since {pt(p['since'])}: {p['text']}")
        body.append("")
    if not runs and not starting:
        body.append("No runs going.")
        body.append("")
    if opens:
        body.append('CLAUDE.md, "Watching a run": find the cause the same day, in the code and the coordinator\'s log '
                    "(infra/phase1/collect.sh RUN). Relaunch a coordinator only with infra/phase1/relaunch.sh RUN.")
        body.append("")
    body.append("-- the run monitor (infra/monitor/, AWS Lambda qap-run-monitor, every 5 minutes)")
    return subject, "\n".join(body)


# ------------------------------------------------------------------ AWS
def handler(event, context):
    import boto3
    from botocore.exceptions import ClientError
    s3, sns = boto3.client("s3"), boto3.client("sns")
    bucket, topic = os.environ["BUCKET"], os.environ["TOPIC_ARN"]

    def get(key):
        try:
            return s3.get_object(Bucket=bucket, Key=key)["Body"].read()
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise

    def ls(prefix):
        keys = []
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix):
            keys += [o["Key"] for o in page.get("Contents", [])]
        return keys

    raw = get(STATE_KEY)                          # raises if unreadable: never start over by mistake
    state = json.loads(raw) if raw else {}
    mail = check(get, state, time.time(), summary=bool((event or {}).get("summary")), ls=ls)
    if mail:
        sns.publish(TopicArn=topic, Subject=mail[0], Message=mail[1])
    s3.put_object(Bucket=bucket, Key=STATE_KEY, Body=json.dumps(state, indent=1).encode(),
                  ContentType="application/json")
    return {"emailed": mail[0] if mail else None, "runs": sorted(state.get("runs", {})),
            "starting": sorted(r for r, b in state.get("boots", {}).items() if not b.get("published") and not b.get("ended"))}


STATE_KEY = "monitor/state.json"


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="the run monitor against a local store: prints the email")
    ap.add_argument("--store", required=True, help="a coordinator's local store (its keys are paths under it)")
    ap.add_argument("--state", help="the monitor's state file (default: none kept)")
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args(argv)

    def get(key):
        p = os.path.join(a.store, key)
        if not os.path.exists(p):
            return None
        with open(p, "rb") as f:
            return f.read()

    def ls(prefix):
        d = os.path.join(a.store, prefix)
        return [prefix + f for f in sorted(os.listdir(d))] if os.path.isdir(d) else []

    state = {}
    if a.state and os.path.exists(a.state):
        with open(a.state) as f:
            state = json.load(f)
    mail = check(get, state, time.time(), summary=a.summary, ls=ls)
    if a.state:
        with open(a.state, "w") as f:
            json.dump(state, f, indent=1)
    print("(no email)" if not mail else f"Subject: {mail[0]}\n\n{mail[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
