# cognac review: the search and its plumbing (`latest/`)

> One of three reviewer reports, kept as written; `docs/review_dec3.md` ranks and checks them. Line
> numbers are bb03c708's. The scratch builds and logs it cites were not kept.

Reviewer 1 of 3. Scope: `bnb.C/.h`, `branch.C/.h`, `driver.C`, `state.C/.h`, `estimate.C/.h`,
`settings.C/.h`, `assign`, `console`, `util`, `stats`, `solution`, `qap`, `link1`, `sa_qap`,
`lgb_train`, `learn.py`, `makefile`, `latest/PARAM/*.par`. Code at `natebrix/cognac` `main`
`bb03c708`; the 2000 code read from `master` of `/home/user/qap` with `git show` (not checked out).
Written Dec 3, 2026 (Pacific). Read-only: nothing in either repository was edited.

How the evidence was gathered:

- **Build.** A copy of `latest/` was built in the scratchpad (`review/search-build/latest/`) with
  `-O2 -ffp-contract=off -Wall -Wextra -Wunused -ffunction-sections -fdata-sections`. It was linked
  with `-Wl,--gc-sections -Wl,--print-gc-sections`, which lists every function nothing reaches from
  `main` (`gc.log`, `gc_text.txt`). The build log has 677 warning lines (`build.log`).
- **Second build.** A variant (`search-build/latest2/`) dropped the `-b`/`-c`/`-a`/`-h` dispatch
  from `driver.C` and the `BRANCH_BUFF` case from `branch.C`. It lists what those modes alone keep
  alive.
- **Parameter files.** All 320 `.par` files in the repository were parsed with a token-stream
  emulation of `qap_read_params` (`review/tools/parscan.py` → `review/pars.json`) and grouped by
  location (`review/tools/classify.py`). The 36 that do not parse are settings-only files for
  `dnntest`.
- **Settings.** Every settings key and environment variable was grepped across the selector set:
  recipes, `experiments/estimates`, `tests/`, `bench/`, `coord/` and `infra/`.

"Selected by" below means a non-default value in one of:

- `infra/phase1/recipes/` (`defaults.txt` and the files it names);
- `experiments/estimates/*/*.par`;
- `tests/par`, `tests/params`, or `tests/*.py`;
- `bench/suites` (the bench reference uses `PARAM/default.par`).

Settings dumps (`settings.golden`, `log.txt`) list every key and are not counted as selecting it.

---

## 1. Overview: the search today against 2000

**2000 (`master`).**

- `driver.C` (378 lines) parses flags, reads the QAP, the `.par` levels and the symmetry file, and
  calls `bnb()`, `estimate()` or the console.
- `bnb()` is one loop of **355 lines** (bnb.C 235-589 on master):
  - pop a node;
  - `pick_param` picks its level from the relative gap and depth;
  - reduce;
  - one `switch` on the level's bound type;
  - enumerate nodes with three or fewer left;
  - fathom;
  - `branch()`, which picks a line by the level's rule and makes the children;
  - push, or take one child in a dive.
- Every policy decision is a column of the `.par` file (`BNBParameters`), so the `.par` file
  explains a run.
- `branch.C` (2,581 lines) was already the weak part (Nathan's own 12/5/2022 note at branch.C:9:
  "poorly factored and overly complex"). `master` also carries the Feb 2023 learned-branching
  upload (`lgb_train.C`, `boost.C`, `learn.py`, rule 5).

**Today.**

| file | 2000 | today | where the growth is |
|---|---|---|---|
| bnb.C | 915 | 2,435 | DNN bound, cut phase, pool and retry inline in `bnb()`; strong branching (`dnn_strong_branch`, ~500 lines); checkpoints and `-U`; node trace; dive child choice |
| `bnb()` itself | 355 | **944** (1294-2237) | the DNN block alone is ~400 lines (1575-1980) |
| branch.C | 2,581 | 2,625 | 2023 scorers removed; rules 8-12, DNN marginals, U_dB, size score added to the lookahead functions as trailing flags |
| driver.C | 378 | 781 | settings flags, `-o/-r/-k/-t`, `-U`, `-x`, `-w`, cut regions |
| estimate.C | 275 | 1,012 | survivor dives (392-730), child probes (225-320) |
| state.C / settings.C | none | 600 / 478 | resumable state (versions 1-10); the settings registry and its hash |

**What 2000 did better.**

- `bnb()` read top to bottom on two screens, and every branch in it was a level policy from the
  `.par` file.
- Today the loop body is interleaved with, at every node:
  - settings reads and string parsing (`cut.grid`, `cut.kbox`, `cut.pgate` and others);
  - the DNN warm start, pool decode, retry and trace;
  - the strong-branching hand-off;
  - the dive's child sampler.
- The 2000 loop is still in there: pop, `pick_param`, the bound switch, leaf, fathom, branch,
  push. It is buried.

**What today does better, and must keep.**

- The settings registry: one table, a hash in every state file, refusal on mismatch.
- Resumable state files with old versions still readable.
- Traces.
- Tests and the bench reference.

**The proposal in one line.** Keep the 2000 loop as the spine and give each modern addition a
named function the loop calls in one line: `dnn_node_bound`, `choose_dive_child`,
`checkpoint_if_due`, and strong branching, which already is one. Build the DNN and cut parameters
once from the settings, not per node. Remove the 2023 learned-branching code and the compile-time
switches that have been off since 2000.

None of the removals in section 2 changes any result a current recipe, test or bench suite
produces. Two items do touch results only on ties or in modes nothing selects, and each says so.

---

## 2. Findings, ranked by value

Notation:

- "Lines" is lines removed (−) or moved/changed (~). [e] marks an estimate.
- "Results" is whether the search tree, the bounds or the node order change for anything that
  selects the code today.

