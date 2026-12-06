# Review: coord/, infra/, workflows, tests, bench/, tools/ (cognac, Dec 3, 2026)

> One of three reviewer reports, kept as written; `docs/review_dec3.md` ranks and checks them. Line
> numbers are bb03c708's. The scratch builds and logs it cites were not kept. The uncommitted edits it
> mentions (each attempt's own `TMPDIR`) were committed as 6076818b.

Read-only review of `natebrix/cognac` at HEAD `bb03c708`. Line numbers are HEAD's (`git show HEAD:path`).
The working tree has someone else's uncommitted edits, which I did not touch: `coord/worker.py` (a new
`_solver_env(wd)` that puts TMPDIR in the attempt's directory), `coord/coordinator.py` (+4 lines, TMPDIR
for the frontier pass), `tests/coord_test.py` (a `solverkill` scenario), `coord/README.md`, `RUNNING.md`.

Tests run here, with no AWS and TMPDIR in the scratchpad: `tests/coord_test.py --only normal,capped`
passed on the working tree (nodes 41443, fw 2976622, best 1732, same as serial). `warm_test.py`,
`unpublish_test.py`, `node_restart_test.sh` and `monitor_test.py` passed too (monitor's moto part
skipped: no moto here). They left only git-ignored files (`__pycache__`).

---

## 1. The moving parts, and a run from launch to a proven optimum

**On the laptop**

1. `infra/phase1/start.sh PROBLEM` (649 lines) works out the problem's defaults: best known value from
   `QAPSOLN/`, data and symmetry file, params from `recipes/defaults.txt`, instance type and memory,
   units from `recipes/PROBLEM.sh` if there is one. The incumbent is best + `objstep.py`. It checks the
   quota, confirms at the console, then calls `launch.sh`. A `specs/*.spec` file (A/B arms, estimates,
   sampled runs) goes through the same script.
2. `infra/phase1/launch.sh` (392) runs `qapctl aws-setup` (bucket, tables), sets up the instance role and
   security group, uploads a `git archive` of the commit, and starts the coordinating instance
   (on demand). It also creates the worker Auto Scaling group `qap-RUN` at 0, with a launch template
   and a scheduled action that sets it to 0 at the time limit.

**On the coordinating instance**: `infra/phase1/node.sh` (426)

3. Toolchain, build, then the gates (`make bruteforce resume parallel regression dnncheck coord`).
4. `qapctl init`, which runs `coordinator.init_run`. The frontier pass (`_frontier_pass`) runs the solver
   with `-F` to a depth, or the root cache `runs/.cache/frontier/KEY` supplies it. `_init_from_frontier`
   turns that into units: a state file plus a ledger row each, sent to SQS lanes `large` and `small`.
5. node.sh raises the worker group to `QAP_WORKERS`. It starts `coord_loop`, which runs
   `qapctl coordinator RUN` with a restart policy and a silence watchdog. It also starts a local
   `worker_loop` and a Spot watcher.
6. **Workers** (`coord/worker.py`, on every instance) lease a message, fetch the unit's state, run
   `bnbdrv -r in.state -o out.state -t budget -U incumbent`, and heartbeat. They upload out.state, the
   node and DNN traces and the log, then mark the unit done (finished) or returned (open nodes left).
7. **The coordinator** (`Coordinator.tick`, `coord/coordinator.py`) does this every few seconds:
   - merge done and returned units once each, in `merge_seq` order (`totals-<seq>.state` and
     `totals.json`), with returned units first and a 60 s budget;
   - `_make_units` turns a returned unit's open nodes into new units;
   - repair expired leases and balance the lanes;
   - steal from long units (`control.json` and SIGUSR1);
   - verify a new incumbent, then publish `incumbent.json` (workers send SIGUSR2);
   - write the private `runs/RUN/status.json` (every 30 s) and the public bundle `public/runs/RUN/`
     (status, totals, report, history, tree shards, every 5 min; `coord/publish.py`, `coord/tree.py`);
   - collect old parent states (`coord/warm.py`).
8. When nothing is queued, leased or waiting, `finish()` writes `results.txt` and `readout.md` and sets
   the run finished. node.sh sets the group to 0 and stops the instance. A reference `bench/parallel.py`
   run and `compare.py` follow if asked.

