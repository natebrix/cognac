# The coordinator's throughput, and wil50-261126's night of Nov 30 (Dec 1)

On Nov 30 the coordinator of wil50-261126 merged finished units more slowly than its 263 slots
finished them. The backlog grew all day. In the evening the coordinator crashed on the query that
made it slow, and nobody was watching. It was found by hand at 9:33 pm Pacific, fixed (aa23a6a4,
deployed as 2b81342a, now tagged `archive/deploy/wil50-261126`) and relaunched by 10 pm. This note is the record:
what happened, why, what was wrong in how it was run, and what changed.

Times are Pacific. The measurements are from the coordinator's log and the run's public status.

## What happened

The coordinator merges finished units in rounds. Each round merged every finished unit and then
wrote the status, so a round's length is the time between two statuses.

| round began (Nov 30) | units waiting (done + returned) | queued | round |
|---|---|---|---|
| 5:02 am | 851 | 1,549 | 72 min |
| 6:15 am | 1,046 | 1,275 | 84 min |
| 7:39 am | 1,267 | 932 | 101 min |
| 9:20 am | 1,488 | 543 | 120 min |
| 11:20 am | 2,086 | 475 | 148 min |
| 1:48 pm | | | 178 min |

- Merges ran at 12.6 to 12.8 a minute (4.7 s each, up from 4.1 s in the early morning). Workers
  finished 14.8 to 17.6 units a minute. Merged CPU fell from about 263 CPU h an hour to about 217.
- 1:38 pm: the recommendation was to leave the coordinator alone, and the check-ins were told to
  expect status gaps of hours.
- 4:34 to 4:55 pm: Nathan asked three times whether this was safe. The answer was to do nothing.
- 7:33 pm: a check-in found no status for 2 h 47 min, called it expected, and scheduled the next
  check-in for 7:31 am.
- 7:59 pm: the coordinator exited on a DynamoDB `InternalServerError` and node.sh restarted it on
  the same code (restart 1 of 5; after 5 it sets the worker group to 0).
- 9:33 pm: Nathan saw 4.8 hours without a status. The log tail he fetched had the traceback.
- 10:00 pm: the fixed coordinator resumed. The workers were protected from scale-in first, since
  terminating the old coordinator runs its exit handler, which sets the group to 0.
- Its first status came at 11:28 pm: the replay and about 2,000 waiting units in one round of 88
  minutes. Then 11:46 pm, and every 5 minutes after. From 12:01 to 5:54 am it merged 261 CPU h an
  hour, the fleet's full rate. Open nodes read 37,294 at 11:28 pm, against 5,397 at 4:46 pm: the
  returned units' frontiers had been waiting unmerged, uncounted.

## The cause

At each merge of a returned unit, `_make_units` asked how many units were queued, and the
answer came from `count_by_status`, which reads every unit of the run: about 90,000 DynamoDB items
at each merge, growing with the run. That was most of a merge's 4.7 s (a replay of the same merges,
which skips it, ran about 6 a second), it was why a merge got slower as the run grew, and it was the
query that failed at 7:59 pm. The fix counts the queued units on the status index (`count_status`,
a COUNT query on the `queued` partition).

The same full read was also in every tick (`tick` called `count_by_status` for the status), and
it still is on wil50-261126, which runs 2b81342a. The scale test below caught it on Dec 1.

## What was wrong in how it was run

1. **A symptom was taken for a constant.** 4.7 s to merge one unit was out of all proportion to the
   work, and it rose as the table grew: the signature of a step that reads the whole table. Finding
   where the time went was put off until after the run, and the costs and benefits were weighed with
   "I don't know how the 4.7 s splits". Reading the merge path would have found the line within the
   hour, at no risk to the run.
2. **The fix was priced without its cause.** The remedy was assumed to be a parallel merge, risky
   and hours of testing. It was a two-line change the existing tests covered.
3. **Degradation redefined normal.** The stall rule was relaxed because the coordinator had slowed,
   when the slowdown was the finding, and the check-ins could no longer see a stall (the signals
   they kept needed the laptop). Then a 12-hour window went unwatched over a coordinator known to be
   getting worse.
4. **Unease was answered with reassurance.** Nathan was skeptical, he said without a logical basis.
   The basis was there: the coordinator holds the run's state and sets the fleet's size, and its load
   was growing without bound. The answer was the store's durability and a check of the time limit,
   a risk he had already handled (he had chosen 200 h, not the 72 h default).

## The principle

Look freely and touch carefully. Looking costs a run nothing: reading code and logs, profiling,
asking for a log tail. Touching a run costs something: a patch, a relaunch. So an anomaly on the
coordinator, the one machine that holds the run's state, gets a cause the same day, and only the
decision to act on it is weighed. Make touching cheap in advance (a scripted relaunch), so that the
evidence decides, not the fear of the operation.

The tripwires that now always mean "find the cause" on a run:

- the newest status more than 20 minutes old (the coordinator publishes every 5);
- fewer units running than slots;
- merged CPU an hour well below the fleet's slots;
- the units waiting to merge growing round after round;
- any coordinator restart in `steps.txt`.

A slower coordinator is never a reason to relax one of them.

## What changed (Dec 1)

- **aa23a6a4 (2b81342a for wil50):** the queued count on the status index, not by reading every unit.
- **The tick reads nothing that grows with the run.** Counts by status are COUNT queries on the
  status index for every status but merged; merged comes from the coordinator's own totals
  (`Coordinator.counts`). The parent-state cleanup (`warm.gc`, every 10 minutes) still reads every
  unit (40 to 60 s a round on Nov 30): see below.