### F1. Learned branching (rule 5) and `lgb_train.C` are dead: about 2,800 lines of C++ and 581 of Python

- **Category:** dead code.
- **Where:**
  - `latest/lgb_train.C` (2,545 lines), `latest/lgb_train.h`;
  - `branch.C:118-145` (lgb globals, `read_array`, `read_lgb_coeffs`), the lgb parts of
    `branch_init` and `branch_shutdown` (160-212);
  - `branch.C:498-560` (`mean_center`, `stretch`, `squeeze`, `force_to_size`);
  - `branch.C:563-592` (`row_variance`, `col_variance`);
  - `branch.C:594-681` (`select_index_lgb`);
  - the `BRANCH_BUFF` case in `select()` (2437-2441);
  - `BRANCH_BUFF`/`BUFF_BND` in `util.h`;
  - `latest/learn.py`; `PARAM/buff.par`, `nug20_5.par`, `top_5.par`;
  - `makefile` OBJS.

**Evidence.**

- `boost()` in `lgb_train.C` is never called. The only reference is a commented-out
  `//u_row_sum[di] = boost_(ufill);` in `select_index_lgb`. `--gc-sections` dropped 101 sections
  from `lgb_train.o`, the whole file.
- Rule 5 is selected only by `PARAM/buff.par`, `nug20_5.par` and `top_5.par`, which no recipe,
  test, bench suite or experiment names.
- Rule 5 needs `lgb_init.txt`, which is in neither repository. Yet `branch_init` calls
  `read_lgb_coeffs()` on **every run**, opening `lgb_init.txt` in the working directory
  (branch.C:138). It reads zero coefficients when the file is absent, and whatever is there if a
  stray file exists.
- `row_variance`/`col_variance` have a bug: they compute the mean `m` and then use the running sum
  `s` in its place (`s += (U[i][j] - s)*(U[i][j] - s)`), so they do not return a variance.
- `lgb_train.h` uses the include guard `CONSOLE_H`, the same as `console.h`. Any file that included
  both would silently lose one.
- `learn.py` is the trainer that writes `lgb_train.C` (its `function_start` and code-writer
  helpers). It was part of the Feb 2023 op23 upload to `master`, not of the 2000 run.
