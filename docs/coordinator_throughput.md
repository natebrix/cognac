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

## Merging in a run's tail (Dec 15)

The Dec 1 fix took the full reads out of a merge, and wil50-261126's coordinator then merged 8 times what
its workers finished. Two later runs, with more slots and shorter units, outran it in their tails, and the
merge profile added on Dec 1 (the status line's round by part) said where its time went from the logs alone.
Times are Pacific.

- **tai60b-261205** (260 slots, 600 s units, 64,925 units for 99,947 nodes), Dec 5, 1:25 to 3:32 pm: 65
  merge rounds in a row ran out of time. The workers finished 300 to 340 units a minute and the coordinator
  merged 245 to 285; the units waiting grew to 6,884 and the units running fell from 256 to 111. Slots sat
  idle with units waiting to merge and nothing queued for about 286 slot-hours, 26% of the run's 1,088 CPU h
  (an upper bound on what the merging cost: some of it is the tree's own tail).
- **tho40-261210** (295 slots), Dec 10, 4:17 to 5:04 pm, its last 47 minutes: 18 rounds ran out of time,
  and the units running fell to 56 to 98 while only done units waited and nothing was queued: a capped round
  stops the steal, and done units refill nothing. One round under a 60 s budget ran 218 s, 158 s of it in
  the save, which the budget did not count. About 90 slot-hours idle with units waiting (1.6% of the run).

**The cause: a merge was a chain of round trips, one after another.** Per merged unit, from the profiles of
115 rounds of tai60b-261205, tho40-261210 and sko49-est-261204 (the three agree within a few ms):

| part | per unit | what it is |
|---|---|---|
| save | 95-100 ms | 4 S3 deletes, one key each: the unit's input, checkpoint, checkpoint trace, output |
| fetch | 26 ms | the S3 read of the unit's output |
| mark | 13 ms | the sequence number, then the ledger row's read and conditional write |
| split | 2.7-3.4 s a returned unit | 6 round trips a unit made from its open nodes, about 50 of them in a tail |

The calls were counted on a nug17 run through the coordinator (a counting backend): a done unit is 4 round
trips; a returned unit 3 more for its split (split.json read, the queued count, split.json written) and 6 for
each unit made (the existence check, the state file, the ledger row, the message, the `sent_at` read and
write); the save 4 deletes a unit. In a tail, fewer than reserve x slots units are queued, so `plan_split`
makes a unit of each open node: about 50 units for a returned one. At tai60b's tail mix (about 7 returned
and 320 done units a minute) that was about 65 s of merging a minute: the coordinator could not keep up.

**What changed** (coord/coordinator.py, coord/warm.py, coord/backend.py):

- The merged units' state files are deleted 1,000 keys to a request (`delete_many`, S3's DeleteObjects,
  which `purge-states` and `unpublish` already used), and so are the parent states the cleanup deletes
  (one cleanup of tai60b-261205 deleted 1,238 of them one at a time, in 43 s). DeleteObjects answers
  HTTP 200 even when it fails some keys, listing them in its response: `delete_many` returns them, the
  cleanup logs them and leaves them for its next pass, and `purge-states` says so and exits 1.
- A split's units are written side by side on 16 threads (`merge_threads` in the run's config), each
  unit's own calls in their order (state file, ledger row; then the messages, the priority unit's first).
  The existence check runs only when split.json was there already (a replay): split.json is written before
  any of its units, and the ledger write is conditional regardless. The messages go out side by side only
  to SQS, whose standard queues keep no order; the local backend's queue hands out messages in the order
  they came, so there they are sent one after another in their order, as before (sent side by side, they
  changed which units a laptop's workers ran first).
- The outputs are read up to 32 units ahead of their merges (`merge_prefetch`), in the merge rounds and in a
  restarted coordinator's replay. An attempt's output never changes once the worker has recorded it, so the
  read made ahead is the one the merge would make; a unit whose mark fails drops it, and a failed read is
  made again in line.
- The marks are as they were: one at a time, each with the next sequence number. The sequence, the
  exactly-once merge and the replay are unchanged, and the save still follows every merge of its round.
- The DynamoDB and SQS clients keep 64 connections, as the S3 client did.

**Measured** (`tests/merge_bench.py`): the local backend with each call sleeping for its AWS round trip
(those above), one merge round over a store of finished units, today's coordinator against the one before.
The merges left the same totals and the same units, node for node (the same digest, which hashes the totals'
counters and each unit made: its id, open nodes, lane and input state):

| store | before | after |
|---|---|---|
| 1,514 done units (nug17, frontier depth 2) | 139 ms a unit (save 98 ms) | 15 ms a unit |
| 98 units, 13 returned that made 322 units (nug20, depth 1, 2 s units) | 34.4 s; split 1.6 s a returned unit | 4.0 s; split 0.19 s |
| 98 units, 66 returned that made 566 units (nug20, depth 1, 0.3 s units) | 52.8 s; split 0.59 s | 11.1 s; split 0.14 s |

At tai60b's tail mix that is about 7 s of merging a minute instead of 65. The marks are now most of a
done unit's merge (13 of its 15 ms), and a ceiling of about 4,000 done units a minute.

`tests/coord_test.py` (every scenario, local and moto), `guide_test`, `node_trace_test` and `sample_test` pass.
`dives_test --flow` passes too, but its flow steps race with the workers, in code this change does not touch:
a paused solve's workers take its queued units until their next look at the run, every 10 s, and nug17's
tree has 2 to 4 s of work left at the 6 s pause, so now and then it closes during the pause. The flow then
ends with the solve finished (no estimate), or in the decision step the worker waited an hour for its solve
to run again, though that solve had already finished (`qapctl worker --follow` waited for `running`, and the
solve with nothing open goes from resumed to finished between two of its looks; since Dec 16 the worker
exits when the solve has finished, and the decision step checks that it does). Here it showed on the
changed coordinator only: 3 flows before the local queue's order was kept, 1 decision step after. Run
alternately before and after this change, 16 flows and 17 decision steps all passed, with the same units
left queued at the pause (34 to 41 in one hour, 76 to 100 in another: the machine's speed moves the margin).
The decision step has a race of its own too: twice in about 20 runs with this change (none in 9 without it,
too few to tell apart) its last pilot dives unit merged in the same tick as the dives run's last units, so
the run finished before a check saw the whole pilot (some dives units of nug17's small tree end in under a
second; the test's 8 s units are there to avoid it). A dives run merges as before: no read ahead, nothing
split, nothing of its own deleted.

**Not changed, and why:**

- *The steal while rounds run out of time.* tho40-261210's tail shows the gate should look at the returned
  units left waiting, not at the cap: done units refill nothing. With the deletes out of the save, rounds
  should rarely be capped; if capped rounds come back, this is the next change.
- *Marks side by side, split.json's read skipped in a first merge, bigger units in a tail.* The coordinator
  has room without them; each changes more than it would buy now.

**The collect** has no timings in its records, so how long it takes, and where, is not known. Its estimate
from the round trips: a finished `--trace` run's export reads every merged unit's traces from the laptop, at
least 2 S3 reads a unit (about 105,000 for tho40-261210), each a transatlantic round trip, then the readout
reads every unit of the ledger again. `collect.sh` now writes its time by step to
`runs/RUN/collect_times.txt` (`collect.txt` stays its one-line verdict, which `research/triangle-slack`'s
`finish.py` reads whole). Once a large run's collect shows the export is the bulk, the next change is to make
the export on the coordinating instance at the run's end, in the region, and have the collect fetch its
three files.
