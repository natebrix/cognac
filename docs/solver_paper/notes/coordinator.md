# The distributed implementation: coordinator, workers, store (for the paper's "computational grid" section)

Read-only survey of `/home/user/cognac` (main, 851e1122; the checkout is shallow, one commit, so the
commit hashes that run records name could not be checked against history here). Nothing was run
against AWS. Tags: **[code]** read in the source, **[doc]** stated in a repository document,
**[record]** read in a committed run record (`infra/phase1/runs/RUN/`), **[thesis]**
`docs/sources/nb_thesis.txt`, **[computed]** my arithmetic on those numbers, **[inferred]** my reading,
not stated anywhere. Times of day are Pacific (PST, UTC-8, all dates are Nov-Dec 2026); the records
themselves are in UTC. The S3 bucket is written `qap-coord-ACCT-eu-north-1`.

---

## 1. Architecture

### 1.1 In one paragraph

One sequential solver binary (`latest/bnbdrv`) does all the branch and bound. A run is cut into
**units**: a unit is a file of open nodes that one solver process resumes, works on depth-first for a
CPU budget, and writes back with whatever nodes are still open. A **queue** hands units to workers, a
**ledger** (a database table, one row per unit) records who holds each unit and what became of it, and
an object **store** holds every file. A single **coordinator** process adds each finished unit's
statistics to the run totals exactly once and cuts returned open nodes into new units. The coordinator
and the workers never talk to each other directly: "Nothing listens on the instance: everything goes
through the store" [doc, `infra/phase1/README.md:12-13`]. Any process can die at any time
[doc, `coord/README.md:3-7`; code, `coord/coordinator.py:1-3`].

### 1.2 The unit of work

- **What it is.** "A unit is a state file holding some open nodes (consecutive in stack order, so
  siblings, which share a parent's warm start and cut pool, stay together) plus a ledger row"
  [doc, `coord/README.md:101-105`]. The state file is the solver's own checkpoint format (open nodes,
  incumbent, root bound, all statistics, each open node's parent's Frank-Wolfe point at full precision)
  [doc, `RUNNING.md:257-266`]. A unit's input file has zero statistics, so what comes back is that
  unit's own count [code, `coord/worker.py:23-24`].
- **The first units.** `qapctl init` runs a "frontier pass" on the coordinating machine: the root (or a
  given subtree root) is bounded and branched to `--frontier-depth` (0 in the record runs), and its
  children become the first units [code, `coord/coordinator.py:681-737`, `740-777`]. tho40-261122
  started with 12 units, wil50-261126 with 15 [record, each coordinator host's `out/steps.txt`].
- **How a worker runs one.** `bnbdrv -p PARAMS -u INC -U inc.txt -r in.state -o out.state -t BUDGET
  -k CKPT instance`, one thread, in its own directory [code, `coord/worker.py:274-302`, `225-235`].
  The solver exits 0 when the unit's subtree is closed ("done") or 3 when the budget ran out or it was
  signalled, with its open nodes in `out.state` ("returned") [code, `coord/worker.py:379-388`].
- **The budget (grain size).** `--budget`: "CPU s a unit may run before it returns its open nodes,
  default 1800" [code, `coord/qapctl.py:56-65`, `124`]. The record runs used 1200 s (20 minutes):
  `--budget 1200 --target-unit-cpu 1200 --steal-after 300 --checkpoint-every 60 --ckpt-upload 300
  --trace` [code, `infra/phase1/start.sh:238`; record, `runs/tho40-261122/recipe.sh`,
  `runs/wil50-261126/recipe.sh`]. A unit cannot stop inside a node, so a unit holding one long node
  (a strong-branching "firing" at depth 1 ran up to 13.5 hours) runs past its budget
  [code comment, `coord/worker.py:284-287`].
- **How returned nodes are cut again** (`plan_split`, [code, `coord/common.py:93-105`]): the nodes'
  CPU is estimated from the run's mean CPU per node at each depth so far (60 s where there is no data);
  the number of new units is the larger of (estimated CPU / `target_unit_cpu`) and what is needed to
  bring the queue back to `reserve x slots` units (reserve 2), at most one unit per node; chunks are
  consecutive in stack order. The split sizes are stored (`split.json`) before the units are created and
  child ids are `parent.k`, so a coordinator that crashes mid-split recreates exactly the same units
  [code, `coord/coordinator.py:254-291`].
- **What a worker returns** [code, `coord/worker.py:400-430`]: `out.state` (open nodes plus the unit's
  statistics: node, fathom and enumeration counts, FW iterations, per-level tables, CPU time, and the
  best solution it found), `solver.log`, `result.json` (wall, CPU, exit code, worker name, CPU model),
  and with `--trace` a line per node (`nodes.txt`) and per DNN solve (`trace.txt`). Files go to the store
  before the ledger row changes ("the store is the truth", line 410).
- **Realized grain** [computed from `results.txt` of each run: CPU / units merged]: tho40-261122
  24,460,549 s / 60,793 units = 402 CPU s and 45 nodes a unit; wil50-261126 108,423,880 / 157,418 =
  689 CPU s and 21 nodes a unit; tai60b-261117 12,948,961 / 41,784 = 310 CPU s. So most units ended
  ("done", or split by a steal) well before the 1200 s budget. The mean hides a wide spread; the
  distribution of unit lengths was not tabulated anywhere I found.

### 1.3 The queue

- At-least-once messages with a visibility timeout; a received message is hidden while the worker
  extends it [code, `coord/backend.py:16-24`]. On AWS: SQS, visibility 1800 s, retention 14 days
  [code, `coord/backend.py:553`]. Each run has two lanes, "large" (units whose shallowest node is at
  depth <= 4) and "small", read large first [code, `coord/common.py:117`; `coord/backend.py:579-596`].
- Within a lane there is no ordering by depth or bound: SQS standard queues deliver in roughly, not
  strictly, send order [inferred from `backend.py:579-596`; no ordering code exists]. The 2000 master
  ordered its pool deepest-first and switched to best-first when the pool fell under 3,000 tasks
  [thesis, sec. 5.2.3.2, lines 7131-7180].
- Per-run queues since Nov 19: before that all runs shared two queues and one run's large-lane units
  starved another's small lane [doc, `docs/review_nov18_runs.md:29-71`].

### 1.4 The ledger

- Two tables, runs and units. On AWS: DynamoDB `qap-runs`, `qap-units` (on-demand capacity) with
  indexes by status and by merge sequence [code, `coord/backend.py:418-447`, `709-735`;
  doc, `infra/phase1/README.md:316-320`].
- A unit's status: queued, leased, done, returned, failed, merged, dead, cancelled
  [code, `coord/coordinator.py:37-39`].
- "Every unit update is conditional (expected status, attempt), so a late or duplicate worker cannot
  overwrite a newer attempt and nothing is merged twice; merge sequence numbers come from an atomic
  counter" [code, `coord/backend.py:25-28`].

### 1.5 The store

S3 on AWS, a directory in local mode. Per run, under `runs/RUN/` [code, `coord/common.py:17-22`,
`coord/coordinator.py:780-800`]: the instance data and params file; `incumbent.json`; `totals-SEQ.state`
and `totals.json`; `status.json`; per unit `in.state`, `ckpt.state` (latest uploaded checkpoint),
`split.json`, `control.json`, `sb_progress.txt`, and per attempt `aN/out.state`, `solver.log`,
`result.json`, `nodes.txt`, `trace.txt`; `warm/` (below); at the end `results.txt`, `final.state`,
`readout.md`. `public/runs/RUN/` holds what the website reads.

**Parent ("warm") states.** A child's DNN bound starts its ADMM from its parent's final state: two
(m^2+1) x (m^2+1) matrices, 13.7 MB as text at m = 40 in 32-bit precision, 55 MB at 64-bit
[doc, `docs/parent_state_store.md:35-40`, `16-17`; code, `coord/warm.py:1-8`]. Written inline, every
open node carried a copy; tho40-a filled a 32 GB disk in 30 minutes that way (Nov 14)
[doc, `docs/parent_state_store.md:15-17`]. Now each parent is written once to
`runs/RUN/warm/<hash>.dnn` and state files refer to it. Workers fetch the parents a unit names and
upload the ones its output names; the coordinator never reads one; every 10 minutes it deletes parents
no unmerged unit can need; a parent that is missing costs a cold start, never a wrong bound
[code, `coord/warm.py:9-22`, `103-123`; `coord/coordinator.py:137-148`]. The bound is certified
independently of where the ADMM starts [doc, `docs/parent_state_store.md:99-101`].

### 1.6 The coordinator's loop

One process per run, "holding no state that is not in the ledger or the store"
[code, `coord/coordinator.py:1-25`]. Each tick, every 2 s when idle (`loop`, line 558):

1. **Merge** finished units, the returned ones first, for at most 60 s (`--merge-budget`). For each:
   take the next sequence number, conditionally mark the unit merged with it, fetch its `out.state`,
   add its statistics to the totals, check its incumbent, split its open nodes into new units
   [code, `coordinator.py:164-207`, `221-252`]. Then save the totals to a new file named by the last
   sequence included, and switch `totals.json` to it in one write [code, `coordinator.py:95-117`].
2. **Repair**: re-queue failed units (3 attempts, then "dead"), send a message for a queued unit that
   has none, re-send a unit whose lease ran out two leases ago [code, `coordinator.py:310-333`].
3. **Balance (the steal)**: when slots are idle and the queue is empty, ask the longest-running units
   (running at least `steal_after`, 300 s) to return their open nodes: a `control.json` object that the
   worker's heartbeat reads, which sends the solver SIGUSR1 [code, `coordinator.py:336-359`, `373-379`;
   `worker.py:368-372`]. No global barrier. No steal while merge rounds are running out of time
   (lines 343-347).