**Afterwards / around it**: `collect.sh RUN` (laptop or the `phase1` workflow) fetches the records into
`infra/phase1/runs/RUN/` and the traces (`qapctl export`). `phase1-readouts.yml` writes readouts every
hour. The run monitor (`infra/monitor/`, a Lambda every 5 minutes) and `monitor.yml` (a GitHub backup)
watch the public status. `relaunch.sh` replaces a coordinator, `roll_workers.sh` replaces workers, and
`cleanup.sh` tears a run down.

Estimates are a variant. `estimate-flow` pauses a solve, starts a "dives" run (`coord/dives.py`) over
its open nodes, and estimates the rest of the tree. Sampled runs (`coord/sample.py`) start from a sample
of a paused run's open nodes.

**Where a newcomer gets lost**

- **No document tells this story end to end.** The top-level `README.md` is 10 lines and points to
  `RUNNING.md` (1,092 lines, mostly the solver). `infra/phase1/README.md` (636 lines) is in the order
  things were built. Its first line is "Phase 1: the coordinator on one instance (Nov 8)". Its sections
  are dated: "From GitHub (Nov 14)", "On real EC2 (Nov 13 ... the quota arrived that day)". There are
  two laptop sections ("Running it (laptop)" at 283, "Run on the laptop (Nov 9)" at 592), and the
  quota examples are c7g.4xlarge. See finding 2.
- **Two files are both called `status.json`.** The private `runs/RUN/status.json` (every 30 s) is read
  by `readout.py`, `qapctl status/stop`, `Coordinator.finish` and `collect.sh`. The public
  `public/runs/RUN/status.json` (every 5 min) is read by the website and the monitor. The docs do not
  always say which one they mean.
- **"phase1"** names the production infrastructure: paths, the IAM role `qap-phase1-instance`, and
  instance tags. Renaming would be churn, but the README should say what the name means now.
- **coord reads state files through a bench script.** `coord/common.py:10-11` puts `bench/` on
  `sys.path` and imports `State` and `solver_tables` from `bench/parallel.py` (finding 13).

---

## 2. Findings, ranked by value

Each finding says whether it would change what a running coordinator or worker does, or what it
writes to S3 (**changes behavior/format**).

### 1. `collect.sh` throws away a trace export that has small gaps, then reads every unit again, serially

*Category:* simplify (and a bug in collect). *Refs:* `infra/phase1/collect.sh:137-145, 151-177`;
`coord/export.py:146`; `coord/qapctl.py:425-456` (`write_nodes`).

- `export_run` returns 2 when any unit has no `nodes.txt` or any DNN node lacks its trace line. In that
  case it has still written everything else, and its manifest counts the gaps.
- collect.sh treats any non-zero exit except "nothing to export" as a failure. It adds "traces" to
  MISSING and deletes the whole export (`rm -rf "$EXPORTS/$RUN"`, line 144). Then `TRACED=0`, so it
  falls back to `qapctl nodes`. That is `write_nodes`, a serial subset of `export_run` (no thread
  pool) that reads every merged unit again. The comment at 148-150 records the cost: "a second read of
  every unit took tai60b's collect 74 minutes, then timed out".
- When the gap was a unit without `nodes.txt`, `write_nodes` hits the same gap and returns 2, and line
  172 deletes its output too. That run ends with no export and no node trace, after two full reads.
  When the gap was only DNN lines, the 74-minute path runs again.

*Proposed change:*

- Treat exit 2 as "kept, with gaps". Keep the export, print its last line, and add something like
  "traces (gaps: see manifest)" to MISSING.
- Drop the `qapctl nodes` fallback. A --trace run's node trace then always comes from the export. A run
  without --trace has no node trace either way: `write_nodes` also refuses, at `qapctl.py:432`.
- Either delete `write_nodes` and the `nodes` subcommand, or keep `nodes` as a by-hand command that calls
  `export_run` for the nodes only.

*Size:* collect.sh −20/+5; qapctl −35 if `write_nodes` goes. *Changes behavior/format:* no. It runs on
the laptop or GHA only; the coordinator, workers and S3 formats are untouched. *Risk:* low. Test it
against a local store with one unit's `nodes.txt` removed (`tests/node_trace_test.py` already builds
such stores).