- **A merge round has a time budget** (`--merge-budget`, 60 s, in the run's config; a run made
  before Dec 1 takes 60 too): what is left waits for the next tick, so the status, the lease repair
  and the public status keep their cadence however many units wait. The round merges the returned
  units first, since their open nodes are the queue's next work, while a done unit only adds to the
  totals. A capped round is logged. A round merges one unit at least, whatever reading the lists cost
  (the `capped` test's first version found rounds that spent their budget on the reads and merged
  nothing, a stall).
- **No steal while merge rounds run out of time.** The returned units waiting will refill the queue.
  A steal then only adds to what waits, and early returns could arrive at up to 263 per 5 minutes
  (about 53 a minute).
- **The pace is published.** The coordinator's status line and `status.json` carry `coordinator`:
  units waiting to merge, units merged and finished a minute since the last sample, the last merge
  round and whether its budget cut it short. The run page (brixius-web) shows it in the live line,
  "Coordinator behind" in the warning color when a round was capped or more units wait than slots.
- **Tests** (`tests/coord_test.py`): `capped` (a budget of 1 ms: one unit a tick, the serial
  totals); `scale` and `awsscale`: finished units wait, 20,000 copies of a merged unit join the
  table (2,000 on moto), and one tick must merge what waits without reading a copy. On moto,
  DynamoDB must evaluate fewer items than the copies. On aa23a6a4 the tick read all of them.
- **`infra/phase1/relaunch.sh RUN`** protects the workers, terminates the coordinating instance,
  resumes the run with `start.sh`, watches the new coordinator's steps and removes the protection,
  stopping with the workers protected if anything is off.
- **`start.sh` on a resume:** the default worker count is the group's instances (the quota's room
  counts only new ones; on Dec 1 it offered 0 and warned the quota had no room for the 4 already running), the default limit is the one the
  run was launched with, and the record (`launches.tsv`) is committed and pushed.

## The open items, closed (Dec 1)

Measured on the relaunched coordinator's log (`infra/phase1/runs/wil50-261126/hosts/i-0230fc0b9031aa779/`,
2b81342a, 10 pm Nov 30 to 12:26 pm Dec 1):

| | measured |
|---|---|
| replay at its start | 13,557 units in 11.1 minutes, 20 a second |
| the backlog's round (11:35 to 11:45 pm) | 3,494 units in 10.4 minutes at most: 336 a minute, 0.18 s a merge |
| units merged, the rest of the run | 30,337 in 12.6 hours, 40 a minute (the workers' rate; merging kept up) |
| a tick (status lines) | every 40 s at the median, 45 s at the 90th percentile: the full read of the counts |
| the parent-state cleanup | 76 times, a median 30 s, at most 265 s |
| the tree publish | 149 times, a median 2.8 s; 386 s for the first after the restart (every shard) |

- **Profile a merge: done, and kept.** A merge took 0.18 s once the full read was gone, so the
  coordinator merged about 8 times what the workers finished in the tail (336 against 40 a minute),
  and about 20 times what they finished on Nov 30 (15 to 18). The status line now gives the last
  merge round by part (marking units merged, fetching their output, adding it, writing new units,
  saving the totals) and the last tick by part (merge, repair, counts, status, cleanup, publish), and
  `status.json` carries both, so the next run says where its time goes.
- **The parent-state cleanup: fixed.** It skipped merged units but read them all: it reads the units
  not yet merged now, a status at a time on the index. The `scale` test runs it too, against the copies
  (the code before read all 20,000).
- **The restart policy: fixed.** node.sh counts only exits in a row, each within 30 minutes of the
  coordinator's start: 5 such, or 20 in all, stop the run as before (a crash loop merges nothing),
  while a coordinator that ran longer starts the count afresh. A watchdog stops a coordinator whose
  log has been silent for an hour, measured from its own start at the earliest, and the loop restarts
  it. A healthy one logs every few minutes (rounds stop at the merge budget), and a restarted one's
  tree rebuild now logs every 20,000 units read. `tests/node_restart_test.sh` (`make node-restart`)
  runs the loop against a stand-in coordinator: a crash loop, spaced exits, a silent one, an old log.
- **Fewer solver slots on the coordinator, bigger units in the tail: not needed.** The coordinator
  ran 7 solver slots on its 8 cores throughout, and merged at 336 a minute against the workers' 15 to
  40. Freeing its slots would cost 7 of 263 (2.7%) for headroom it does not use. Bigger units would
  cut merges the coordinator has room for. The pace on the run page (behind, waiting, merged and
  finished a minute) and the tick's profile in the log are the signal to revisit both.
- **The time limit: 240 hours for a new run** (wil50-261126 was launched with 240), and a relaunch
  takes the run's own. The limit caps only a fleet whose run stopped getting anywhere unseen. A
  finished run ends its own group, a crash loop stops the run, and a silent coordinator is restarted.
  What is left is a run that goes on but gets nowhere, which the tripwires above catch within hours.
  A spec sets its own (sko49-est: 36).

## The run monitor (Dec 2)

The stall check this night needed was a GitHub workflow every 15 minutes, but GitHub ran that
schedule 2 to 4 times a day, a median 8 hours apart, in the old repository and in this one. The run
monitor (`infra/monitor/`) now does it in AWS: a Lambda every 5 minutes reads each live run's public
status and emails when one of the tripwires above trips or clears, including a coordinator restart,
which the coordinator now publishes (`status.json`'s `coordinator.up_since`). Nov 30's coordinator
published neither its backlog nor its start, but its stale statuses alone (72 minutes apart by 5 am,
then longer) would have been emailed before 6 am.