4. **Status** every 30 s (`runs/RUN/status.json`), the public bundle every 300 s, the parent-state
   cleanup every 600 s [code, `coordinator.py:382-404`, `523-556`].
5. **Finish** when no unit is queued, leased, done, returned or failed: write `final.state`,
   `results.txt`, mark the run finished, delete its queues and parent states
   [code, `coordinator.py:480-520`, `572-575`].

### 1.7 The incumbent

- A unit that found a better solution carries it in `out.state`. At merge the coordinator recomputes
  the objective from the original integer data and checks the permutation, and only then writes
  `incumbent.json` with a new version number [code, `coordinator.py:294-307`; `common.py:46-68`].
- Each worker heartbeat (60 s) re-reads `incumbent.json` if it changed, rewrites the solver's `inc.txt`
  and sends SIGUSR2; the solver also re-reads the file every 50 nodes
  [code, `worker.py:361-367`; doc, `RUNNING.md:62`]. New units are written with the current incumbent
  [code, `coordinator.py:282-284`].
- **Latency**: the finder keeps using its own incumbent at once; everyone else learns of it only after
  the finding unit ends and is merged, "at most one unit budget later" [doc,
  `infra/phase1/README.md:336-339`], plus the merge wait, plus up to 60 s. A unit stuck in one long
  node makes it longer [inferred]. Queued units are not pruned against a new incumbent; the solver
  fathoms their nodes when it pops them [doc, `coord/README.md:271-273`].
- **How the record runs used it.** Each started from the best known value plus one step of the
  objective's grid (+2 where every value is even: tho40 240,518, wil50 48,818, sko42 15,814; +1 for the
  tai-b instances), "so the run must find the best known solution itself ... and prove that nothing is
  better", as the 2000 nug30 run was given the optimum + 2 [doc, `infra/phase1/README.md:194-208`].
  In wil50-261126 the solution 48,816 was merged on Dec 1 at 10:15 am, about two hours before the run
  ended at 12:26 pm [record, `runs/wil50-261126/hosts/i-0230fc0b9031aa779/out/coordinator.log`
  line "18:15:48 New objective value: 48816"; the log's clock is the instance's, UTC inferred].
  With the incumbent that close to the optimum from the start, late broadcast costs little; the
  no-incumbent path was exercised only on nug20 (five improving solutions, finished on the optimum
  2570) and abandoned on nug30 after an hour [doc, `infra/phase1/README.md:612-637`].

### 1.8 Local mode on a laptop