### 2. Nobody can follow a run from launch to optimum without reading three histories

*Category:* clarity. *Refs:* `README.md` (10 lines), `infra/phase1/README.md` (636, chronological, dated
headings), `coord/README.md` (275), `RUNNING.md` (1,092).

This is Nathan's yardstick, and today the answer is "only by reading the dated sections in order".

*Proposed change:*

- Add a section of about 100 lines, "A run, start to finish", at the top of `infra/phase1/README.md` (or
  as `docs/run_lifecycle.md` linked from `README.md`). Follow section 1 above: each step names its script
  or function, what it writes, and where to look when it goes wrong (steps.txt, coordinator.log, the
  two status.json files).
- Replace the opening "Phase 1: the coordinator on one instance (Nov 8)" with what the directory is now:
  the EC2 production path, worker groups and hundreds of slots.
- Move the dated sections ("Run on the laptop (Nov 9)", "On real EC2 (Nov 13)", "From GitHub (Nov 14)",
  "Tested here") under a "History" heading, unchanged.
- In `coord/README.md`, call the two files "the private status" (`runs/RUN/status.json`) and "the public
  status" (`public/runs/RUN/status.json`) every time.

*Size:* +100 / ~0 removed (text moved). *Changes behavior/format:* no. *Risk:* none.

### 3. The `phase1` workflow's `launch` action can no longer start a run as runs are started now

*Category:* dead code. *Refs:* `.github/workflows/phase1.yml:8-9, 17-27, 51-54, 82`;
`infra/phase1/gha_setup.sh:96-111`; `infra/phase1/launch.sh:344-375`.

- Since worker groups arrived, every run is launched by `start.sh` with `--workers`, and launch.sh then
  creates a launch template and an Auto Scaling group (`create-launch-template`,
  `create-auto-scaling-group`).
- The workflow's role (`gha_setup.sh`) grants `ec2:RunInstances`, `iam:PassRole` and Describe, Update and
  Delete on groups. It does not grant creating a launch template or a group. So `action=launch` works
  only for the old single-instance mode, with no `--workers`.
- Its examples are `--recipe tho40 --type c7g.16xlarge`, for run `tho40-a` (Nov 14). The old repository's
  log shows the action last used on Nov 14-15.
- `collect` and `stop` are still useful, and `monitor.yml` tells readers to use `collect`.

*Proposed change:*

- Remove the `launch` choice and the `args` input and its checks (lines 26-27, 51-54, 82, the header
  example).
- Drop the `InstanceRolePass`, `LaunchTaggedComputeInstances` and `LaunchWith` statements from
  `gha_setup.sh`. That narrows the role; Nathan re-runs `gha_setup.sh`, an AWS action I did not take.

*Done Dec 5, further:* `stop` went too, and the role keeps only `collect.sh`'s reads, ahead of making
the repository private (GitHub ignores an environment's reviewer there). `phase1-readouts.yml` lost
its hourly schedule (on GitHub Free a private repository's environment secrets are ignored); it came
back on Dec 6, when the repositories were public again.
- Update "From GitHub (Nov 14)" in the README.

*Size:* workflow −20, gha_setup −10, README −15 [e]. *Changes behavior/format:* no, for runs. *Risk:*
low. It also tightens what a compromised workflow token could do.

### 4. Problem defaults are worked out twice, in `start.sh` and `laptop/solve.sh`, and recipe `PARAMS` mean nothing to `start.sh`

*Category:* simplify / clarity. *Refs:* `infra/phase1/start.sh:216-242`; `infra/laptop/solve.sh:55-73`;
`infra/phase1/recipes/tho40.sh`; `recipes/defaults.txt`.

- `solve.sh` says "the problem's defaults (as start.sh)" and copies the derivation of best known value,
  data, symmetry and params. The copies already differ:
  - solve.sh takes only `COORD` from a recipe, not `INSTANCE`, `EXTRA` or `ENV`;
  - it has no notes for a bad `.sln` or a missing params file;
  - its default units are `--budget 600 --steal-after 60`, against start.sh's 1200 / 300 (this one may
    be deliberate for a laptop, but it is not said).
  Today no recipe sets an `ENV`, or an `INSTANCE` or `EXTRA` the derivation would not produce, so the
  drift is latent.
- Inside start.sh, three near-identical awk one-liners (226-229) parse `type=`, `slots=` and `mem=` from
  the same line.
- `start.sh` reads `INSTANCE`, `EXTRA`, `ENV` and `COORD` from `recipes/P.sh` but never `PARAMS`. The params
  come from `defaults.txt`. So `recipes/tho40.sh` says `PARAMS=.../tho40.par` while start.sh runs
  `tho40c.par`. The recipe's PARAMS matters only to `launch.sh --recipe tho40` (by hand, or the stale
  workflow path of finding 3). A reader of the recipe is misled.