- `boost.C` (774 lines, bounds reviewer's list) is the same family and is not in the makefile at
  all.

**Proposed change.**

- Delete `lgb_train.C/.h`, `learn.py`, the rule 5 code above, the three PARAM files, and
  `lgb_train.o` from OBJS.
- Have `qap_read_params` reject rule 5 (and bound 7, F10) with a message pointing at the `master`
  archive.

| | |
|---|---|
| Lines | about −2,551 (lgb_train) and −230 [e] in branch.C, util.h and the makefile; −581 (learn.py) |
| Results | unchanged. Nothing current selects rule 5. The every-run `lgb_init.txt` read only allocates an empty array. |
| Old files | state files do not store rules (the `.par` is separate), so they stay readable. A `.par` with rule 5 would be refused; only the three unreferenced files above have one. |
| Risk | low |

Three finished-experiment build scripts list `lgb_train.o` (and `sa_qap.o`) in their own object
lists and would need the name dropped, or be left as historical:

- `experiments/bound_lab/swapcuts/build.sh`
- `experiments/wil50_feasibility/roadmap/admm/cpadmm/build_pstep_bench.sh`
- `docs/meschach_removal/build_timer.sh`

The archive keeps all of it.

### F2. `bnb()` grew from 355 lines to 944: give each modern addition a named function and restore the 2000 loop

- **Category:** clarity (against 2000).
- **Where:** `bnb.C:1294-2237`.

**What is in the loop today**, beyond the 2000 steps:

- **Checkpoint and incumbent file** (1354-1388).
- **The FW patience setup** (1511-1521), dead per F9.
- **The DNN bound** (1575-1980, ~400 lines). It covers:
  - eligibility;
  - building `DNNParams` from about 15 `setting_*` calls;
  - the warm start from the parent;
  - pool decode and `pool.cp`;
  - the solve;
  - `dnn.retry`;
  - the cut phase, whose `DNNCutParams` are rebuilt from about 30 `setting_*` calls with `sscanf`
    of `cut.grid`, `cut.kbox` and `cut.pgate` **every time a cut phase runs** (1766-1830);
  - xbar/ycov extraction;
  - the DNN trace line.
- **The sb hand-off and `sb.reuse` child filtering** (1990-2063).
- **The dive's child sampler**: `est.xbar`, `QAP_EST_CHILD_QPB`, about 90 lines (2075-2163).
- **The console training log hook** (`log_matrix`, 1561 and 2069).

**Evidence that the setting reads are per node.**

- `setting()` (settings.C:326) runs `settings_load()` and a `find(name)` on each call.
- The `static const` locals are read once, but the `dp.*` and `cp.*` assignments are not.
- The cost is negligible next to an ADMM solve. It hurts readability, not speed.

**Proposed change.** Move without rewriting:

1. `static DNNParams dnn_params_from_settings()` and `static DNNCutParams cut_params_from_settings()`,
   built once at the first DNN node. Per node, only the node fields are set (`hopeless_after*`,
   `warm_primal`, `regions`).
2. `static bool dnn_node_bound(Node &node, int m, QAP *qr, MAT *U, ..., DNNNodeResult &out)`, which
   holds lines 1590-1980. It returns `dnn_ran`, `dnn_lb`, `dnn_fathomed`, `dnn_fate` and the
   `save` state for the children.
3. `static int choose_dive_child(...)`: lines 2075-2163.
4. `static void sb_filter_children(...)`: 2042-2063.
5. `static void checkpoint_if_due(...)`: 1354-1388.

After that, `bnb()` should be about 350-400 lines [e] and read like the 2000 loop with five
one-line calls.

| | |
|---|---|
| Lines | ~600 moved [e]; −60 [e] from building the params once |
| Results | unchanged if done mechanically. The `setting_*` values are fixed for a run, so building them once yields the same `DNNParams`. |
| Risk | medium: a hot loop with many shared locals (`save`, `pool_in`, `pool_mid`, `dnn_lb`, `dnn_fate`). |

How to verify:

- Byte-identical `QAP_NODE_TRACE`, `QAP_DNN_TRACE` and `QAP_SB_TRACE` before and after.
- Cover a test with the DNN, a cut phase, `pool.on`, `sb.depths` and a dive (tests/sb_test.py and
  estimate_test.py already exercise each).
- Run the bench reference.

### F3. Compile-time switches that have been off (or on) since 2000: `STORE_J_MATRIX`, `HAVE_EVB3`, `INCORRECT_WEIGHT`, `BRANCH_USES_QPBND`, `RECORD_STDDEV`, `if(0)`

- **Category:** dead code / clarity.
- **Where and evidence:**

| switch | state | where |
|---|---|---|
| `STORE_J_MATRIX` | never defined (`util.h` has it commented out) | `assign.C` (10 blocks, 94 lines), `assign.h:185-199`, `branch.C:2223-2255` (`scan_and_disallow`), `branch.C:2321` (the `use_J` block in `select()`) |
| `HAVE_EVB3` | never defined; `evb3.h` is not in the repository | `bnb.C:10`, `:991` (a second copy of the `use_EVB3` declaration), `:1494`; `console.C:10`, `:619`, `:786`; `driver.C:29` |
| `INCORRECT_WEIGHT`, `BRANCH_USES_QPBND` | always defined (`branch.C:36-37`) | six `#ifdef/#else/#endif` triples at `branch.C:797`, `845`, `1504`, `1609`, `1772`, `2031`; the `#else` sides (the "correct" weight, `qpbnd_parametric2`) are dead |
| `RECORD_STDDEV` | `#define`d unconditionally (stats.h) | nine `#ifdef`s in `stats.C`, two in `state.C` |
| `if(0)` blocks | constant | `branch.C:1795` and `2051` (`weighted_row_sum`, `weighted_row_col_sums`); commented `//#define WARMSTART` (`branch.C:97`) |

Consequences of `STORE_J_MATRIX` being off:

- `QAPAssignment::disallowed()` is `return false` (assign.h:198).
- So the **22** `if(assign.disallowed(i,j)) continue;` and penalty checks across `branch.C` and
  `assign.C` (441, 562) are no-ops.
- `PARTIAL` is only ever set in `adjust()`, which nothing calls (gc). So the `p[i]==PARTIAL`
  branches are dead.
- `BranchParameters::use_J` and `bnb()`'s `use_J` local are written and only read under
  `STORE_J_MATRIX`.
- `binary_branch` is commented out (`branch.C:2591-2620`) but still declared in `branch.h`.

**Proposed change.**

- Delete the dead sides.
- For `RECORD_STDDEV`, drop the `#ifdef` lines and keep the code: the state file format is
  unchanged.
- Delete `disallowed()`, `disallow()`, `allow()`, `adjust()`, `isInvalid()`, `PARTIAL`, `use_J`
  (BranchParameters, `set_branch_parameters`, bnb.C 1306/1526/1555/2003/2388) and the
  `binary_branch` declaration.

| | |
|---|---|
| Lines | about −350 [e] |
| Results | unchanged: `disallowed()` is constant false and the defines' live sides stay |
| Old files | state.C keeps its `RECORD_STDDEV` code, so versions 1-10 read as before |
| Risk | low |

This is the clarity 2000 lacked too: `master` has the same switches.

### F4. Prerequisite for removing any setting: keep the settings hash and the golden dumps stable

- **Category:** streamlining (enabler for F9, F10, F12).
- **Where:** `settings.C:373-401` (`recorded`, `hashed`, `hash_text`), `state.C:439-447`.

**Evidence.**

- The hash is FNV-1a over `name=text\n` for every `SET_POLICY` and `SET_EXPERIMENT` row in table
  order, **defaults included**. The `sb.*` and `branch.la_exp` special cases are the exception.
- Deleting a row such as `fw.patience`, `branch.weighted` or `branch.weight` changes the hash of
  every run.
- `read_state` refuses a mismatch unless `--allow-settings-change`.
- **Every coordinator unit is a `-r` of a state file** (`coord/worker.py:281`, and the dives at 454).
  So a binary built after such a removal fails every unit of any existing run it is given.
- Separately, `experiments/estimates/*/settings.golden` and
  `experiments/wil50_feasibility/fullrun/settings.golden` are full dumps, hash included. The
  laptop scripts diff them before every run (`fullrun_check`; estimates README, "A setting changes
  only in a commit that means to change it, with the golden regenerated").

**Proposed change.**

- Add a row kind `RETIRED(key, def)` that stays in its table position:
  - hashed at `def` exactly as now;
  - not printed by `--print-settings`;
  - refused (`die`) if a `.par` or flag sets it to anything but `def`.
- Retiring a key is then a one-word change that leaves the hash unchanged.
- Regenerate the goldens in the same commit; their hash lines will not change.
- Rows that are not hashed (`ENVVAR ... SET_RUN`/`SET_DIAGNOSTIC`, such as `QAP_EST_CHILD_DNN` and
  `QAP_XBAR_DEBUG`) and the "hashed only when set" `sb.*` keys (`sb.early`, `sb.reuse`, `sb.exp`,
  `sb.shortlist`, `sb.screen`) can be deleted outright. They change the goldens' text but no
  hash, as long as no live run sets them.

| | |
|---|---|
| Lines | +15 [e] |
| Results | unchanged |
| Risk | low. Without it, every policy-row removal is a hash break that Nathan would have to time for when no run is live or paused. |

### F5. The console (`-c`, `-a`), `-b`, `-h`, `-l` and the ML training log: no current user

- **Category:** dead code (Nathan's call: these are 2000-era tools).
- **Where:**
  - `console.C` (1,079 lines; 2 lines differ from `master`), `console.h`;
  - `driver.C:223-266` (flags) and `723-733` (dispatch);
  - `bnb.C:2239-2258` (`benchmark`), `2322-2403` (`pop_alt`, `find_suboptimal`);
  - `bnb.C:1240-1290` (`log_matrix`) and its two hooks (1561, 2069);
  - `branch.C:2257` (`reorder`, reached only via `-h`'s `reorder_children`);
  - `BNBParameters::log_file`/`log_prefix`.

**Evidence.**

- No file in tests, bench, coord or infra passes `-b`, `-c`, `-a`, `-h` or `-l` to `bnbdrv`.
  `tests/dnn_test.py`'s `-l` and `-b` are `dnntest` flags.
- The one user is the finished `experiments/wil50_feasibility/solvers/qpb_depth`, which drove
  `bnbdrv -c` with a `cmds.txt` (Nov 6).
- `bnb()`'s `reorder` is always false (bnb.C:1341). `bp->reorder_children` is set only by
  `find_suboptimal`.
- gc already finds `console_qpb`, `create_stack_from_node(s)`, `run_for_nodes` and `pop_alt`
  unreachable.
- With the dispatch removed (`search-build/latest2`), the linker drops in addition:
  - the whole console (`bnb_console`, `branch_training_data`, `log_*`, `run_*`, `qpb_test`,
    `level1_bounds`);
  - `find_suboptimal`, `benchmark`, `randomly_fix`, `find_best_match`;
  - `writeQAPLIB`, `printQAP`, `submatrix`;
  - `qpb_heuristic`, `pbnd`;
  - linalg's print helpers, `warmstart`, `projectionMatrix`, `my_mtrm_mlt`;
  - util's `nice_array_print`, `nice_matrix_print`, `shuffle`;
  - `QAPSolution::print`, `QAPAssignment::print`/`get_unassigned`/`operator<<`;
  - `write_permutation`.
- The binary goes from 1,045,736 to 986,752 bytes.

**Proposed change.** If Nathan no longer uses the console interactively:

- delete it and the modes above;
- keep `-f` (it scales the estimator's times);
- keep `-e`.

If he does, keep it, but move `log_matrix` and its hooks out of `bnb()` (F2) so the loop does not
carry the training path.

| | |
|---|---|
| Lines | about −1,700 [e] |
| Results | unchanged for `bnb`/`-e` runs; `reorder` is false there |
| Risk | low technically. The cost is losing an interactive tool. |

### F6. `sa_qap.C` is unreachable since its caller left `branch.C`

- **Category:** dead code.
- **Where:** `latest/sa_qap.C` (287 lines), `sa_qap.h`, makefile OBJS.

**Evidence.**

- On `master` its only caller was `branch.C:986` (`sa_qap(...)` inside the expensive scorer).
  Today no file includes `sa_qap.h` except `sa_qap.C`.
- gc drops every function in it (`sa_qap`, `recuit`, `lire`, ...).

**Proposed change.** Delete it and remove it from OBJS. The same three finished-experiment build
scripts as F1 name `sa_qap.o`.

| | |
|---|---|
| Lines | −295 |
| Results | unchanged |
| Risk | low |

### F7. Three copies of the U_dB / ycov shortlist and its interleave

- **Category:** streamlining.
- **Where:**
  - `bnb.C:546-615` (the `sb.shortlist` modes in `dnn_strong_branch`);
  - `branch.C:1684-1708` (`select_row_lookahead`'s `hybrid_shortlist`);
  - `branch.C:1929-1965` (`select_ind_lookahead`'s `shortlist_mode == 1`).

**Evidence.**

- The two `branch.C` copies are the same algorithm: sort by `(rs asc, rus desc, index)`, then
  interleave with the ycov order. One is for rows only; the other for rows and columns with a
  local `merge_order` lambda.
- The `bnb.C` copy recomputes U_dB inline over its own mask (`col_child`) with a median-of-U
  scale, rather than calling `u_db_scores` (`branch.C:1206-1253`). Close, but not literally the
  same function.

**Proposed change.**

- One `branch.C` helper, `shortlist_order(rs, rus, ycov, m, int *order)`, with `merge_order` made
  a file-level function.
- Have `select_row_lookahead` and `select_ind_lookahead` call it.
- Make `bnb.C` call it too, only where its scores are provably the same (check `col_child`
  against `J3`).

| | |
|---|---|
| Lines | −60 to −80 [e] |
| Results | unchanged if the sort keys and tie order are kept exactly. Tie-breaks pick the branching line, so this must be pinned by `tests/sb_test.py` and a rule 12 trace diff. |
| Risk | medium (tie order) |

### F8. `select()` repeats one dispatch six times, and the lookahead functions take positional flags

- **Category:** clarity.
- **Where:**
  - `branch.C:2307-2469` (`select()`);
  - `select_ind_lookahead` (1870) with six trailing parameters: `eccentric_cols`, `xbar_lines`,
    `size_score`, `shortlist_mode` (0/1/2), and others;
  - `select_row_lookahead` (1655) with `size_score` and `hybrid_shortlist`.

**Evidence.**

- Rules 4, 7, 8 (fallback), 9, 10, 11 and 12 each repeat the same
  `can_branch_on_cols ? select_ind_lookahead(...16 args...) : select_row_lookahead(...13 args...)`.
  Only the trailing flags differ.
- A reader cannot tell what `..., false, loose_hybrid, !loose_hybrid, loose_hybrid ? 2 : 1)`
  means without opening the callee (rule 12, 2443-2462).

**Proposed change.**

- A `struct LookaheadOpts { bool ecc_cols, xbar_lines, size_score; int shortlist; }`.
- A small `static LookaheadOpts lookahead_opts(int rule, bool loose_hybrid)` table.
- Collapse the seven cases into one `case` list that calls `lookahead(opts)`.
- Rule 11's whole cost is then a row in that table (F13).

| | |
|---|---|
| Lines | ~120 changed, −50 [e] |
| Results | unchanged: same flags reach the same code |
| Risk | low to medium. A flag transposed in the table would change the line choice, so pin it with brute_force and sb tests on every rule. |

### F9. Settings nothing selects whose default leaves the code off

- **Category:** dead settings.
- **Who selects each** (grep over the selector set):

| setting | code | selected by | proposal |
|---|---|---|---|
| `fw.patience` / `-w` | bnb.C 1511-1521, 2002; driver.C 17-18, 366-367, 485-487; util.C:18, util.h:37-38; fw.C `fw_patience_begin` and qpbnd.C 717/721 (bounds reviewer) | nothing. Only settings dumps print it. `bench/LOG.csv` (Oct 26) records it as neutral on the large suite. | retire with F4's shim; remove the code (~45 lines [e], ~30 of them in fw/qpbnd) |
| `QAP_EST_CHILD_DNN` | estimate.C 225-320 (`child_probe`, `child_probs`), 429-430, 717 | nothing. `experiments/estimates_nov19/README.md` keeps it "in, off by default, as a negative result". | remove (~105 lines). A `SET_RUN` row, not hashed: no shim needed. |
| `branch.weighted`, `branch.weight` | `weighted_branching()` and the weight in branch.C 42-44 | nothing (defaults 1 and 0.5) | fold back into constants, as `master`'s `util.h` had them (`use_weighted_branching = true; branching_weight = 0.50`); retire the rows with the shim |
| `QAP_XBAR_DEBUG` | branch.C 1275-1339, 2113 (stderr prints) | finished `wil50_feasibility/sampling` scripts only | keep, or remove (~30 lines [e]); a diagnostic, not hashed |
| `QAP_DNN_TRACE_HIST` | bnb.C 1682 and the trace line | finished `wil50_feasibility/pipeline_ab`, `review_nov10/phase_stop`, `bound_lab/tho40_search/stop` | keep (one field); used only by finished experiments |
| `QAP_EST_ALLOC` | estimate.C 683-687 | nothing sets a non-default; `auto` is in use | keep (default path is live) |
| `QAP_EST_HIST` default `dive_history_nug25_2.txt` | estimate.C:23-25 | tests set it | keep, but the default name is a leftover from a nug25 study: write nothing unless set, or use `dive_history.txt` (changes a file name only) |

| | |
|---|---|
| Lines | about −180 [e] across the rows proposed for removal |
| Results | unchanged (every row is at its default for every selector) |
| Risk | low with F4 |

`cut.maxdepth`, `pool.cp` and `cut.xbar` are each used only by finished experiments:

- `cut.maxdepth`: `wil50_feasibility/sampling`;
- `pool.cp`: `wil50_feasibility/pipeline_ab` and `roadmap/admm/cpadmm`;
- `cut.xbar`: `wil50_feasibility/review_nov10/xbar/on.par`.

They are listed in section 3. Their code is a comparison or a small branch inside the DNN block,
so moving that block (F2) matters more than removing them.

### F10. Bound types 3, 5, 6 and 7: unselected, and bound 7 leaves `bound` uninitialized

- **Category:** dead code; latent bug.
- **Where:**
  - `util.C:205` (reader accepts `which_bound` 0-7);
  - `bnb.C:1527-1558` (the bound `switch`);
  - `node_qpb_bound` (1173-1176).

**Evidence.**

- No `.par` anywhere selects bound 3 (`QP_BND_IMP`), 5 (`PB_BND`), 6 (`EVB3_BND`) or 7
  (`BUFF_BND`).
- Bound 2 (`QP_GLB_BND`) appears only in unreferenced PARAM files (`esc32d.par`, `ste36a.par`,
  `ste36a-2.par`).
- Bound 7 has **no case** in the switch, so `bound` would be used uninitialized; the reader lets it
  through.
- Bound 6 falls into `qpbnd_parametric` (EVB3 is not compiled, F3).

**Proposed change.**

- The reader rejects 6 and 7 (with F1).
- Drop the `QP_BND_IMP` case and the `improve` flag if the bounds reviewer agrees `qpbp->improve`
  is otherwise unused.
- Keep 5 (PB, three lines, the thesis's baseline) and 2 unless Nathan wants them gone.

| | |
|---|---|
| Lines | −10 [e] here; more in qpbnd (bounds reviewer) |
| Results | unchanged for any file that parses today, except that a `.par` with bound 6 or 7 is now refused |
| Risk | low |

### F11. `solveSize3QAP` duplicates `solveSmallQAP` exactly

- **Category:** streamlining (2000 code, "yuck" in its own comment).
- **Where:** `bnb.C:1056-1132`; callers `1479` and `2365`.

**Evidence.**

- `solveSmallQAP` (1018-1038) already has room for three free rows (`rows[3]`, `cols[3]`) and
  enumerates with `std::next_permutation` from sorted columns.
- `solveSize3QAP` finds `c1 < c2 < c3` in index order and evaluates
  `(c1c2c3, c1c3c2, c2c1c3, c2c3c1, c3c1c2, c3c2c1)`. That is exactly lexicographic
  `next_permutation` order.
- Both keep the first minimum with a strict `<`. So they return the same objective and the same
  permutation, ties included.

**Proposed change.** Replace both callers' `== 3` branch with the `< 3` branch's call (`<= 3`) and
delete `solveSize3QAP`. In `bnb()` the two leaf blocks (1466-1485) become one.

| | |
|---|---|
| Lines | −85 |
| Results | identical (same order, same tie rule) |
| Risk | low |

### F12. `dnn_strong_branch` (~500 lines) carries Dec 1-3 options only `tests/sb_test.py` selects

- **Category:** streamlining, pending Nathan's decision.
- **Where:** `bnb.C:147-331` (parsing), `364-437` (`SBStateStore`), `489-984`
  (`dnn_strong_branch`: lambdas `record_cell`, `eval_at` (~115 lines), `cells`, `term`,
  `run_stage` (~125)), `2042-2063` (`sb.reuse` filtering).

**Evidence.**

- In use: `sb.depths`, `sb.all = 0` (recipes and tests), `sb.early = 2` (sko42 and sko49 recipes),
  `sb.k` and `sb.iters` at their defaults, and `sb.power`'s default.
- Selected only by `tests/sb_test.py`:
  - `sb.screen` with `SBStateStore`, ~70 lines plus the two-stage part of `run_stage`;
  - `sb.exp`, including the Bellman characteristic root `sb_char_root`;
  - `sb.shortlist = udb | ycov | hybrid` (F7's first copy);
  - `sb.reuse = 1`;
  - `sb.gap`.
- `tho40c_sb.par` and the wil50 sb `.par` mention them only in comments.
- `sb.reuse = 2` was removed on Dec 3. This finding asks the same question of the others.

**Proposed change.**

- When each experiment concludes, delete the losers.
- `sb.screen`, `sb.exp`, `sb.shortlist` and `sb.reuse` are hashed only when set, so removing them
  needs no shim. `sb.gap` is hashed whenever `sb.depths` is set (sko42 and sko49), so it needs F4.
- Whatever stays, move the long doc comment at `bnb.C:439-462` from above `compute_dnn_ycov` to
  above `dnn_strong_branch`, where it belongs.
- Lift `eval_at` and `run_stage` out of the function body into file-level statics with an explicit
  context struct. That alone makes the function readable.

| | |
|---|---|
| Lines | up to −250 [e] if all four go |
| Results | unchanged for recipes (none sets them) |
| Risk | low per option. `QAP_SB_PROGRESS` files written by a run that used a removed option would no longer resume, but only tests used them. |

### F13. Rule 11: used only by the finished nug30 record experiment

- **Category:** used only by finished experiment `nug30_record`.
- **Where:** `BRANCH_SIZE_XBAR_LOOKAHEAD` in `select()` (2395-2411), the flag in
  `select_ind_lookahead`, and the `branch.la_exp` hash note.

**Evidence.** Selected only by `experiments/nug30_record/par/g5e_r11*.par` (5 files). No recipe or
test selects it.

**Proposed change.** Keep it. It costs one `case` label and a boolean (one table row after F8).
Note in `util.h` that it is kept for reproducing the nug30 record runs.

| | |
|---|---|
| Lines | 0 |
| Results | n/a |
| Risk | none |

### F14. Small clarity items in `bnb.C`, `util.h`, `stats.h`, `driver.C`

- **Category:** clarity.
- **Results:** unchanged for all. **Risk:** low. **Lines:** about −120 [e] in total.

**bnb.C:**

- Comments in the wrong place:
  - `pick_param`'s header sits above `root_qpb_bound` (1138-1146);
  - `dnn_strong_branch`'s doc sits above `compute_dnn_ycov` (439-462).
- A second forward declaration of `list_clean_up` and a stale `//extern stopwatch` (987).
- Commented-out blocks in `pick_param` (1199-1213, unchanged since 2000).
- Unused locals:
  - `j` and `QAPAssignment a(n)` in `bnb()` (1299, 1309);
  - `stack_setup`'s unused `id` parameter (2303).
- Documented-unused parameters of `bnb()`: `max_CPU`, `max_computed_bounds`,
  `max_returned_depth`.
- `-Wall -Wextra` gives 677 warning lines, among them `importance` maybe-uninitialized at 1320.

**util.h / util.C:**

- `BNBParameters::compute_lapU` (util.h:114) is never read; only the `QPBParameters` field is used.
- `est_factor` is a side channel:
  - `estimate()` writes `params->est_factor = 1/importance` (estimate.C:868);
  - `bnb()` reads it for every run (1318), even when it is uninitialized and not a dive;
  - `bnb()` writes it back (2220).
  - `score_exponent` travels the same way (estimate.C:766).
- Pass both as arguments of the dive (or a `DiveContext`), or at least initialize them in the
  `BNBParameters` constructor beside `log_file`.
- `qap_version_info "[Jan 1, 2023]"` is stale. Stamp the git commit, as the coordinator already
  records it, or drop the string.
- `system("hostname")` in driver.C: `gethostname` avoids a shell.

**stats.h / stats.C:**

- The header calls the class templated (it is not).
- `update_number` is "MW only".
- `bound_time` is marked "(*) unimplemented", yet `state.C` reads and writes it. Keep the field
  for the format and fix the comment.
- `QAPStatistics()`, `update()` and `operator<<` are unreachable (gc).

**driver.C:**

- `record_cut_regions` (524-560) and `bnb.C`'s `region_sets` lambda (1774-1793) both read
  `cut.regions`. Parse once in driver.C and hand `bnb()` the vector (part of F2's
  `cut_params_from_settings`).
- A dead `estimated_stats` "natbr todo" comment (572).

### F15. Other unreachable functions in scope (from `--gc-sections`)

- **Category:** dead code.
- **Results:** unchanged. **Risk:** low. **Lines:** about −200 [e].

Delete:

| object | unreachable |
|---|---|
| assign.o | `adjust`, `isInvalid`, `get_unassigned_core`, `numberUnassigned`, `operator==`, `read_permutation`, `warm_start_retain` |
| branch.o | `merge_U` (declared in branch.h), `stretch`, `row_variance`/`col_variance` (F1) |
| bnb.o | `pop_alt` (F5) |
| link1.o | `list_copy`, `list_insert` |
| qap.o | the `QAP` copy constructor, `clear`, `applyPerturbations`, `negateQAP` |
| solution.o | `QAPSolution()` default and copy constructors, `update(double, char*)`, `operator<<` |
| stats.o | `QAPStatistics()`, `update()`, `operator<<` |
| util.o | `nice_int_array_print` |

Notes on the list:

- `settings_override_default` is unreachable from `bnbdrv` but used by `dnntest`; keep it.
- The rest of the gc list (`fw.o qp_obj`, `linalg.o permcols`, `qpbnd.o ampl_mat_param`,
  `text_const_param`, `text_mat_param`, `qpbnd2.o init_w`, `qpbnd_parametric2`) is the bounds
  reviewer's.

### F16. 37 PARAM files nothing names

- **Category:** dead files.
- **Where:** `latest/PARAM/`.

**Evidence.** These are named by no recipe, test, bench suite or experiment. They run only if a
user passes them, or as an instance's default without `-p`:

`2_all, buff, cheap, default_1, eccentric, esc32d, had, kra30b, kra30b0, nug12-b, nug12, nug15,
nug15b, nug15c, nug16b, nug18, nug18_5, nug20_5, nug20b, nug21, nug22, nug24, nug25-nogap, nug25,
nug_la4, rou15, rule3top, rule4top, scr15, ste36a-2, ste36a-good, strong, tai17a, tai20a, top_2,
top_5, weak`.

Named only by experiments:

- `nug20` (5 files), `nug_deep` (70), `nug_deep_xbar` (3), `nug_deep_xbar2` (2),
  `nug_deep_xbar_all` (48): keep.
- `ste36a.par` is mentioned only in a comment in the recipes.

The instance-named files are still live defaults. Without `-p`, `driver.C:490-507,625`
(`set_param_file`) takes `./PARAM/<instance>.par` relative to the working directory. So
`nug12.par`, `nug15.par`, `nug18.par`, `kra30b.par`, `had*`, `rou15.par`, `scr15.par`,
`tai17a.par` and similar are what a bare `bnbdrv ../qaplib/nug15.dat` run from `latest/` uses.

**Proposed change.**

- Delete `buff`, `nug20_5` and `top_5` with F1.
- Keep the instance-named files: they are the no-`-p` defaults.
- The non-instance leftovers (`2_all`, `cheap`, `default_1`, `eccentric`, `nug_la4`, `rule3top`,
  `rule4top`, `strong`, `top_2`, `weak`, `nug*b`, `nug*_5`, `ste36a-2`, `ste36a-good`,
  `nug25-nogap`, `kra30b0`) can move to `PARAM/archive/` or go; Nathan's call.

| | |
|---|---|
| Lines | n/a |
| Results | unchanged |
| Risk | low |

### F17. Kept on purpose (examined, no change proposed)

- **State reader versions 1-10** (`state.C`). Every version branch is needed to read old state
  files. `ship.bits` 0/16/32/64 are all selected (recipes 32, one 64, one 0; tests 64).
- **Child creation in `branch()`** (`branch.C:2475-2589`). Row and column children are built by
  two near-identical loops, but their order is the push order. Merging them risks changing the
  node order for little gain.
- **Rules 1, 3, 6, 8.** Selected only by PARAM files and `tests/brute_force.py` (and, for 6 and 8,
  by `nug_deep*` files that many experiments name). Their code is small and the brute-force tests
  pin them.
- **`-f`.** It scales the estimator's times and has no current user, but it costs two lines.

### Cross-boundary notes (for the other reviewers)

- `boost.C` (774 lines) is not in the makefile: the same lgb family as F1.
- `qpbnd2.o`'s `qpbnd_parametric2` and `init_w` are reachable only from F3's dead `#else` side.
- `qpbnd.o`'s `text_*`/`ampl_*` params, `fw.o`'s `qp_obj` and `linalg.o`'s `permcols` are
  unreferenced.
- `fw_patience_begin`/`end` and `QPBParameters::nofathom_patience` go with F9.
- `qpbp->improve` goes with F10.

---

## 3. Settings in scope

| setting | who selects it | recommendation |
|---|---|---|
| **`.par` rule 1** (U sum) | PARAM `rule1`, `default_1`, `ste36a-good`; `tests/brute_force.py` (`rule1.par`) | keep |
| rule 2 (U fathom) | recipes, estimates, tests, PARAM | keep |
| rule 3 (strong) | PARAM (`nug12-b`, `nug18_5`, `rule3`, `rule3top`, `ste36a-good`, `strong`, `tai20a`); brute_force (`rule3.par`) | keep |
| rule 4 (lookahead) | PARAM, tests | keep |
| rule 5 (BUFF, learned) | only unreferenced `buff`, `nug20_5`, `top_5`; needs a missing `lgb_init.txt` | **remove** (F1) |
| rule 6 (eccentric) | PARAM (`eccentric`, `nug_deep`, `nug_la4`, `rule6`); brute_force; `nug_deep.par` named by 70 experiment files | keep |
| rule 7 (lookahead ecc) | `PARAM/default.par` (the bench reference), tests | keep |
| rule 8 (DNN xbar) | PARAM `nug_deep_xbar`, `nug_deep_xbar_all`; 1 finished experiment (`tho30_solve/cutd2_cp.par`) | keep |
| rule 9 | recipes, estimates, tests | keep |
| rule 10 | recipes (9 files), brute_force (`rule10.par`) | keep |
| rule 11 | used only by finished experiment `nug30_record` (`g5e_r11*.par`, 5 files) | keep (one row after F8) |
| rule 12 | recipes (sko42 default), brute_force (`rule12.par`) | keep |
| **`.par` bound 0** (QP) | `tests/params/qp0.par` | keep |
| bound 1 (QP parametric) | everywhere | keep |
| bound 2 (QP GLB) | only unreferenced PARAM `esc32d`, `ste36a`, `ste36a-2` | keep or remove (Nathan; bounds reviewer for `qp_glb_bnd`) |
| bound 3 (QP improve) | nothing | **remove** (F10, with the bounds reviewer) |
| bound 4 (GLB) | recipes ste36a/b/c; brute_force (`glb.par`) | keep |
| bound 5 (PB) | nothing | keep (three lines; the thesis baseline) or remove |
| bound 6 (EVB3) | nothing; not compiled | **remove** (F3, F10) |
| bound 7 (BUFF) | nothing; no `switch` case, `bound` uninitialized | **remove** (F1, F10) |
| `dnn.depths`, `dnn.maxgap`, `dnn.giveup`, `dnn.warm` (`-x`) | recipes, tests | keep |
| `dnn.giveup_warm`, `dnn.retry` | recipes | keep |
| `ship.bits` | recipes (32, one 64, one 0), tests (64) | keep |
| `sb.depths`, `sb.all` | recipes, tests | keep |
| `sb.k`, `sb.iters` | tests (non-default); recipes use the defaults | keep |
| `sb.power` | tests (non-default); the default is used by every sb run | keep |
| `sb.early` | recipes (sko42, sko49: 2) | keep |
| `sb.shortlist` | `tests/sb_test.py` only | decide after the Dec 1-3 experiments; removal needs no shim (F12) |
| `sb.screen` | `tests/sb_test.py` only | decide; no shim needed |
| `sb.exp` | `tests/sb_test.py` only | decide; no shim needed |
| `sb.reuse` (= 1) | `tests/sb_test.py` only | decide; no shim needed |
| `sb.gap` | `tests/sb_test.py` only | decide; removal needs F4's shim (hashed whenever `sb.depths` is set) |
| `branch.weighted`, `branch.weight` | nothing (defaults 1, 0.5) | **fold** into constants as in 2000 (F9, with F4) |
| `branch.xbar_lines` | recipes (2; one 4) | keep |
| `branch.la_exp` | recipes (32) | keep |
| `fw.patience` (`-w`) | nothing | **remove** (F9, with F4) |
| `est.xbar`, `est.xbar_mix` | recipes tai50b, tai60b | keep |
| `cut.maxdepth` | used only by finished experiment `wil50_feasibility/sampling` | keep (a comparison), or retire with F4 |
| `pool.cp` | used only by finished experiments `wil50_feasibility/pipeline_ab`, `roadmap/admm/cpadmm` | keep for now (bounds reviewer's code) |
| `cut.xbar` | used only by finished experiment `wil50_feasibility/review_nov10/xbar` | keep for now (bounds reviewer's code) |
| `cut.regions` | finished bound_lab regions experiment; parsed twice (driver.C, bnb.C) | keep; parse once (F14) |
| `QAP_EST_SURV`, `QAP_EST_SAMPLE`, `QAP_EST_SAMPLE_W`, `QAP_EST_SAMPLE_DEPTHS`, `QAP_EST_MIN_DIVES`, `QAP_EST_BUDGET`, `QAP_EST_DIVES`, `QAP_EST_DNN_TRACE` | coord, specs | keep |
| `QAP_EST_WARM_KEEP`, `QAP_EST_SPILL_MB`, `QAP_EST_SEED`, `QAP_EST_HIST`, `QAP_EST_CHILD_QPB` | tests | keep (rename `QAP_EST_HIST`'s default, F9) |
| `QAP_EST_ALLOC` | nothing sets a non-default; `auto` is live | keep |
| `QAP_EST_CHILD_DNN` | nothing (finished `estimates_nov19`, negative result) | **remove** (F9; not hashed) |
| `QAP_SB_PROGRESS` | coord, tests | keep |
| `QAP_SB_TRACE`, `QAP_DNN_POOL_CHECK` | tests | keep |
| `QAP_NODE_TRACE`, `QAP_DNN_TRACE` | coord, tests, recipes | keep |
| `QAP_DNN_TRACE_HIST` | used only by finished experiments (`pipeline_ab`, `review_nov10/phase_stop`, `tho40_search/stop`) | keep (diagnostic) |
| `QAP_XBAR_DEBUG` | used only by finished experiment `wil50_feasibility/sampling` | keep or remove (diagnostic) |
| driver `-c`, `-a`, `-b`, `-h`, `-l` | used only by finished experiment `wil50_feasibility/solvers/qpb_depth` (`-c`) | **remove** if Nathan does not use the console (F5) |
| driver `-f` | nothing | keep (two lines; the estimator's time scale) |

Every row marked "remove" or "fold" that is a `POLICY` row needs F4 first, or a hash break timed
for when no run is live or paused. Every removal of any row needs the golden dumps under
`experiments/estimates/*/settings.golden` and `experiments/wil50_feasibility/fullrun/settings.golden`
regenerated in the same commit.