The same coordinator and worker code on the `local:DIR` backend: a directory for the store and one
SQLite database (WAL mode) for queue and ledger [code, `coord/backend.py:4-6`, `72-110`].
`qapctl local RUN ...` runs init, the coordinator and one worker process with `--slots` solver slots
[code, `coord/qapctl.py:183-212`]. `infra/laptop/solve.sh PROBLEM` wraps it with the EC2 defaults and
is resumable: run the same command again, the dead worker's units are re-queued and the coordinator
replays [code, `infra/laptop/solve.sh:1-16`]. Its default units are shorter, 600 s and steal after
60 s, against EC2's 1200/300; the reason is not written down [doc, `docs/review_dec3/coord_infra.md`
finding 4]. Record: nug30 on an M2 Pro, 8 slots, 118 units, wall 286 s, CPU 1,423 s, slots busy 81.6%,
totals equal to the single-machine driver's [doc, `infra/phase1/README.md:607-611`].

---

## 2. The machines

| | what | source |
|---|---|---|
| region | eu-north-1 (Stockholm), chosen on Spot price and quota | [code] `launch.sh:60`; [doc] `docs/distributed/plan.md` sec. 10.1 |
| CPU | AMD EPYC 9R14 on every instance of the record runs (c7a, m7a, r7a are "siblings on the same CPU") | [record] `sysinfo.txt` of every host; [doc] `infra/phase1/README.md:179` |
| cores | c7a/m7a/r7a.16xlarge: 64 physical cores = 64 vCPUs (no SMT); c7a.2xlarge: 8 = 8 | [record] `steps.txt` "physical_cores 64 ... vcpus 64" |
| slots | one single-threaded solver per physical core: 64 a worker; the coordinating instance runs 7 solver slots on its 8 cores beside the coordinator | [code] `node.sh:147-149`, `worker.py:232`; [doc] `infra/phase1/README.md:182` |
| memory | workers: c7a 128 GiB, m7a 256, r7a 512 (493 reported); coordinator 16 GiB. Slots are capped by `mem=` GiB per solver process less 4 GiB: default 2 GiB a slot; a solver at n = 49-50 holds about 0.85 GB at the root; tai60b needs 3 GiB (2.3 measured), so m7a.16xlarge | [doc] `recipes/defaults.txt:4-5`, `19-20`, `33-35`; `infra/phase1/README.md:181` |
| market | workers: Spot, an EC2 Auto Scaling group `qap-RUN` over the three types and all three zones, allocation `price-capacity-optimized`; coordinator: on demand, c7a.2xlarge (since Nov 19) | [code] `launch.sh:350-363`; [doc] `infra/phase1/README.md:104-112` |
| quota | Spot 300 vCPUs since Dec 4 (the earlier figure is not in what I read; four 64-vCPU workers were run); on demand 256 | [doc] `docs/next_runs.md:10-13` |
| disk | 100 GB per instance | [doc] `infra/phase1/README.md:184` |
| software | Amazon Linux 2023, gcc 11.5, OpenBLAS from `scipy-openblas32`; each instance builds the solver from the run's commit and runs six test "gates" before taking work (about 7 minutes from boot to the first unit) | [record] `steps.txt`; [doc] `infra/phase1/README.md:17-23` |

**The record runs** [record: `launches.tsv`, `results.txt`, `steps.txt`, `readout.md` of each]:

| run | problem | fleet | slots | Spot notices logged / instances used | wall (coordinator's) | CPU |
|---|---|---|---|---|---|---|
| tai50b-261116 | tai50b | one Spot c7a.16xlarge (coordinator and worker together) | 64 | 0 / 1 | 15,817 s (4.4 h) | 477,579 s (133 h) |
| tai60b-261117 | tai60b | two Spot m7a.16xlarge, one coordinating; that one was reclaimed and replaced on demand | 128 | 1 / 3 | 109,253 s (30.3 h) | 12,948,961 s (3,597 h) |
| sko42-261124 | sko42 | c7a.2xlarge + 2 Spot workers | 135 | 1 / 4 | 18,773 s (5.2 h) after a 4.9 h root | 1,176,912 s (327 h) |
| sko42-261202-r12 | sko42 | c7a.2xlarge + 1 Spot worker | 71 | 0 / 2 | 20,082 s (5.6 h) | 1,003,329 s (279 h) |
| tho40-261122 | tho40 | c7a.2xlarge + 4 Spot workers | 263 | 7 / 12 | 99,262 s (27.6 h) after a 3.4 h root | 24,460,549 s (6,795 h) |
| wil50-261126 | wil50 | c7a.2xlarge + 4 Spot workers | 263 | 23 / 38 (3 of them coordinators) | 450,813 s (125.2 h) | 108,423,880 s (30,118 h) |

- tho40-261122's hosts: 6 r7a, 4 c7a, 1 m7a .16xlarge workers over the run; wil50-261126's: 16 r7a,
  15 c7a, 4 m7a [record, `steps.txt` "machine:" lines, counted].
- So "workers" in the 2000 sense: at most 263 solver processes at a time, on at most 5 machines. The
  next run (sko49) is planned on six c7a.12xlarge, 295 slots [doc, `docs/next_runs.md:10-13`].
- **Prices.** Recorded only for the early single-instance Spot launches: c7a.16xlarge $0.6962/h
  (Nov 16) and $0.6309/h (Nov 18), m7a.16xlarge $0.6786/h (Nov 17), all eu-north-1c
  [record, `launches.tsv` `usd_per_hour`]. On demand "about $2.50 to $3 an hour per c7a.16xlarge,
  against $0.63 on Spot" [doc, `docs/review_nov18_runs.md:104-105`]. For the worker groups the column
  is "-", and for on-demand instances "?": **no run's cost is recorded in the repository.**
  At $0.63-0.70 per 64 core-hours, Spot is about $0.010-0.011 a core-hour [computed]; applied to
  wil50's 263 slots x 125.2 h = 32,900 slot-hours that would be roughly $330-360 for the workers
  [computed, not a billed figure; the coordinator, storage and requests are extra].

---

## 3. Fault tolerance and correctness

### 3.1 A Spot worker is reclaimed

1. AWS gives a 2-minute notice. `node.sh` polls the instance metadata every 5 s and sends the worker
   SIGTERM [code, `infra/phase1/node.sh:218`; doc, `infra/phase1/README.md:45-49`].
2. The worker drains: each solver gets SIGUSR1 and stops at its next node, returning its open nodes
   as a normal "returned" unit. A solver still inside a node after 90 s is killed and its last
   checkpoint is returned instead (the solver checkpoints every 60 s; a checkpoint "holds every node
   not yet finished"); a unit with no checkpoint goes back to the queue untouched
   [code, `coord/worker.py:26-29`, `317-324`, `377-399`].
3. The Auto Scaling group starts a replacement, which builds, passes the gates and joins
   [doc, `infra/phase1/README.md:113-114`].
4. **A worker that dies with no notice**: its units' leases (30 minutes, renewed each 60 s heartbeat)
   run out, the SQS message reappears, another worker leases the unit and resumes from the last
   checkpoint uploaded to the store (uploads every 300 s) [code, `worker.py:137-154`, `243-251`,
   `335-353`; doc, `coord/README.md:152-158`].
5. **What is lost**: the work since the last checkpoint (or the node in progress). For long
   strong-branching nodes the child solves done so far are saved separately and reused
   (`sb_progress.txt`, added Nov 28 after one 13.5-hour firing "started from nothing nine times")
   [code, `worker.py:284-291`].
6. **Evidence it works on real Spot**: 23 interruption notices in wil50-261126, 7 in tho40-261122
   [record, grep "Spot interruption notice" in `hosts/*/out/steps.txt`]; both runs finished and passed
   their check. `docs/spot_design.md:19-20` still says "no real Spot notice has exercised it" (Nov 15,
   out of date). No controlled interruption test (the FIS drill of `spot_design.md:76-83`) is recorded.

### 3.2 The coordinator dies or is restarted

- It reloads `totals.json`, which names the totals file and the last merge sequence in it, and
  **replays** every unit marked merged after that sequence, in sequence order
  [code, `coordinator.py:70-93`]. The totals file and its pointer switch in one write; "two separate
  puts once let a kill double-count three units" [code comment, `coordinator.py:95-99`].
- Workers keep running their units meanwhile (they need only the queue, ledger and store) [inferred
  from the design; and record: on Nov 30 the fleet worked through a 2-hour coordinator outage].
- On EC2 `node.sh` restarts a coordinator that exits; 5 exits in a row within 30 minutes of start
  (or 20 in all) stop the run and set the worker group to 0; a coordinator whose log is silent for an
  hour is killed and restarted [doc, `infra/phase1/README.md:28-36`].
- The coordinating instance is on demand, so it is not reclaimed; before Nov 19 it was Spot, and
  tai60b-261117's was reclaimed on Nov 17 at 5:57 am and relaunched on demand at 6:31 am, the run
  continuing from the store [doc, `docs/next_runs.md` "tai60b: solved"; record, `launches.tsv`].
- wil50-261126's coordinator was replaced twice on a new instance (Nov 28, Nov 30) and restarted in
  place six times; the Nov 30 replacement replayed 13,557 units in 11.1 minutes
  [record, `launches.tsv`, `steps.txt`; doc, `docs/coordinator_throughput.md:129`].

### 3.3 Duplicate, late and lost units

- **Duplicate messages** (SQS is at-least-once): the worker finds the unit already leased or finished
  and deletes the message [code, `worker.py:137-154`].
- **Two workers on one unit** (a lease ran out while the first was still alive): the lease is a
  conditional update on (status, attempt); the loser's heartbeat fails, it kills its solver, and its
  result is discarded: "completion is conditional on still holding the lease"
  [code, `worker.py:331-334`, `383-384`, `422-428`].
- **Merged twice**: impossible by the conditional "returned/done -> merged" update with a unique
  sequence number [code, `coordinator.py:184-190`].
- **Lost message**: the coordinator re-sends units that are queued with no message, or leased with a
  lease expired for two lease lengths [code, `coordinator.py:321-333`].
- **A unit that fails 3 times** is marked dead and the coordinator exits rather than finish without
  it [code, `coordinator.py:318-320`, `576-578`]; `qapctl revive` re-queues it after the cause is fixed.
- **Two defects found in production, both on wil50-261126** (the proof was not at risk in either;
  work was repeated or the run stopped):
  - SQS refuses to hide a message for more than 12 hours from receipt; the worker then stopped
    renewing the ledger lease too, so any node longer than 12 hours was taken over and restarted from
    its beginning. Fixed Nov 27 (the lease is renewed independently)
    [code comment, `worker.py:156-171`; test `viscap`].
  - A unit's id grows by ".k" at each return-and-split; after 126 generations (about 42 hours of
    20-minute units) the directory name passed the file system's 255-character limit, every attempt
    failed, the unit went dead, and the coordinator exited five times (Nov 28, 5:04-5:26 pm), which
    stopped the run and set the fleet to 0. Relaunched at 9:14 pm with the fix; workers back from
    9:22 pm [code comment, `backend.py:47-56`; record, `hosts/i-0517e45442d730847/out/steps.txt`
    and `coordinator.log` "1 unit(s) dead", `launches.tsv`; test `longuid`]. About 4 hours with no
    workers, inside the run's reported wall [computed].

### 3.4 Exactness tests (the main correctness argument for the plumbing)

"With a fixed incumbent the totals equal a serial run's exactly, whatever fails"
[doc, `coord/README.md:226-244`; code, `tests/coord_test.py:20-60`, default list at 755-757]: nug17,
0.3-second units, about 90 units a run, node and FW-iteration totals compared with the serial run
under: normal; worker and solvers SIGKILLed; the same with resume from uploaded checkpoints;
coordinator SIGKILLed; coordinator crashed at three chosen points inside a merge; SIGTERM drain; a
1 ms merge budget; 20,000 extra ledger rows; two runs at once; stop; the same on S3/SQS/DynamoDB
through a local emulator (moto). These six "gates" (`bruteforce resume parallel regression dnncheck
coord`) run on every instance before it takes work, and a failure stops that instance
[doc, `infra/phase1/README.md:20-23`; record, `steps.txt` "gates: ... pass"].

Caveats to state with it:
- The equality is for a **fixed** incumbent. When the incumbent improves during the run, the tree
  depends on when each unit learned of it [doc, `infra/phase1/README.md:38-40`].
- It is exact only when a restored node starts its DNN bound from the parent's exact doubles
  (`ship.bits = 64`); the record recipes ship 32-bit states [doc, `infra/phase1/README.md:67-78`, and
  line 65: "ship.bits = 32"], so a production tree is one valid tree, not a reproduction of a serial run.
  Even at 64 bits DNN iteration counts differed by a few on nug24 (3,165 against 3,175 at depth 3) with
  the tree identical [doc, same lines].
- Different BLAS kernels round differently, so node counts are reproducible only within one CPU
  family; hence one architecture per run [doc, `docs/spot_design.md:65-68`;
  `docs/distributed/plan.md` sec. 9.4]. tai50b on EC2 against the laptop: 8,216 against 8,206 nodes,
  equal through depth 5 [doc, `docs/next_runs.md` "tai50b: solved"].
- The emulator does not enforce IAM or reproduce SQS limits; the 12-hour limit was found in production.

### 3.5 Is a finished run complete?

What the system actually checks [code]:
1. **No pending unit.** The run finishes only when no unit is queued, leased, done, returned or
   failed, and refuses to finish with a dead unit [`coordinator.py:573-578`].
2. **Every returned node has a home.** A returned unit's node list is split with an assertion that
   the chunk sizes sum to the number of nodes [`coordinator.py:268`]; the split is persisted before any
   child exists.
3. **The incumbent is verified** from the original data before publication [`common.py:56-68`].
4. **The acceptance line.** `compare.py` writes "PASS: the optimum" when the run's best objective is
   the expected value [record, `runs/tho40-261122/compare.txt`, `runs/wil50-261126/compare.txt`].
   For the large runs this is the only end check: the reference run on one machine is skipped
   (`--no-reference`), so "totals equal" is verified only on nug30-size problems.
5. **The tree rebuilt from the per-node trace** (`--trace` runs; `coord/tree.py`): every merged
   unit's `nodes.txt` is ingested in merge order; a node's parent is the node whose fixings are its own
   less the last pair. `meta.json` records `nodes`, `orphans` (nodes whose parent never arrived),
   `duplicates`, `missingUnits` (merged units with no trace file) and `final`
   [code, `coord/tree.py:5-10`, `299-346`]. For wil50-261126: "3,269,975 [nodes], final, no orphans or
   missing units: 12,941 shards" [doc, `docs/next_runs.md:36-37`]. That is 387 more than the 3,269,588
   nodes of `results.txt`; the trace also has a line for each node discarded when popped, which the node
   counter leaves out [code, `worker.py:44-58`; that this explains the 387 is inferred, not checked].
   `tests/node_trace_test.py:557` asserts zero orphans and duplicates on test problems.
   I found no committed `meta.json` or orphan count for tho40-261122, tai60b or the sko42 runs.
6. **Per-unit trace exactness**: a resumed attempt starts from the trace lines its checkpoint accounts
   for, and a killed solver's trace is cut to its checkpoint, "so each node is in exactly one of them"
   [doc, `coord/README.md:160-168`].

What was planned and is **not built**: the per-depth conservation identities (children created at
depth d = nodes consumed at d+1), `qapctl run verify`, and the audit by replaying a sample of
fathomed nodes and units [doc, `docs/distributed/plan.md` sec. 9.2-9.3; no such command in
`coord/qapctl.py:99-101`].

### 3.6 The path check (bound validity along the optimal path)

A run started from best known + 2 proves something only if no node on the way to an optimal solution
is wrongly fathomed. `experiments/tho40b_analysis/path_check/dive.py` follows the path to the QAPLIB
solution one node at a time with the run's recipe, each node one solver process, warm-started as a
unit would be: every node must branch and keep the path child, and the leaf must enumerate the
optimum. tho40: 38 nodes, depths 0-37, PASS cold and warm; from depth 11 down the bound equals the
subtree optimum to four places, 0.05 below the cutoff [doc, `path_check/README.md`, first section].
Result files exist for tho40c, sko42, wil50_d2r10 and its g150xl2 variant, ste36a/b/c and four sko49
recipes [record, `path_check/warm_*.tsv`]. The README's own limit: "It covers two paths, not every
path to every optimal solution." It is a pre-launch check of the recipe, not a check of the run.

### 3.7 Published tree and website

Every 5 minutes the coordinator writes `public/runs/RUN/`: `status.json`, `totals.state`,
`report.txt`, `history.json`, `params.par`, and for traced runs the tree in shards, only changed
shards rewritten; a restarted coordinator rebuilds the same tree with the same node ids
[code, `coord/publish.py:1-36`; `coord/tree.py:1-22`]. The bucket is private; a CloudFront
distribution serves `public/` only [doc, `infra/phase1/README.md:406-456`]. A separate site
(brixius-web, not in this repository) renders the run page and tree viewer. A Lambda reads the public
status every 5 minutes and emails on stale status, idle slots, merge backlog, low merged CPU, dead
units, or a coordinator restart (since Dec 2) [doc, `infra/monitor/README.md:1-22`].

---

## 4. Efficiency

### 4.1 Definitions as the code has them

`results.txt`'s last line gives `CPU / wall` and "slots busy" = (sum of merged units' attempt wall
times) / (slots x wall) [code, `coordinator.py:452-455`]. Three things a paper must say:
- **slots** is the nominal number fixed at init (4 x 64 + 7 = 263), not the live fleet; while a
  reclaimed worker is being replaced its 64 slots still count [doc, `docs/spot_design.md:27-37`;
  `infra/phase1/README.md:223-226`]. The live-slot accounting of `spot_design.md` step 2 was not built.