*Proposed change:*

- Add one helper, `infra/phase1/defaults.sh P` (or `defaults.py`, like `objstep.py`), that prints `%q`
  assignments (`BEST DAT EXTRA PAR TYPE SLOTS MEM COORD ENVV`). `start.sh` and `solve.sh` both `eval` it.
- One awk function for the `key=value` fields.
- A comment in `recipes/*.sh`, or in `defaults.txt`'s header, saying `PARAMS` there is for
  `launch.sh --recipe` only.

*Size:* −45 / +45 [e]. *Changes behavior/format:* no for EC2 runs. Laptop runs would start taking a
recipe's ENV and EXTRA; decide that explicitly. *Risk:* low-medium, since start.sh is the launch path.
Check with `start.sh --dry-run` for every problem in `defaults.txt` before and after, and diff the output.

### 5. The dive sampling options (`--dive-sample`, `--dive-weights`) are carried through five layers and never set

*Category:* simplify / dead options. *Refs:* `infra/phase1/node.sh:72-73, 274-276, 336-338`;
`infra/laptop/solve.sh:38-39, 111`; `coord/qapctl.py:154-157, 274, 300-301`; `coord/dives.py:121, 148,
186, 743, 802`; `coord/worker.py:449-450`; `tests/dives_test.py:72-73`.

- `ESTIMATE=solve:dive:b[:sample:weights]` and `DIVES=s:b[:sample:weights]` have a 4th and 5th field.
  node.sh splits them out, passes them as `--dive-sample` / `--dive-weights`, and they go into the run
  config's `dive.sample` / `dive.weights`. The worker turns them into `QAP_EST_SAMPLE` and
  `QAP_EST_SAMPLE_W`.
- No spec or recipe sets either field. All use 2 or 3 fields (`ESTIMATE=1.5:900:k1.5`,
  `DIVES=900:k1.5`). Sampling moved to `ESTIMATE_ENV="... QAP_EST_SAMPLE_DEPTHS=..."` (every est spec
  since `tho40-est`).
- node.sh's `--dive-env` filter excludes `QAP_EST_SAMPLE` and `QAP_EST_SAMPLE_W` (lines 281, 339), so
  those two settings can be reached *only* through the unused fields.

*Proposed change:*

- Drop the 4th and 5th fields and the two qapctl options, and the `sample`/`weights` parameters of
  `init_dives` and `estimate_flow`.
- Remove `SAMPLE` and `SAMPLE_W` from the filter's exclusion list, so `ESTIMATE_ENV="QAP_EST_SAMPLE=0.5"`
  still works.
- Keep the worker's `.get("sample", 1.0)` defaults, so a dives run created before the change behaves
  the same.
- While there, factor the duplicated `QAP_EST_` filter loop (node.sh 280-283 and 338-341) into one
  function.

*Size:* −30 [e]. *Changes behavior/format:* yes, for new runs only: their config no longer carries
`dive.sample`/`dive.weights`, while workers keep reading old configs with defaults. Deploy at a new
run, not into a live one. *Risk:* low. Run `tests/dives_test.py` (not in `make test`: finding 10).

### 6. The estimate's decision point is off in every recent spec and has never fired

*Category:* simplify (ask Nathan). *Refs:* `coord/dives.py:51-120` (`DECIDE`, `pilot_size`, `decision`,
`final_cost`, `decision_text`), `711-742` (`_decide_solve`), `806-828` (`check`), `634`;
`infra/phase1/start.sh:499-505`; `node.sh:277`; `specs/sko42-est.spec:15`, `sko49-est.spec:42`,
`wil50-est.spec:27` (`ESTIMATE_DECIDE=off`).

