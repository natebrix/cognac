# Code review, December 3 2026: simpler, smaller, and as readable as 2000

Three independent read-only passes over `natebrix/cognac` at bb03c708, asked for Nathan's three
things: (a) what can be streamlined or simplified, (b) dead code, (c) where the code can read as
cleanly as the 2000 implementation (the `master` branch of `natebrix/qap`, which "was not perfect
but was fairly easy to understand"). The passes:

- **search** (`docs/review_dec3/search.md`): `bnb.C`, `branch.C`, `driver.C`, `state.C`, `estimate.C`,
  `settings.C`, `assign`, `console`, `util`, `stats`, `solution`, `qap`, `link1`, `sa_qap`, `lgb_train`;
- **bounds** (`docs/review_dec3/bounds.md`): `dnn.C`, `dnncut.C`, `fw.C`, `qpbnd*.C`, `dlap.C`,
  `linalg.C`, `mat.C`, `symeig.C`, `amx_gemm.c`, `boost.C`, `dnntest.C`;
- **coordinator and infra** (`docs/review_dec3/coord_infra.md`): `coord/`, `infra/`, workflows, `tests/`,
  `bench/`, `tools/`.

The evidence behind "dead": scratch builds linked with `--gc-sections` (every function nothing
reaches from `main`), all 320 `.par` files in the repository parsed for the rules, bounds and
settings they select, and a grep of every setting across recipes, `experiments/estimates`, `tests/`,
`bench/suites`, specs and `coord/`. "In use" means a current recipe or test selects it; "used only by
finished experiment X" is kept apart, as Nathan's call. The scratch builds and their logs were not
kept. **[v]** = checked by hand against the code after the review; **[r]** = the reviewer's finding,
read but not re-derived. Nothing has been changed by this review. Line numbers are bb03c708's; since
then 6076818b (each unit attempt's own `TMPDIR`) moved `coord/worker.py` by about 10 lines and
merged the worker's environment code that the coordinator review mentions.

## Status, Dec 3 evening: F's steps 1 and 2 done, with E1 and E2

Nathan approved F's steps 1 and 2, the console (E1), the FW improvement procedure (E2), learned
branching and `STORE_J_MATRIX`; then FW patience. Done, in two commits (922321b0, then FW patience):

- **A**: the retired row kind (`latest/settings.h`, "Retiring a setting"). No row is retired yet;
  the first commit leaves `--print-settings`, `--settings-table` and every recipe's hash as they were.
- **B1** learned branching, with `boost.C` and the three params files that selected rule 5; **B5**
  `STORE_J_MATRIX` (with `PARTIAL`, `adjust`, `use_J`, `reorder`), `HAVE_EVB3`, the `#else` sides of
  `INCORRECT_WEIGHT` and `BRANCH_USES_QPBND` (with `qpbnd_parametric2`, `init_w`), `WARMSTART`, the
  `if(0)`s and `RECORD_STDDEV`'s `#ifdef`s (its code kept); **B6** `sa_qap.C`, the dead QPB and
  matrix code (`qp_obj`, `permcols`, `rowdot`, `pbnd`, `qpb_heuristic`, the never-compiled `VUNROLL`)
  and the rest of the link map's list; **B8** the leaf of three or fewer calls `solveSmallQAP`.
- **B7, in part**: the params reader refuses rule 5 and bound codes 3, 6 and 7 (exit 1, naming why).
  Bound 5 stays (it runs as 0). FW patience (`fw.patience`, `-w`) followed, in a second commit: at
  Nathan's call it was deleted outright at this pause rather than retired, so the settings hash
  changed once (no run is paused to resume; older state files need `--allow-settings-change`).
- **E1** the console, `-a`, `-b`, `-c`, `-h`, `-l` and `log_matrix`; **E2** the improvement procedure's
  use inside `fw()` (bound 3: the last two Frank-Wolfe iterates' dual matrices). The procedure
  itself, `try_to_improve` (thesis §6.2), stays: bound 2 combines QPB's and GLB's with it.
- **B10** `make DNN=0` builds; `INCLUDES = -I.`; the version banner reads `[cognac]` (the website's
  log parser takes a bracketed line for the version and the next for the host, so it stays a line);
  the CP-form warning names the `cut.*` keys given. `cut.damp1` stays in the recipes until each
  problem's next run (hashed).
- **D1** `collect.sh` keeps an export that `qapctl export` wrote with gaps (exit 2) and says so;
  **D5, in part**: the worker no longer writes `runs/RUN/workers/*.json`.

`latest/bnbdrv` went from 1,301,992 to 1,157,392 bytes. Results are identical: 40 configurations
(the checked-in params files on nug12, rules 3, 10 and 12 on nug15, symmetry files, `-F`, a state
written at a depth limit, the estimator, the DNN ship, strong branching, and seven recipes, sko42 to
nug30, each from a node of its optimum) give the same stdout, node, DNN and strong-branching traces
and state files as the binary before, timings masked (after the second commit, the settings hash
aside); `make test` passes (resume included). Three finished experiments' build scripts still list
the removed objects
(`experiments/wil50_feasibility/roadmap/admm/cpadmm/build_pstep_bench.sh`,
`experiments/bound_lab/swapcuts/build.sh`, `docs/meschach_removal/build_timer.sh`): left as the record
of how those were built.

## Status, Dec 3 night: B2, B3, B4, B9 and the hash, at the pause

With no run to resume, Nathan set the settings hash aside ("we are in a great position to go ahead
and do all the simplifications that were otherwise held back"). So the held-back deletions went
outright, their names listed in `RETIRED` (an error with a note), and the hash changed once more:

- **B2** the cut phase's rounds form (`dnn_cut_rounds`, the 5-point, local-7, box and atomic
  separators, `g_box`, `g_l7`) and its rounds-only keys `cut.k5`, `k7`, `sub7`, `kbox`, `delta`,
  `pgate`, `nocap`, `damp1` and `equip`. `cut.cp` defaults to `100:1000`, so `tests/par/ship.par`,
  the one file that ran the rounds form, now runs the CP form; any other `cut.cp` value that does not
  parse stops the run. `cut.damp1 = 0.3` went from the 12 recipes that had it. A child still drops a
  type-8 (box) cut from an older state file's pool. The trace keeps its `cp 1` field (the analyses
  parse it).
- **B4** `dnn_cp_bound`, `cp_selftest`, `pool.cp` and the `dnncuts` make target
  (`experiments/dnn_cuts/README.md` names the commit to build its driver against).
- **B3** Anderson, Halpern and momentum (`dnn.momentum`, `dnntest -A`, `-W`, `-M`), `dnn.dscale*`,
  `DNN_FUSE`, `DNN_ADMM_WARM_BETA`, `DNN_ADMM_WARM_DAMP`, `DNN_R32`, and the `dnn.beta_sched` kinds
  and keys no recipe used (`rb`, `f2`, `force`, `freeze`, `nodes`; now an error). The Y/Z step is
  written twice (plain and CP), not four times. `dnn.dscale*`, `DNN_ADMM_WARM_BETA` and `pool.cp`
  were also on E7's list: they can come back from 93fe85a1 if a tai-b study wants them.
- **B9** `QAP_EST_CHILD_DNN` and the `DNN_CORE_AMX_*` knobs (the kernel keeps the values every run
  used).
- **The hash's special cases**: every policy key is hashed, defaults included (the `sb.*` keys
  without `sb.depths`, and `branch.la_exp` unset, were left out so that older state files kept
  resuming). **A**'s retired row kind (`RETIRED_POLICY`) went too: it had no row, and a hashed
  setting now goes only at a pause.

About 2,200 lines fewer (`dnncut.C` 1,337 lines out, `dnn.C` 612, `estimate.C` 110); `latest/bnbdrv`
went from 1,157,392 to 945,776 bytes. Results are identical: the 40 configurations give the same
stdout, node, DNN and strong-branching traces and state files as 93fe85a1, timings masked and the
settings lines aside (`ship_nug18` against 93fe85a1 on `ship.par` with `cut.cp = 100:1000`; the
only other difference is the `cut.damp1` warning, gone with the key).

Not done: C, D2 to D10, and E3 to E9.

## The headline

- **The 2000 design is still the spine, and the QPB side still reads like 2000** (`qpbnd_parametric`
  → `fw()` → `dlap()`, its changes measured speedups and fixes). The clarity went in two places:
  `bnb()` grew from 355 lines to 944, about 400 of them the DNN block inline, and `dnn_bound` is one
  960-line function whose Y/Z step is written three times, for experiment paths nothing selects.
- **About 7,000 of `latest/`'s 27,000 lines are dead or selected by nothing in use [e]**, 1,700 more
  if the console goes. None of those removals changes a current recipe's, test's or bench suite's
  results. `master`'s `latest/` is 17,000 lines, with the 2023 learned-branching upload in it.
- **One constraint governs every setting removal** (A below): the settings hash covers every policy
  setting at its default, so deleting a row, even one nothing sets, makes the new binary refuse
  every existing state file. A small change to the settings table first makes removals safe.

## A. Before removing any setting: keep the hash [v]

`hash_text()` (`settings.C:394-401`) hashes `name=value` for every recorded setting, defaults
included; only the `sb.*` family and `branch.la_exp` are special-cased (`settings.C:378-392`). Every
coordinator unit is a `-r` of a state file, and `read_state` refuses a different hash. So a binary
without, say, the `fw.patience` row refuses every unit of every existing run.

- **Proposed:** a retired row kind that keeps its place in the table, still hashes `name=default`,
  is not printed by `--print-settings`, and refuses any other value. Today's `RETIRED` table
  (`settings.C:157-166`) retires a name outright (an error), which is right only for rows that were
  never hashed. About +15 lines.
- Rows that are not hashed (run and diagnostic variables such as `QAP_EST_CHILD_DNN`), and the `sb.*`
  keys hashed only when set (`sb.screen`, `sb.exp`, `sb.shortlist`, `sb.reuse`, `sb.early`), can be
  deleted outright as long as no live run sets them.
- Every removal regenerates the golden dumps (`experiments/estimates/*/settings.golden`,
  `experiments/wil50_feasibility/fullrun/settings.golden`) in the same commit; with retired rows
  their hash lines do not change.

## B. Dead code: delete, no results change

Ranked by size. Each is selected by nothing in use; the full reports give the line ranges.

1. **Learned branching (rule 5): `lgb_train.C` (2,545), `learn.py` (581), `boost.C` (774), about 230
   lines in `branch.C`** [v]. `boost()` has no caller; `boost.C` is in no makefile (in 2000 either)
   and does not compile; rule 5 is selected only by `PARAM/buff.par`, `nug20_5.par` and
   `top_5.par`, which nothing names. Yet `branch_init` opens `lgb_init.txt` on every run
   (`branch.C:138`, `186`), a file in neither repository. Along the way: `row_variance` and
   `col_variance` use the running sum where the mean belongs, and `lgb_train.h` uses the include
   guard `CONSOLE_H`. Have the params reader refuse rule 5. (The bounds pass called `lgb_train.C`
   "the working version, which branching uses"; the search pass's link map and the grep show
   otherwise.)
2. **The cut phase's rounds form, about 750 lines** [r] (bounds 2). Every recipe that sets
   `cut.zone` uses `cut.cp`; only `tests/par/ship.par` runs `dnn_cut_rounds` and its box, local-7,
   5-point and atomic separators. Add `cut.cp = 100:1000` to `ship.par` first (its two tests compare
   a run with itself), then delete them, the globals `g_box` and `g_l7`, and nine rounds-only
   settings as retired rows. Keep decoding type-8 cuts in pools.
3. **The experiment paths in `dnn_bound`, about 540 lines** [r] (bounds 1): Anderson and Halpern
   (dnntest only, measured at 1.7x and 1.9x the CPU), momentum (measured negative), `dnn.dscale*`,
   `DNN_FUSE`, `DNN_ADMM_WARM_BETA`/`DAMP`, the unused `beta_sched` kinds and `DNN_R32`. They are why
   the Y/Z step is written three times. Keep `prototype_cert`, `stall_window`, both `proj_psd` modes,
   `elim`, `cp_extrap` and lazycert: those are in use.
4. **`dnn_cp_bound`, `cp_selftest` and `pool.cp`, about 370 lines** [r] (bounds 3). Only a finished
   experiment's driver (`experiments/dnn_cuts`, the `dnncuts` make target) reaches them.
5. **Compile-time switches untouched since 2000, about 350 lines** (search F3). `STORE_J_MATRIX` is
   never defined [v], so `disallowed()` returns false and its 22 call sites do nothing; `PARTIAL`,
   `adjust` and `use_J` go with it. `HAVE_EVB3` is never defined (its code was never in the
   repository) [r]. `INCORRECT_WEIGHT` and `BRANCH_USES_QPBND` are always on, so their `#else` sides
   are dead, and `qpbnd_parametric2` and `init_w` with them [r]. Keep `RECORD_STDDEV`'s code, drop
   its `#ifdef`s (the state file format reads it).
6. **Unreachable since its caller left: `sa_qap.C` (295)** [r]; dead QPB and matrix code,
   `qp_obj`, `permcols`, `rowdot`, the never-compiled `VUNROLL` blocks (the one at `linalg.C:293`
   would be wrong if compiled), about 200 [r]; and the rest of the link map's list (search F15),
   about 200 [r]. Three finished-experiment build scripts list `sa_qap.o` and `lgb_train.o`.
7. **Bound codes 3, 5, 6 and 7, and FW patience, about 270 lines** [r] (search F10, bounds 7). No
   `.par` file selects them. Code 5 is code 0 under another name, code 6 is the parametric bound
   without EVB3, and code 7 has no case in the bound switch, so `bound` is used uninitialized: a
   latent bug the reader lets through. Refuse 3, 5, 6 and 7 with a message naming the replacement.
   FW patience (`fw.patience`, `-w`) was neutral on the large suite (`bench/LOG.csv`, Oct 26); retire
   its row. The improvement procedure behind code 3 is thesis §6.2: Nathan's call (E2).
8. **`solveSize3QAP` (85 lines) duplicates `solveSmallQAP`** [v]: the same six permutations in the
   same (lexicographic) order, the first minimum kept by a strict `<`. Make the leaf `<= 3` call
   `solveSmallQAP` and delete it; results identical, ties included.
9. **`QAP_EST_CHILD_DNN` (about 105 lines in `estimate.C`)** [r], kept "off by default, as a negative
   result" (`experiments/estimates_nov19`); not hashed, so it goes outright. **`DNN_CORE_AMX_*`**
   (about 30) [r]: read with `getenv`, refused by bnbdrv, bit-identical by the file's own comment,
   and wrongly presented as usable in `RUNNING.md:788`.
10. **Small fixes.** `make DNN=0`, which `RUNNING.md:11` documents, does not build [v]: `state.C`
    includes `settings.h` only under `HAVE_DNN` but calls `settings_record()` always (move one
    include, or retire `DNN=0`). `cut.damp1 = 0.3` is in 18 recipes and ignored by the CP form in all
    of them [v], and every worker prints a warning about it that names the old environment
    variables: drop it from each problem's recipe at its next run (not a live run's: it is hashed).
    `INCLUDES = -I$(EVB3) -I./` expands to `-I -I./`. `qap_version_info` says "[Jan 1, 2023]".