- **wall** starts when the coordinator first starts (`started_at`), after `qapctl init`
  [code, `coordinator.py:62`, `561-562`]. The root's frontier pass is outside it. Wall runs through
  coordinator outages.
- **CPU** is the solver's CPU in merged attempts only. Attempts that were killed and redone, and the
  work between a checkpoint and a kill, are in neither CPU nor busy wall [code, `worker.py:383-384`,
  `coordinator.py:239-241`; inferred consequence: reported CPU is the tree's cost, less than CPU
  billed]. The size of that loss was not measured for any run.

### 4.2 Per run

[record `results.txt` for CPU, wall, slots, busy; the ratio column is computed]

| run | slots | wall s | CPU s | CPU / (slots x wall) | "slots busy" | notes |
|---|---|---|---|---|---|---|
| wil50-261126 | 263 | 450,813 | 108,423,880 | 91.4% | 91.6% | includes ~4 h with no workers (Nov 28) and the Nov 30 slowdown |
| tho40-261122 | 263 | 99,262 | 24,460,549 | 93.7% | 93.9% | root (3.4 h, one process) excluded from wall |
| tai60b-261117 | 128 | 109,253 | 12,948,961 | 92.6% | 93.0% | coordinator instance lost once (34 min gap) |
| sko42-261120b | 135 | 16,650 | 1,941,536 | 86.4% | 86.6% | no strong branching |
| sko42-261202-r12 | 71 | 20,082 | 1,003,329 | 70.4% | 70.0% | 12 long depth-1 units first |
| sko42-261124 | 135 | 18,773 | 1,176,912 | 46.4% | 45.9% | 2.8 h with at most 12 slots busy |
| tai50b-261116 | 64 | 15,817 | 477,579 | 47.2% | 46.9% | 8,216 nodes: too few long nodes for 64 slots |
| tho40-b (stopped, partial) | 64 | 183,990 | 11,636,679 | 98.8% | 99.4% | one on-demand instance, no interruptions |