- The three newest estimate specs turn it off on purpose ("the dives run to the end whatever they cost").
  The older `tho40-est` and `tai50b-est` take the default 0.15.
- No collected run record contains "DECIDED TO SOLVE".
- About 130 lines plus the pilot bookkeeping. While a decision is pending, `check` re-reads the dives
  run's units every 120 s.

*Proposed change:* ask whether the decision point is still wanted. If not, remove it (−130 [e]). If yes,
make `off` the default and let a spec turn it on, since the default now surprises anyone reusing an old
spec.

*Changes behavior/format:* yes, for new estimate runs only: the default, and the run config's
`dive.decide`. *Risk:* low with `tests/dives_test.py --flow`.

### 7. `Worker._attempt` and `Worker._attempt_dives` duplicate their setup and supervision loop

*Category:* simplify. *Refs:* `coord/worker.py:227-366` and `424-495` (HEAD): `-F` stripping 258-263 and
434-438, the incumbent bound 265-266 and 441-442, env (now `_solver_env` in the working tree), `Popen`
293 and 468, the heartbeat loop 298-366 and 472-495.

The uncommitted `_solver_env` already merges the env part. What is left is a `_solver_flags(inc)`
(strip `-F`, the `-u` bound) and one `_supervise(proc, msg, unit, ...)` loop: wait, heartbeat, the
incumbent, the control flag. The dives loop is the solve loop without steals and incumbent signals.
Two copies of the heartbeat are how a fix lands in one and not the other.

*Size:* −45 [e]. *Changes behavior/format:* must not. This is the worker on live runs, so it ships with a
new run's commit only. *Risk:* medium. `tests/coord_test.py` (including `solverkill`) and
`tests/dives_test.py` cover both paths. Do it after the in-progress change lands.

### 8. The worker registry is written to S3 and read by nothing

*Category:* dead code. *Refs:* `coord/worker.py:114-115`: `runs/RUN/workers/<name>.json` with name,
CPU model, slots and start time, once per worker start.

No reader exists in coord, infra, the monitor, collect.sh, the tests or brixius-web (searched for
`"workers"` and `workers/`). `self.host` (line 113) is still used for the logs.

*Proposed change:* delete the two lines. Or, if Nathan wants the record, have `collect.sh` fetch it, so
that it is used.

*Size:* −2. *Changes behavior/format:* yes, a write to S3 goes, but nothing reads it. Deploy with a new
run. *Risk:* very low.

### 9. Small dead lines and misleading comments in coord

*Category:* clarity / dead code. Each is a few lines, and none changes behavior.

- `coordinator.py:71-75`, `_load_totals`. The comment says the `totals_key` fallback is for "runs
  created before Nov 5". In fact `_init_from_frontier` (line 786) writes `totals.json` as
  `{"last_seq": 0}` with no `totals_key`, so *every* run takes the fallback until its first save. Fix the
  comment, or write `totals_key` at init (that changes the format of a new run's first `totals.json`,
  harmlessly; the comment fix is enough).
- `coordinator.py:688`: `import subprocess` in `init_run` is unused; `_frontier_pass` imports its own.
- `readout.py:29`: `_h()` is unused.
- `tree.py:305-307, 324, 330-331`. `TreePublisher.update` says it returns "False when the run has no
  trace" but always returns True, so `publish`'s `if not self.update(pool): return False` is dead. Fix
  the docstring and drop the branch.
- `tree.py:347-384`, `write_dir` and `__main__` (`python3 -m coord.tree TRACE DIR`). It is documented in
  `coord/README.md:182`, but nothing calls it; brixius-web has its own `scripts/qap-tree.mts`. Keep it if
  Nathan uses it by hand, otherwise −38.
- `qapctl.py` docstring: `dives-export` is a subcommand (line 101) but is missing from the usage text.
- `qapctl results` (`partial_results`, 390-407) has no caller. It is the backfill for runs paused or
  stopped before Nov 21. At least `tho40-a` still has no `results_partial.txt` in its record. Run it
  once for such runs and then drop it, or keep it as is: not dead, just one-off.