## C. Clarity against 2000: restructure, results bit-identical

These move code rather than delete it. Each must leave `QAP_NODE_TRACE`, `QAP_DNN_TRACE` and
`QAP_SB_TRACE` byte-identical on a configuration with the DNN, a cut phase, `pool.on`, `sb.depths`
and a dive, and pass `make test` and the bench reference. One commit each.

1. **`bnb()` back to the 2000 loop** (search F2). Pop, `pick_param`, the bound switch, leaf,
   fathom, branch, push are all still there, buried among per-node setting reads (about 30
   `setting_*` calls and `sscanf` of `cut.grid`, `cut.kbox`, `cut.pgate` each time a cut phase runs),
   the warm start, pool decode, retry, the strong-branching hand-off and the dive's child sampler.
   Give each a named function the loop calls in one line: `dnn_node_bound`, `choose_dive_child`,
   `sb_filter_children`, `checkpoint_if_due`. About 600 lines moved; `bnb()` back to about 400.
2. **One place builds `DNNParams`** (bounds 4). Three hand-copied blocks fill it
   (`bnb.C:1609`, `bnb.C:690`, `estimate.C:246`; they already differ), `dnn_bound` reads about ten
   settings itself, and the constructor holds the pre-Nov 7 defaults, so dnntest's default mode
   tests a configuration no recipe uses. One `dnn_params_from_settings()`, the constructor's defaults
   the registry's. bnbdrv's results do not change; dnntest's default mode does, until the
   `dnn_test.py` modes that need the old values pass them explicitly. In 2000 everything `qpbnd`
   used arrived in `QPBParams`.