Reading: about 92-94% on the three large runs; a small tree with a narrow top (tai50b, sko42 with
strong branching) cannot fill the fleet. tho40-b shows what the scheme does without Spot churn and
start-up: 99%.

Counting from launch instead [computed from `steps.txt` and `launches.tsv`]: tho40-261122 took
31.1 h from launch (Nov 22, 8:41 am) to finish (Nov 23, 3:47 pm), of which 7 min build and gates and
3 h 25 min root; sko42-261124 10.2 h, of which 4.9 h root.

### 4.3 Start-up cost

- **Root strong branching inside `qapctl init`**: one process on the coordinating instance, before
  any worker exists (the group is created at 0 and raised after init, "so no worker waits through the
  root") [doc, `infra/phase1/README.md:111-112`]. tho40-261122: 3 h 25 min (8:47 am to 12:13 pm,
  Nov 22) [record, `steps.txt`]; sko42-261124: 4.9 h [doc, `docs/next_runs.md:83`]; sko49 expected
  2-4 h [doc, `docs/next_runs.md:24-25`]. wil50's recipe skipped it ("a coin flip there for 15 CPU h
  before any worker has work") [doc, `recipes/defaults.txt:21-25`]. The root cache stores a frontier
  pass by a hash of binary, CPU model, data, settings and incumbent, so a relaunch does not repeat it
  [code, `coordinator.py:621-651`].
- **Depth-1 firings**: the first units are the root's children, one long node each. wil50-261126 had
  15 units on 15 slots and nothing merged for about 2.5 hours; all 263 slots were busy 3 h 38 min
  after the start (Nov 26, 7:13 am to 10:51 am) [record, `hosts/i-0517e45442d730847/out/coordinator.log`
  status lines]. That is about 3 x 248 idle slot-hours, 2% of the run's slot-hours [computed].
  The advice in `defaults.txt:24-25` is to start with one worker and grow the group; wil50 was
  launched with four [record, `launches.tsv`].
- **Each replacement worker**: about 7 minutes of toolchain, build and gates before its first unit
  [record, e.g. `hosts/i-0be5bc0df3b602ef4/out/steps.txt`: start 15:13:20Z, running 15:20:16Z].
  With 23 replacements on wil50 that is 23 x 7 min x 64 slots = 172 slot-hours, 0.5% of the run's
  [computed; the wait for Spot capacity before a replacement boots is not in it].

### 4.4 The coordinator's merge rate, and the Nov 30 incident

Source: `docs/coordinator_throughput.md` (all [doc] unless noted), cross-checked with the run record.

- **What happened** (wil50-261126, Nov 30). The coordinator merged 12.6-12.8 units a minute (4.7 s
  each) while 263 slots finished 14.8-17.6 a minute. The backlog grew from 851 waiting units at
  5:02 am to 2,086 at 11:20 am; a merge round, and so the gap between statuses, grew from 72 to
  178 minutes; merged CPU fell from about 263 to about 217 CPU h an hour. At 7:59 pm the coordinator
  exited on a DynamoDB `InternalServerError` and was restarted on the same code; found by hand at
  9:33 pm; fixed coordinator launched 9:52 pm, running 10:00 pm [record, `launches.tsv`
  2026-12-01T05:52:34Z; `hosts/i-0230fc0b9031aa779/out/steps.txt` 06:00:15Z]; first status 11:28 pm
  after replaying 13,557 units and merging about 2,000 waiting ones.
- **Cause.** At each merge of a returned unit the code counted queued units by reading every unit
  row of the run (about 90,000 then): cost linear in the run's age, per merge. The fix is a COUNT
  query on the status index [code, `coordinator.py:263-265`, `209-219`; `backend.py:719-727`].
- **After the fix**: 0.18 s a merge; 3,494 units merged in 10.4 minutes (336 a minute) against a
  worker rate of 15-40 a minute; replay at 20 units a second; the rest of the run 30,337 units in
  12.6 h, merging kept up [doc, lines 124-141].
- **Also changed**: a 60 s cap on a merge round, returned units first; no steals while rounds are
  capped; the coordinator's pace in the public status; `scale` tests with 20,000 extra rows; a scripted
  coordinator relaunch that protects the workers; the email monitor [doc, lines 90-120, 163-171].
- **What it cost**: not quantified in the document. Workers kept running during the slowdown, so the
  loss was idle slots while returned frontiers waited unmerged (open nodes read 5,397 at 4:46 pm and
  37,294 once merged at 11:28 pm) and steals of short units. The whole run still shows 91.6% busy.
- **Headroom now** [computed from the above]: one coordinator at about 336 merges a minute against
  21 a minute needed on average for wil50 (157,418 units in 125.2 h) is roughly 8-16x headroom at 263
  slots and 20-minute units. `docs/next_runs.md:12-13` says to "watch the merge backlog" at 295 slots.
  Nothing measured supports a claim about thousands of slots.

---

## 5. 2000 (MW on Condor) and now (coordinator on EC2)

2000 figures are from the thesis, ch. 5 (Table 5.1 at lines 7215-7225, Table 5.7 at 7624-7636,
Table 5.8 at 7661-7676, sec. 5.2.3 at 7065-7262, sec. 5.4 at 7743-7750, 7897-7905). The 2002 paper is
not in the repository; where it may differ I say so.