*Size:* about −10 to −50.

### 10. Four tests run from no target, and nothing runs the tests on a push

*Category:* clarity / safety net. *Refs:* `Makefile:25` (`test:` bruteforce resume parallel coord
node-restart monitor settings-doc regression estimate sb rule10); node.sh's gates (`bruteforce resume
parallel regression dnncheck coord`); `.github/workflows/` (phase1, phase1-readouts, monitor: none
runs tests).

- `tests/warm_test.py` and `tests/unpublish_test.py` take seconds and need no solver, but are in no
  target.
- `tests/dives_test.py` and `tests/sample_test.py` need the solver and are only cited in the READMEs.
- Findings 5 to 7 change code that only `dives_test` checks.

*Proposed change:*

- Add `warm` and `unpublish` to `make test`. Add `make dives sample` targets, and list them in
  `coord/README.md`.
- Optionally, a push workflow that runs the no-solver tests (`monitor`, `warm`, `unpublish`,
  `node-restart`).

*Size:* +10. *Changes behavior/format:* no. *Risk:* none.

### 11. `launch.sh` defaults are from the Graviton days

*Category:* clarity. *Refs:* `infra/phase1/launch.sh:60-62` (`TYPE=c7g.4xlarge`, `LIMIT=120` minutes,
`DISK=32`, `REFERENCE=1`); its help text; `infra/phase1/README.md:283-290`.

`start.sh` always passes `--type`, `--limit`, `--disk` and `--no-reference` (start.sh:573, 606, 612), so
these defaults matter only to a by-hand launch (or the stale workflow, finding 3). There they launch a
Graviton instance for 2 hours with a reference run, which is not how any run is started now.

*Proposed change:* make `--type` required, with no silent c7g, or take the type from `defaults.txt`.
Fix the help text and the README example.

*Size:* ~10. *Changes behavior/format:* no. *Risk:* none.

### 12. Code for runs from before worker groups: `start.sh` add mode and `launch.sh --worker-only`

*Category:* dead code (ask). *Refs:* `infra/phase1/start.sh:621-629` (the `else` branch: launch N single
workers); `launch.sh:72, 97, 173` (`ROLE=worker`) and the worker user data.

This is reached only when adding workers to a run whose group `qap-RUN` does not exist, that is, a run
created before groups (about Nov 20).

*Proposed change:* if no such run will be resumed, remove both, about −40 [e], and make add mode fail
clearly for a run without a group.

*Changes behavior/format:* no, for any run with a group. *Risk:* low, once Nathan confirms that no
pre-group paused run (for example tho40-a, tho40-b) will be resumed with `add`.

### 13. coord imports the state-file reader from a bench script

*Category:* clarity. *Refs:* `coord/common.py:10-11` (`sys.path.insert(... "bench")`;
`from parallel import State, solver_tables`); `bench/parallel.py:110-253`.

The coordinator's core type, the solver's state file, lives in a benchmarking script. Readers of coord
do not expect it there, and anyone tidying `bench/` could break production.

*Proposed change:* move `State` and `solver_tables` to `coord/state.py` (or a small `py/qapstate.py`),
and have `bench/parallel.py` import from it.

*Size:* ~150 moved, ~6 changed. *Changes behavior/format:* no. It ships with the source tarball either
way. *Risk:* low. `make parallel coord nodetrace` cover it.

### 14. `readout.py` reads every unit of a run, where the status already has the counts

*Category:* simplify (in the spirit of Dec 1's "reads nothing that grows with the run"). *Refs:*
`coord/readout.py:104` (`b.count_by_status(run_id)`), called by `infra/phase1/readouts.py` for every run
of the last 30 days each time `phase1-readouts.yml` runs (hourly in principle).

- For a live wil50-size run, this is a read of 100,000 or more ledger items per run, from GitHub,
  against the table the coordinator queries.
- The private status read two lines earlier (`st = _status(...)`) carries `units`, the coordinator's own
  counts (`Coordinator.status`, from `Coordinator.counts()`).
- It is not the coordinator's process, so it cannot slow a tick. But it is load on the same partition,
  and the Nov 30 crash was a DynamoDB `InternalServerError` on that kind of query.

*Proposed change:* use `st["units"]` while the run is running. Use `count_by_status` only when there
is no status. Finished and stopped runs already use their stored `readout.md`.

*Size:* +3. *Changes behavior/format:* no. A readout's counts may lag by up to 30 s. *Risk:* very low.

### 15. Legacy-format code: mostly keep, but say why

*Category:* clarity. These read formats nothing writes any more, but a paused old run could still be
resumed, so I would **keep** them and only make the comments say which runs need them:

- `publish.py:71-72`: units without `by_depth` (units made before by_depth).
- `backend.py:92-97`: SQLite ledgers from before per-run queues (`ALTER TABLE messages ADD COLUMN run`),
  and `DROP INDEX IF EXISTS messages_vis`. Laptop ledgers only.
- `coordinator.ensure_queues` (588): not legacy-only. It also re-sends queued units after `drop_queues`
  on a pause or stop (qapctl 337, dives 725). Keep.

The one candidate to delete is `backend.py:92-97`, once the laptop ledgers under `infra/laptop/runs/`
that predate per-run queues are finished or abandoned: −5.

### 16. `monitor.yml`: a stray line

*Category:* clarity. *Refs:* `.github/workflows/monitor.yml:15`: "Nathan has edited this comment in order to
test commit policy."

Delete the line. Do not change the threshold: it comes from the site's `live.json`, and the backup's 15
minutes is stricter than CLAUDE.md's 20.

*Size:* −1. *Risk:* none.

---

## 3. Scripts, modules and workflows

Keep, remove or merge. "Record" means kept as the history of past runs or studies, not dead.

### coord/

| name | used by | recommendation |
|---|---|---|
| `coord/qapctl.py` | node.sh, start.sh, collect.sh, relaunch.sh, solve.sh, tests | keep. Drop `--dive-sample/--dive-weights` (5); `nodes` folds into `export` (1); `results` is one-off (9); add `dives-export` to the usage text |
| `coord/coordinator.py` | qapctl coordinator / init / local; dives.estimate_flow | keep. Comment fix and unused import (9) |
| `coord/worker.py` | qapctl worker (node.sh worker_loop, every worker) | keep. Merge the two attempts (7); drop the registry write (8) |
| `coord/backend.py` | everything in coord | keep. Legacy SQLite migration only after the old laptop ledgers are done (15) |
| `coord/common.py` | coord/* | keep. Move `State`/`solver_tables` in from bench (13) |
| `coord/publish.py` | Coordinator, qapctl publish / unpublish | keep |
| `coord/tree.py` | publish.py (TreePublisher); `__main__` by hand | keep. Dead branch (9); `write_dir`/CLI keep or −38 |
| `coord/dives.py` | qapctl dives / estimate / estimate-flow / dives-export; node.sh estimates | keep. Decision point: ask (6); sampling options (5) |
| `coord/export.py` | qapctl export (collect.sh) | keep. Exit 2 handling in collect (1) |
| `coord/readout.py` | Coordinator.finish, qapctl readout, readouts.py | keep. `_h` (9), counts from status (14) |
| `coord/sample.py` | qapctl init `--sample-from` (specs with SAMPLE) | keep |
| `coord/warm.py` | Coordinator (gc), worker (fetch) | keep. Add `warm_test` to `make test` (10) |

### infra/

| name | used by | recommendation |
|---|---|---|
| `infra/phase1/start.sh` | Nathan, relaunch.sh | keep. Shared defaults helper (4); pre-group add path (12) |
| `infra/phase1/launch.sh` | start.sh; phase1.yml launch (stale) | keep. Defaults (11); `--worker-only` (12) |
| `infra/phase1/node.sh` | every instance (user data) | keep. Shared QAP_EST filter function (5) |
| `infra/phase1/relaunch.sh` | Nathan (CLAUDE.md), monitor emails point to it | keep |
| `infra/phase1/collect.sh` | Nathan, phase1.yml collect | keep. Fix the export handling (1) |
| `infra/phase1/cleanup.sh` | Nathan, phase1.yml stop | keep |
| `infra/phase1/roll_workers.sh` | by hand (README) | keep |
| `infra/phase1/gha_setup.sh` | once, for the workflows' roles | keep. Drop the launch grants (3) |
| `infra/phase1/publish_setup.sh`, `public_s3.sh` | once, public bundle setup (launch.sh checks it) | keep |
| `infra/phase1/bk.py` | launch, start, collect, node, solve.sh, gha_setup | keep |
| `infra/phase1/compare.py` | node.sh after every run (compare.txt, "PASS: the optimum") | keep |
| `infra/phase1/objstep.py` | start.sh, solve.sh | keep |
| `infra/phase1/readouts.py` | phase1-readouts.yml | keep |
| `infra/phase1/recipes/defaults.txt` | start.sh, solve.sh | keep |
| `recipes/tho40.sh`, `tai50b.sh`, `tai60b.sh`, `nug30.sh` | start.sh (`COORD`, `INSTANCE`, `EXTRA`, `ENV`; not `PARAMS`: finding 4), launch.sh `--recipe` | keep. Note what PARAMS is for |
| `recipes/nug17.sh`, `nug30trace.sh`, `tho40ab*.sh`, `tho40sub.sh` | by-hand launches; 3 to 21 run records each | keep as record (the nug17 smoke is still handy) |
| `recipes/*.par` named by `defaults.txt` (tho40c, sko42_d2r10_sb_early_r12, sko49_d2r10_sb, wil50_d2r10_g150xl2_sb, ste36a/b/c, tai50b, tai60b) | start.sh, solve.sh | keep |
| `recipes/*.par` named by a spec (tho40c_cross5, _xbar4, _z03, tho40c_sb, wil50_d2r10*, tai50b_r9, _r12, sko42_d2r10_sb_early) | `specs/*.spec` | keep (spec inputs) |
| `recipes/tho40.par`, `nug30.par`, `sko42_d2r10_sb.par`, `tho40-ship0/32.par` | recipes and other .par files' lineage, run records | keep as record |
| `recipes/tai50b_gz0nm.par` | nothing (no spec, recipe, doc or record; Nov 18 laptop solve) | record only: say so in a comment, or move beside `infra/laptop/runs/tai50b-gz0nm/` |
| `recipes/tai50b.regions`, `tai60b.regions` | the .par files that include them | keep |
| `infra/phase1/specs/*.spec` | start.sh | keep (each a run's record) |
| `infra/laptop/solve.sh` | Nathan (CLAUDE.md) | keep. Shared defaults (4) |
| `infra/monitor/` (monitor.py, setup.sh, README) | the Lambda every 5 minutes | keep (deliberate) |
| `infra/phase0/` (bench.sh, launch.sh, collect.sh, cleanup.sh, summarize.py, dnntest.par) | nothing in the run path; node.sh cites `bench.sh` for its toolchain list; docs | keep as record (the CPU/BLAS benchmark of Nov 8-13) |

### Workflows, tests and the rest

| name | used by | recommendation |
|---|---|---|
| `.github/workflows/phase1.yml` | `collect` and `stop` by hand; `launch` stale | keep collect and stop; remove launch (3) |
| `.github/workflows/phase1-readouts.yml` | schedule | keep (readout counts: 14) |
| `.github/workflows/monitor.yml` | schedule, backup to the Lambda | keep; drop line 15 (16) |
| `Makefile` | node.sh gates, by hand | keep. Add warm, unpublish, dives, sample (10) |
| `tests/warm_test.py`, `unpublish_test.py` | no target | add to `make test` |
| `tests/dives_test.py`, `sample_test.py` | no target (READMEs cite them) | add targets |
| `bench/bench.py` | `make regression` and other targets | keep |
| `bench/parallel.py` | coord (State), tests, node.sh reference run | keep. Move State out (13) |
| `bench/envpar.py` | tests (node_trace, ship), RUNNING.md, experiments | keep |
| `bench/sample_estimate.py` | RUNNING.md, docs/distributed/plan.md | keep (documented tool) |
| `bench/paired_sample.py`, `dnn_bench.py` | docs and experiment reports only | keep as record |
| `tools/webtext.py` | CLAUDE.md (reading AWS docs) | keep |
| `python/qap.py`, `python/type.py` | nothing (2018 typewriter blog utilities) | not part of the solver: leave, or move to another repository; say so in README.md if kept |