3. **`dnn_bound` as a driver over named steps**, after B3 (bounds 1): setup, R-step, Y/Z step (plain
   and CP), check (certificate, give-up, stall), finish. The model is 2000's `fw()`, a loop of about
   150 lines whose body names its steps. Keep the `long double` accumulators.
4. **`select()`** (search F8): rules 4, 7, 8, 9, 10, 11 and 12 repeat one dispatch, differing only
   in trailing positional flags (rule 12's `false, loose_hybrid, !loose_hybrid, loose_hybrid ? 2 : 1`).
   A `LookaheadOpts` per rule in one table. The U_dB/ycov shortlist and its interleave exist in three
   copies (search F7): one helper, with the tie order kept exactly, since ties pick the line.
5. **`dnn_strong_branch`** (search F12): lift `eval_at` and `run_stage` out of the function into
   file-level functions over a context struct, and move its doc comment from above
   `compute_dnn_ycov` to above it.
6. **Small ones** (search F14): `est_factor` and `score_exponent` reach `bnb()` as a side channel
   (read even when unset); `cut.regions` is parsed twice; comments sit above the wrong functions.

## D. Coordinator and infra

1. **`collect.sh` throws away a trace export with small gaps** [v] (`collect.sh:137-145`). `qapctl
   export` exits 2 when a unit lacks `nodes.txt` or a DNN line, having written everything else and
   counted the gaps in its manifest; collect deletes the export and falls back to `qapctl nodes`, a
   serial second read of every unit (the path that took tai60b's collect 74 minutes, then timed
   out), which fails again on a missing `nodes.txt`. Keep the export on exit 2, note the gaps, drop
   the fallback. Laptop and GitHub only; nothing a run writes changes.
2. **No document follows a run from launch to optimum.** `infra/phase1/README.md` is in the order
   things were built ("Phase 1: the coordinator on one instance (Nov 8)"). A section of about 100
   lines, "A run, start to finish" (the coordinator review's section 1 is a draft), with the dated
   sections under History, and "the private status" and "the public status" for the two
   `status.json` files every time.
3. **`start.sh` and `infra/laptop/solve.sh` each work out a problem's defaults**, and the copies
   already differ; `start.sh` ignores a recipe's `PARAMS` (`recipes/tho40.sh` names `tho40.par`,
   start.sh runs `tho40c.par`). One helper both call, checked with `start.sh --dry-run` per problem.
4. **The `phase1` workflow's `launch` action** cannot create the launch template and worker group
   `launch.sh` makes for every run now; last used Nov 14-15. Keep `collect` and `stop` (E5).
5. **Options carried and never set:** `--dive-sample` and `--dive-weights` through five layers
   (sampling moved to `ESTIMATE_ENV`'s `QAP_EST_SAMPLE_DEPTHS`); the worker registry
   `runs/RUN/workers/*.json`, written and read by nothing [v].
6. **`Worker._attempt` and `_attempt_dives`** duplicate their flags, incumbent bound and heartbeat
   loop (6076818b merged their environment). One supervision loop; ships with a new run's commit only.
7. **`State` and `solver_tables`, the coordinator's reader of state files, live in
   `bench/parallel.py`** (`coord/common.py:10-11`); move them to `coord/`.
8. **`readout.py` counts a run's units by reading the ledger** each time the readouts workflow runs,
   though the private status already carries the coordinator's counts: load on the table the
   coordinator queries (the Nov 30 crash was a DynamoDB error on that kind of query).
9. **Tests:** `warm_test` and `unpublish_test` (seconds, no solver) and `dives_test`, `sample_test`
   are in no Makefile target, and no workflow runs tests on a push.
10. **Small:** `launch.sh`'s defaults are from the Graviton days (`c7g.4xlarge`, 120 minutes, a
    reference run); `_load_totals`' comment says its fallback is for runs before Nov 5 when every run
    takes it until its first save; an unused import and helper; `TreePublisher.update` always returns
    True; `dives-export` is missing from qapctl's usage; a stray line in `monitor.yml:15`.

Old-format readers (units without `by_depth`, SQLite ledgers before per-run queues) should stay
while a paused old run could resume; say so in their comments.

## E. Nathan's calls

1. **The console and `-c`, `-a`, `-b`, `-h`, `-l`** (about 1,700 lines; the binary 1,045,736 → 986,752
   bytes). Its one recent user is the finished `wil50_feasibility/solvers/qpb_depth` (Nov 6). If it
   stays, move its `log_matrix` hooks out of `bnb()`.
2. **The FW improvement procedure** (thesis §6.2, about 230 lines with bound code 3): no tree result
   depends on it, but it is the only implementation.
3. **The `sb.*` options only `tests/sb_test.py` selects:** `sb.screen`, `sb.exp`, `sb.shortlist`,
   `sb.reuse = 1`, `sb.gap` (up to about 250 lines), once the Dec 1-3 experiments are settled. All
   but `sb.gap` go without a retired row.
4. **The estimate's decision point** (about 130 lines in `coord/dives.py`): off in the three newest
   estimate specs and never fired in a collected run. Remove it, or make off the default.
5. **The `phase1` workflow's `launch`** (D4), and the role's grants behind it (`gha_setup.sh`).
6. **Adding single workers to a run from before worker groups** (`start.sh` add mode's else branch,
   `launch.sh --worker-only`, about 40 lines): only for resuming a pre-group run such as tho40-a or
   tho40-b with `add`.
7. **Features only finished experiments select:** rule 11 (`nug30_record`; one table row after C4,
   keep), `cut.maxdepth`, `cut.xbar`, `pool.cp`, `child_bounds` (`dnntest -C`), `QAP_XBAR_DEBUG`,
   `dnn.dscale*` (a tai-b lever?), `DNN_ADMM_WARM_BETA` (the `tho40c_cross5` arm, never run).
8. **37 `latest/PARAM` files nothing names.** The instance-named ones are the no-`-p` defaults and
   stay; the leftovers (`2_all`, `cheap`, `strong`, `weak`, `nug*b`, ...) could move to
   `PARAM/archive/`.
9. **`python/qap.py`, `python/type.py`:** the 2018 typewriter blog utilities, not the solver.

## F. An order that keeps every step checkable

1. **The retired row kind** (A). Small, no results change, and it makes the rest safe for paused runs.
2. **Deletions that touch no setting row:** B1, B5, B6, B8, `boost.C`, the `DNN=0` include, D1, D5's
   registry write, the small fixes. Results identical by construction: `make test`, the bench check.
3. **Deletions behind retired rows:** B2 (after `ship.par` moves to `cut.cp`), B3, B4, B7, B9;
   `cut.damp1` out of each recipe at that problem's next run.
4. **The restructuring** (C1 to C5), one commit each, each with byte-identical traces.
5. **Coordinator changes** (D3 to D8) with a new run's commit: a live run's workers keep the code
   they booted with.