| | 2000: nug30, MW-QAP on Condor [thesis] | 2026: coordinator on EC2 (wil50-261126 unless noted) |
|---|---|---|
| framework | MW (master-worker C++ classes) over Condor, PVM/MPI message passing underneath; master at UW-Madison | Python coordinator and worker supervisors; no direct messages: SQS queue, DynamoDB ledger, S3 store [code] |
| processors | pool of 2,510 machines (sum of Table 5.8) at 8 sites; 652.7 available on average, 1,009 at peak; machines joined the computation 19,063 times | 263 solver slots at most, on 4 worker instances and 1 coordinating instance; 35 worker instances used over the run, 23 Spot notices [record] |
| heterogeneity | Intel/Linux 79.6% of the work, SGI/Irix 8.8%, Sun/Solaris 6.2%, Intel/Solaris 5.5%; machine speed 0.045 to 1.074 of an HP-C3000, mean 0.560 | one CPU model (AMD EPYC 9R14) in three memory sizes; one architecture per run by policy, because BLAS kernels round differently [doc] |
| task | an MWTask is a node of the tree; the worker runs sequential B&B on it for tmax | a unit is a file of consecutive open nodes (1 to many) with their parents' warm starts [code] |
| grain size | tmax = 400 s, then three "finish-up" phases of 2 tmax, tmax, tmax that process only deep or easy nodes, so few easy nodes are sent back | budget 1200 CPU s, no finish-up phase; a returned list is re-cut to about 1200 estimated CPU s per unit or finer to keep 2 units a slot queued; realized mean 689 CPU s a unit (tho40: 402) [computed] |
| pool control | master pool deepest-first; best-first by relative gap when under 3,000 tasks ("lazy best-first"); tmax lowered when the pool is small | queue reserve of 2 x slots units; two lanes (depth <= 4 first); otherwise unordered; when slots idle and the queue is empty the longest-running units are asked to return (steal) [code] |
| worker failure | master reschedules tasks of failed or unresponsive workers; the whole task is redone | lease expiry (30 min) or a 2-minute Spot notice; the unit resumes from a checkpoint at most ~5 min old, or returns its open nodes on the notice; strong-branching child solves are kept [code] |
| master failure | master state checkpointed every 15 minutes; at most 15 minutes of computation lost; the run was stopped five times and resumed | no coordinator state outside ledger and store; restart replays merges after the last saved totals; workers keep working; stopped three times (name-length bug, DynamoDB error, plus the relaunch for the fix) [record] |
| duplicate work | not discussed in the sections read | conditional ledger updates: a unit is merged once; late attempts discarded [code] |
| CPU-time normalization | each worker runs a benchmark task (a small fixed piece of the tree) on joining; task times are scaled by it; totals reported as HP-C3000 seconds | **none.** CPU is the sum of solver CPU seconds from merged unit files, on one CPU model, with every core loaded. Each unit's result records the CPU model string, nothing is scaled by it [code, `worker.py:104-113`, `407-409`]. Reported as "c7a CPU h" [doc] |
| CPU | 346,640,860 s total; 218,823,577 s HP-C3000 equivalent (about 6.9 years) | 108,423,880 s (30,118 h, 3.4 years) on EPYC 9R14 cores; tho40: 24,460,549 s |
| wall | 597,872 s running (6.9 days); started June 8, 2000 11:05, completed June 15 21:20 (7.4 days by the calendar; time zone not stated) | 450,813 s (5.2 days), Nov 26 7:12 am to Dec 1 12:26 pm PST, outages included; tho40: 99,262 s (27.6 h) plus a 3.4 h root |
| parallel efficiency | 93% (Table 5.7) | 91.4% CPU / (263 x wall); "slots busy" 91.6%; tho40 93.7% / 93.9% |
| tree | 11,892,208,412 nodes; 574,254,156,532 FW iterations | 3,269,588 nodes; 494,463,460 FW iterations (plus 3,269,579 DNN bounds, 58.5M CPU s of the total) [record] |
| monitoring | iMW-QAP web environment | public status every 5 min, tree viewer, email monitor [doc] |
| incumbent | optimum + 2 given [doc, `infra/phase1/README.md:201-203`] | best known + 2 given; found by search, verified by the coordinator, broadcast through the store |

Notes on the table:
- **"2,510" is the size of the pool, not the peak.** The thesis gives 1,009 as the maximum number of
  available workers (three places). From memory, the 2002 paper prints 1,007; I could not check it
  here, so cite the paper for whichever number the paper uses.
- **The thesis does not define its 93%** in the sections I read. Total CPU / (average workers x wall)
  = 346,640,860 / (652.7 x 597,872) = 88.8% [computed], so the 93% is some other ratio (the MW papers
  define efficiency from workers' time executing tasks against time available, which I did not
  verify). The 2026 figure is CPU over nominal slot-seconds. **The two percentages are not the same
  quantity**; put them side by side only with both definitions written out.
- The wall figures are also not alike: 2000's 597,872 s is "running wall clock time", about 12 hours
  less than the calendar span [computed], so it appears to exclude the five stoppages [inferred];
  2026's wall includes its outages and excludes the root.
- Speed across the 26 years: `docs/dnn_bound/dnn_bound.tex:1064-1070` says a cloud Xeon core is
  "about 20 times faster than a C3000 on this code"; that is a Xeon, not the EPYC of the record
  runs, and no C3000-to-EPYC factor is recorded.

---

## 6. For the paper

### 6.1 Safe to say (with the citation)

- The design: units with a CPU budget, queue, ledger, store, a stateless coordinator; no direct
  communication; conditional updates give exactly-once merging [code].
- The fleet: up to 263 single-threaded solver processes on four 64-core Spot instances plus an
  8-core on-demand coordinator, AMD EPYC 9R14, eu-north-1 [record].
- wil50-261126 survived 23 Spot reclamations and three coordinator stoppages and finished with
  "PASS: the optimum"; tho40-261122 survived 7 [record].
- With a fixed incumbent and exact state shipping, node and FW totals equal a serial run under
  worker kills, coordinator kills and crashes at chosen points (nug17, tests) [code].
- 92-94% of nominal slot time was solver CPU on the three large runs; 99% on a single uninterrupted
  instance [record, computed].
- The Nov 30 slowdown, its cause (a per-merge read of the whole ledger), and the measured 0.18 s a
  merge afterwards [doc]. It is a fair, concrete lesson: every per-event cost at the master must be
  independent of the run's size.

