# The run monitor

An AWS Lambda function, `qap-run-monitor`, that EventBridge runs every 5 minutes. It reads the run
catalog and each live run's public status (`public/runs/` in the run bucket, what `coord/publish.py`
writes every 5 minutes) and emails, through the SNS topic `qap-run-monitor`, when one of CLAUDE.md's
tripwires ("Watching a run", `docs/coordinator_throughput.md`) trips or clears. It is the primary
monitor from Dec 2, 2026. The GitHub workflow `.github/workflows/monitor.yml` stays as a slow backup:
GitHub ran its 15-minute schedule 2 to 4 times a day, a median 8 hours apart.

## What it checks

| key | trips when | checks in a row to email / to clear |
|---|---|---|
| stale | the newest status is more than 20 minutes old | 1 / 1 |
| disk | under 5 GB free on the coordinating host | 1 / 1 |
| dead | dead units (failed every attempt): the coordinator exits on them, so they also show as restarts | 1 / 1 |
| idle | fewer units running than slots (less a margin of max(2, slots/20) for the moment between one unit and the next) while units are queued | 3 / 2 |
| behind | more finished units waiting to merge than slots | 3 / 2 |
| cpu | merged CPU in the last hour under 80% of the slots, after the slots have all been running for 90 minutes | 2 / 2 |
| restart | the coordinator started since the last check (`status.json`'s `coordinator.up_since`) | emailed once |
| unreadable | a run's `status.json`, or the catalog, cannot be read | 2 / 1 |
| silent | before the run's first status: no word from its coordinating instance for 20 minutes | 1 / 1 |
| boot | the coordinating instance's `node.sh` ended with a failure (a gate, the build, init, a crash loop), before the first status or after it | emailed once |
| boots | the launches' records (`monitor/boot/`) cannot be listed or read | 2 / 1 |

While a status is stale, idle, behind and cpu are held as they were: the numbers are old. A paused run
is checked for stale, disk and dead only. Idle and cpu wait 30 minutes after a run or a coordinator
starts (workers booting), and idle never trips with nothing queued (the start of a run whose first
units are few and long, and the tail).

Merged CPU lags the work by a unit's length: a unit's CPU counts when it is merged. So cpu is judged
only once the slots have all been running for 90 minutes, check after check (the monitor keeps the
time, `full_since`): the hour, and a 20-minute unit with room. On Dec 2 it tripped without it: each
sko42 arm began with 12 units of one depth-1 node each, which strong branching made 0.5 to 2.2 CPU
hours long; the slots filled only as they returned, and the hour before was mostly their merges.

It also sends a notice when it first sees a run, and when a run it watched finishes or is stopped
(with the numbers, and the collect command). A problem is emailed once when it opens and once when it
clears. Each email lists the runs going and what is open on each. At 7 am Pacific, while a run is going,
a summary goes even with nothing to report. All of an email's news is in one email per check.

What it remembers between checks is `monitor/state.json` in the run bucket.

## Before the first status

A run publishes nothing until its coordinator starts, after `qapctl init`: the build, the gates and the
frontier pass, 15 minutes to hours (sko42's root with strong branching took 4 hours 52 minutes on Nov 24).
On Dec 7 all four arms of sko42-261207 stopped at their coord gate in that time, and nothing said so for
5 hours. So the coordinating instance keeps a record, `monitor/boot/RUN.json` in the run bucket:
`launch.sh` writes it at the launch ("launched from the laptop: TYPE, MARKET, at COMMIT"), and
`infra/phase1/node.sh` replaces it with its last 12 steps (`out/steps.txt`) at each step, every 5
minutes and at its end, with how it ended (`"ended": "exit 1"`; `"exit 0"` is a normal end). Workers
keep none. From the records the monitor sends a notice when it first sees a launch ("starting, no status
yet"), lists the launches not yet publishing under "Runs starting" with their last step, opens `silent`
when a record is 20 minutes old, and emails `boot` once when an instance ends with a failure, with its
last steps (the failed gate's line) and the collect command for its logs. Once the run is in the catalog
its own checks take over; a relaunch of a run in the catalog is not noticed, but its failure is
emailed. A record not written for 2 days is not read, and a silence still open then is closed. The
records stay in the bucket, a few hundred bytes a run.

## Setting it up

From the laptop, signed in (`aws sso login`), in the repository:

```
infra/monitor/setup.sh --email ADDRESS     # the first time: AWS emails ADDRESS a link to confirm
infra/monitor/setup.sh --test              # one check now, with the summary emailed
infra/monitor/setup.sh --status            # the subscription, the schedule, the alarms, the runs it watches
infra/monitor/setup.sh                     # after a change to monitor.py: deploys it
infra/monitor/setup.sh --remove            # takes it all down
```

Nothing is emailed until the subscription is confirmed (the link in AWS's "Subscription
Confirmation" email). The script creates the topic, a role for the function (read `public/runs/`,
read and write `monitor/`, list the bucket, publish to the topic, write its log), the function,
the 5-minute rule, and two CloudWatch alarms on the function, emailed to the same topic:
`qap-run-monitor-errors` (two failed checks in a row) and `qap-run-monitor-silent` (no check in 15
minutes). It runs one check before it schedules any. Cost: the function and the rule within the free
tiers; $0.20 a month for the alarms.

## What it cannot see

- **A run's init beyond its instance's steps.** Before the first status it has the coordinating
  instance's record (above), not the run's numbers: an init that is slow but alive is not a problem.
- **A launch from before Dec 8** (no record: `node.sh` and `launch.sh` wrote none).
- **Restarts of a coordinator from before Dec 2** (before `coordinator.up_since` was published). Their
  stale statuses still show.
- **The website.** It reads S3, not nathanbrixius.com.
- **A private run** (`--visibility private` publishes nothing). Its record lists it as starting for its
  whole length: a silent instance and a failed end are emailed, nothing else.

## Locally

`python3 infra/monitor/monitor.py --store DIR [--state FILE] [--summary]` runs a check against a
coordinator's local store (`local:DIR`'s `DIR/store`) and prints the email. `make monitor`
(`tests/monitor_test.py`) checks each tripwire, its timing and its clearing, the summary, the
Pacific-time rule, the launches' records (a launch noticed, a failed gate, a silent instance, the
catalog taking over; `node.sh`'s `boot()` writing the record the monitor reads), and, with boto3 and
moto installed, the Lambda handler on moto.