### 6.2 Say only with the qualification

- **"Parallel efficiency 92-94%"**: define it (CPU / nominal slots x coordinator wall), say it
  excludes the serial root (3.4 h for tho40, 4.9 h for sko42) and the CPU of discarded attempts, and
  includes outages. Do not equate it with the 2000 93%.
- **CPU hours**: raw EPYC 9R14 core-seconds with all cores busy, not normalized. The same nodes cost
  13-20% less in one run than in another [doc, `infra/phase1/README.md:271-273`;
  `docs/next_runs.md:88-89`], so CPU differences under about 20% between separate runs are not
  findings; the same-commit side-by-side A/Bs are the comparisons to cite.
- **"The whole tree was checked"**: true as stated only for wil50-261126 (published tree final, no
  orphans, no missing units), and that check is of the trace's parent-child structure, not of each
  bound. For the other record runs I found no recorded orphan count; it can be read from each run's
  `public/runs/RUN/tree/meta.json` in the store (not done here: no AWS access by instruction).
- **Reproducibility**: the tree is reproducible within one CPU family and one BLAS only in the
  64-bit-shipping test setting; production ships 32-bit states, and a tree cut at different places
  can differ. Every bound is certified regardless.
- **Cost**: no billed cost is recorded. Only Spot prices at three launches. Anything in dollars
  must come from the AWS bill.
- **Scalability**: demonstrated to 263 slots (295 planned). The plan's "10 cores and 10,000 cores
  use the same code paths" [doc, `docs/distributed/plan.md` sec. 1 item 4] is a design intent, and the
  Nov 30 incident shows a hidden linear cost appeared at 90,000 units.

### 6.3 Do not say

- That the planned end-of-run audit exists (per-depth conservation identities, replay of sampled
  fathomed nodes, `qapctl run verify`): planned in `plan.md` sec. 9.2-9.3, not implemented.
- That Spot interruption handling was tested by fault injection: it was exercised by real
  reclamations only.
- That a worker registry or live-slot accounting exists: designed (`spot_design.md` steps 1-2),
  partly built, removed Dec 3.
- That incumbents propagate "within a minute": that is the heartbeat; the real delay is the finding
  unit's remaining time plus merge.
- That queued units are ordered best-first or deepest-first as in 2000.
- Any dollar total, or a per-node speed-up against the 2000 machine for the EPYC cores.

### 6.4 Still changing (as of Dec 4-5)

- Default worker type moved from c7a.16xlarge to c7a.12xlarge on Dec 4 (six fill the new 300-vCPU
  quota: 288 + 7 = 295 slots) [doc, `infra/phase1/README.md:178`]; sko49's estimate run
  (`sko49-est-261204`) launched on that fleet Dec 3, 9:02 pm PST and has no collected results in the
  repository [record: only `launches.tsv`, `recipe.sh`, `spec.txt`].
- The Dec 3 review lists open items in coord/infra (collect's handling of trace gaps, duplicated
  worker loops, readout reading every unit) [doc, `docs/review_dec3/coord_infra.md`].
- Monitor, relaunch script, merge budget, restart policy all date from Dec 1-2, after the largest
  run; none has been through a run of wil50's length.

### 6.5 Where documents disagree (or are stale)

1. **Cores of c7a.** `docs/distributed/plan.md` sec. 10.1 says "c7i, c7a: 2 vCPUs = 1 core" and lists
   c7a.16xlarge with 32 cores. The instances report 64 physical cores for 64 vCPUs
   [record, every `steps.txt`]. The plan's per-core x86 prices for c7a are therefore double.
2. **Default worker type.** `recipes/defaults.txt:4` and `specs/README.md` (WORKER_TYPE row) say
   c7a.16xlarge; `infra/phase1/README.md:178` and `launch.sh:62` say c7a.12xlarge since Dec 4.
3. **Spot status.** `docs/spot_design.md:5-6, 19-20` ("Nothing here is built yet"; "no real Spot
   notice has exercised it") against the worker groups of Nov 19 and 30 logged notices. It also
   proposes `capacity-optimized` allocation and a coordinator that "needs little CPU" on its own small
   instance; built: `price-capacity-optimized`, and a c7a.2xlarge that also runs 7 solver slots.
4. **"Not built yet"** in `coord/README.md:271-274` lists "the auto-scaling group" and "the AWS
   `count_by_status` without a scan"; the group exists (by shell script, not Terraform) and the tick
   now uses index COUNT queries (the full scan remains in `count_by_status`, used at finish and by
   `qapctl status`).
5. **`infra/phase1/README.md`** is chronological: its title is "the coordinator on one instance",
   line 28 says "one worker with a slot per physical core", line 43 a 120-minute limit; the current
   practice (group of workers, 240 h) is further down. The Dec 3 review says the same (finding 2).
6. **Lost work on interruption.** `plan.md` sec. 1 item 5: "about a minute". Code: solver checkpoint
   every 60 s but uploaded every 300 s, so a worker killed without notice loses up to about 5 minutes
   a unit plus the node in progress; with a notice, up to the node in progress.
7. **Wall of a run.** `readout.md` and `results.txt` count from the coordinator's start;
   `docs/next_runs.md` says so for tho40 ("27.6 h of wall after the root") but the wil50 readout's
   "125 h 13 min" carries no note that it includes two stoppages.
8. **Nov 30 narrative vs record.** `docs/coordinator_throughput.md` names one restart that night;
   the run's record also has the five-exit stop of Nov 28 (a different cause), which that document
   does not mention and which explains part of the run's idle time. Unit counts quoted for the run at
   various moments (90,000; 100,000; 123,000) are different times, not a conflict.
9. **Repository history.** `README.md` says every commit a run record names is in the history; this
   checkout is a shallow single commit, so that could not be confirmed here.
10. **2000 peak workers.** The task brief's "2510 peak?" is the pool size; thesis peak is 1,009.

### 6.6 Not found / not checked

- No table of unit-length distribution, of CPU lost to discarded attempts, or of idle time by cause.
- No orphan/missing-unit figure for runs other than wil50-261126.
- No billed cost.
- The 2002 paper's own wording of grain size, efficiency definition and peak worker count.
- I did not read the AWS store or any live status (by instruction), so everything about the runs is
  from the committed records.
