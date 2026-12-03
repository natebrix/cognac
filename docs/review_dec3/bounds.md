# Bound and linear-algebra code: a review against the 2000 implementation

> One of three reviewer reports, kept as written; `docs/review_dec3.md` ranks and checks them. Line
> numbers are bb03c708's. The scratch builds and logs it cites were not kept.

For Nathan, December 3, 2026 (Pacific). This was a read-only review: nothing was edited, committed or
pushed in `/home/user/cognac` or `/home/user/qap`. The 2000 files were read with
`git -C /home/user/qap show master:latest/...`.

**Scope:** `dnn.C/.h`, `dnncut.C/.h`, `fw.C/.h`, `qpbnd.C/.h`, `qpbnd2.C/.h`, `dlap.C/.h`,
`linalg.C/.h`, `mat.C/.h`, `symeig.C/.h`, `amx_gemm.c/.h`, `boost.C`, `dnntest.C`, and the bound
parts of `latest/makefile`.

**What "in use" means here:** a setting, path or bound code is in use when one of these selects it:

- `infra/phase1/recipes/` (including `defaults.txt` and its `.par` files);
- `experiments/estimates/*/*.par`;
- `tests/par/`, `tests/params/` or `bench/suites/`;
- a test script in `tests/`.

Settings that only finished experiments select are marked **Nathan's call**.

**How this was checked:**

- The solver, `dnntest` and `dnncontinuation` were built in a scratch copy
  (`/tmp/claude-0/-home-user/f096d970-f4ab-52d1-8c70-e0605bd8cf8a/scratchpad/review/bound-build/`)
  with `-Wall -Wextra -ffunction-sections -fdata-sections` and `--gc-sections`. This found unused
  functions and warnings. `dnncontinuation` passes there (`PASS identity_cases=72`).
- A second scratch copy (`.../review/dnn0-build/`) tested `make DNN=0` (finding 5).
- Each setting was counted across the files listed above.

---

## 1. Overview: today's bound code against 2000's

| | 2000 (`master`) | today (`main`) |
|---|---|---|
| **QPB path** | `qpbnd.C` 999, `qpbnd2.C` 229, `fw.C` 757, `dlap.C` 483, `lap.C` 983, `svd.C` 586, `linalg.C` 508, plus the vendored Meschach library | `qpbnd.C` 928, `qpbnd2.C` 228, `fw.C` 767, `dlap.C` 406, `linalg.C` 441, `mat.C` 273, `symeig.C` 198 (Meschach replaced by `mat.C` and `symeig.C`; `lap.C` and `svd.C` removed) |
| **DNN path** | none | `dnn.C` 2,758, `dnncut.C` 2,382, `dnn.h` 301, `dnncut.h` 314, `amx_gemm.c` 436, `dnntest.C` 453 |
| **Dead files** | `boost.C` (not built) | `boost.C` 774 (still not built; it does not compile) |

**The QPB path is still the 2000 design and still reads like it.** `qpbnd_parametric` →
`_qpbnd_parametric` → `fw()` → `dlap()`. The parameters travel in one `QPBParams` that `bnb.C`
fills per level from the params file. Each function has one job.

The changes since 2000 are measured speedups or correctness fixes:

- the eigendecomposition cache (`eig_of`, `qpbnd.C:221-276`) and the per-size workspace
  (`qpb_work`);
- `dlap` keeps its workspace between calls and has a warm start from the previous Frank-Wolfe
  prices (`dlap.C:26-70`, used at `fw.C:394`);
- `DLAP_BIG` is now `HUGE_VAL` instead of 1e8, which broke on large costs;
- `fw_best_begin/end`, which keeps the best (bound, U) pair over all S,T phases;
- `my_svd` now uses a symmetric eigensolver instead of guessing each eigenvalue's sign from an SVD
  (`linalg.C:408-421`). The old guess could make QPB exceed the optimum;
- `symeig.C` is a bit-for-bit port of Meschach's routines (with `-ffp-contract=off`).

What is left from 2000 is small dead code (finding 6) and two procedures no current file selects:
the bound-improvement procedure (thesis §6.2) and FW patience (finding 7).

**The DNN path is where the clarity went.** It is about 6,600 lines (dnn.C, dnncut.C, their
headers, amx_gemm and dnntest). Three things make it hard to read, none of which the 2000 code
had:

1. **One function does most of the work.** `dnn_bound` (`dnn.C:1795-2758`) is about 960 lines.
   The Y/Z step is written three times in it:
   - the CP form, `dnn.C:2184`;
   - the scaled form, `dnn.C:2216`;
   - the plain form, `dnn.C:2265`.

   About half of the function serves experiment paths that no recipe or test selects (finding 1).
2. **Parameters arrive by two routes.**
   - `DNNParams` is filled from the settings in three places (`bnb.C:1609-1633` for the node solve,
     `bnb.C:690-695` for strong branching, `estimate.C:246-253`).
   - `dnn_bound` also reads about ten settings itself with `setting_*` (`dnn.C:659, 1253, 1876,
     1881, 1901-1922, 1999, 2039, 2053, 2068-2069, 2093`).
   - `DNNParams()` has a third set of defaults (`dnn.C:224-262`). These are the pre-Nov 7 values:
     gamma 1.618, gamma1 0, beta 0.3, cheb 2, tight_lam 0, refresh 20, giveup 200. The solver
     overwrites all of them, and `dnntest` needs a reconciling hack (`dnntest.C:294-345`).
3. **The cut phase exists in two forms.** The production form is CP-ADMM (`dnn_cut_cp`). The
   rounds form (`dnn_cut_rounds` and its four extra separators) is selected only by
   `tests/par/ship.par`. There is also a third entry point, `dnn_cp_bound` (with `pool.cp`), that
   nothing selects (findings 2 and 3).

**How to get the 2000 clarity back without losing any feature in use:**

- Build `DNNParams` in one function, the way `QPBParams` is built (finding 4).
- Make `dnn_bound` a short driver over named steps, the way `qpbnd_parametric` drives `fw()`:
  R-step, Y/Z step, check (certificate and give-up), finish (finding 1).
- Keep one form of the cut phase (finding 2).
- Delete what no recipe or test selects.

Findings 1-4 and 6-7 together remove roughly 2,000 lines [e]. They change no recipe's results.

**A constraint on every settings removal (read before acting on findings 1-3 and 7-10).** The
settings record that `write_state` puts in each state file hashes every policy and experiment
entry, defaults included (`settings.h:32-37`, `settings.C:378-401`). `read_state` refuses a
different hash unless `--allow-settings-change` is given. So deleting any registry row, even one
that is always at its default, means **no existing state file can be resumed** by the new binary
(live runs included).

The code already has a precedent for avoiding this. The `sb.*` keys added since Nov 27 are hashed
only when set (`settings.C:381-387`).

**Proposed:** keep a removed setting as a one-line "ghost" row.

- It still feeds `name=default` into the hash, at its old position in the table.
- It rejects any other value with the retired message (the `RETIRED` table, `settings.C:155-182`).

Each removal below assumes this. Without it, a removal can only land between runs.

---

## 2. Findings, ranked by value to Nathan

Estimates of lines removed marked [e] are rough; the others are counted from the line ranges given.

### 1. Strip `dnn_bound` of the experiment paths no file selects, then split it into named steps

- **Category:** clarity, dead code.
- **Where:**
  - Anderson: `struct Anderson`, `dnn.C:303-416`.
  - Halpern: `dnn.C:1976-1984`, `2342-2357`.
  - Momentum: `dnn.C:1985-1994`, `2358-2376`, `2494-2505`.
  - Diagonal scaling (`dnn.dscale`, `dscale0`, `dscale_until`):
    - the Work fields `sc`, `hu1s`, `hu2s`, `dsc`, `idsc`, `tauc`, `cidx`, `cval`, `racc`;
    - `set_scaling`, `dnn.C:556-603`;
    - the `w.sc` branches of `hh_block`, `col_rot` and `rows_rot`;
    - `dnn.C:1886-1929` and `2091-2105`;
    - the scaled Y/Z step, `dnn.C:2216-2264`.
  - `DNN_FUSE`: `dnn.C:1996-2000`, plus `rows_done` in `forward` and the transforms (`dnn.C:678-810`).
  - `DNN_ADMM_WARM_BETA`: `dnn.C:2029-2045`.
  - `DNN_ADMM_WARM_DAMP`: `dnn.C:2046-2058`.
  - The BetaSched features recipes never use (kind `rb`, `nodes=`, `force`, `f2`, `freeze`):
    `dnn.C:1717-1793`, `2126-2145`, `2331-2340`.
  - `DNN_R32`: `dnn.C:1253` (the `r32 ||` term).
- **What and why:**
  - None of these is selected by a recipe, an estimate file or `bench/suites`.
  - Halpern and Anderson are dnntest modes only (`tests/dnn_test.py` MODES). Both were measured
    negative: 1.9x and 1.7x the CPU (`experiments/wil50_feasibility/solvers/README.md:32`).
  - Momentum was measured negative on PRSM (`wil50_feasibility/tuning/README.md:395`).
  - `dnn.dscale` came from finished bound_lab/admm work. Its effect on the tree was never measured.
  - `DNN_ADMM_WARM_BETA` is set in only one arm's environment (`tho40c_cross5.par`, Nov 19) and was
    never run on a tree.
  - `DNN_FUSE` and `DNN_ADMM_WARM_DAMP` are selected by no file.
  - Each path adds a flag to `accel`, `lazy_ok` or `bs.kind` tests spread through the loop
    (`dnn.C:2013, 2019, 2070`). That is why the Y/Z step exists three times.
- **Proposed change:**
  1. Delete the paths above, their `DNNParams` fields (`halpern`, `anderson`, `momentum`,
     `momentum_cap`), the `DNNResult::halpern_restarts` counter, dnntest's `-W`, `-A` and `-M`
     flags, and the matching `dnn_test.py` modes.
  2. Turn the registry rows into ghost rows (see the constraint above).
  3. Then cut `dnn_bound` into steps a reader can follow the way they follow `qpbnd_parametric`:
     - `setup` (scale, transforms, warm start, beta);
     - `r_step` (forward, subspace projection, expand);
     - `yz_step` (two variants: plain and CP; the scaled one is gone);
     - `check` (certificate, cross, refinement, give-up rules, stall);
     - `finish` (lazycert exit, save, profile printout).

   The 2000 `fw()` is the model: a loop of about 150 lines whose body names its steps.
- **Lines removed:** about 500 [e] from `dnn.C`, plus about 40 [e] from `dnn.h`, `settings.C`,
  `dnntest.C` and `dnn_test.py`. The split itself is roughly neutral in line count.
- **Changes results:** no, for every recipe and test configuration. All the deleted paths are off
  at their defaults.
  - The split must keep each step's operations and their order. Keep the `long double`
    accumulators `pres2` and `dy2`.
  - With `-ffp-contract=off` on x86-64 SSE, moving code into functions does not change values. It
    still must be verified bit for bit:
    - `tests/dnn_test.py` (all remaining modes);
    - `tests/ship_test.py`;
    - `tests/node_trace_test.py`;
    - one recipe's node trace (`QAP_DNN_TRACE`) on nug20 before and after.
- **Risk:** medium. The deletion is mechanical. The split touches the hottest loop. Do it as two
  commits (delete, then split) with the bit-for-bit check after each.
- **Keep:** these look like experiments but are in use:
  - `prototype_cert` and `stall_window` (`dnn.C:2404-2411`, `2637-2649`) are the oracle for
    `dnn_test.py` part B, which checks against `dnn.py`;
  - the double and single eigen-modes of `proj_psd` (`dnn.C:913-988`). The double mode is
    production: the refinement at `dnn.C:2463-2477`;
  - `elim` (dnn_test.py part E);
  - `cp_extrap` (the wil50 recipes);
  - lazycert (the default).

### 2. Retire the rounds form of the cut phase; every recipe uses the CP form

- **Category:** dead code, clarity.
- **Where:**
  - `dnn_cut_rounds`, `dnncut.C:1393-1851` (459 lines);
  - its own separators:
    - box: `dnncut.C:50-91`, global `g_box` at `dnncut.C:51`;
    - local-7: `dnncut.C:92-174`, global `g_l7` at `dnncut.C:93`;
    - 5-point: `dnncut.C:271-317`;
    - the rounds-only parts of `cut_rhs`, `rviolation` and `add_rcut`;
  - the rounds-only `DNNCutParams` fields in `dnncut.h`;
  - the rounds-only settings `cut.k5`, `cut.k7`, `cut.sub7`, `cut.kbox`, `cut.delta`, `cut.pgate`,
    `cut.nocap`, `cut.damp1` and `cut.equip` (`settings.C:66-79`);
  - their parsing and the warning in `bnb.C:1766-1912` (cross-boundary).
- **What and why:**
  - All 28 recipe and estimate files that set `cut.zone` set `cut.cp=100:1000`.
  - The only in-use file that runs the rounds form is `tests/par/ship.par`, which sets no
    `cut.cp`. `tests/ship_test.py` and `tests/node_trace_test.py` use it.
  - Both tests check self-consistency: a straight run against sliced runs, and trace against
    statistics. Neither pins numbers, so they stay valid on the CP form.
  - No run file in the repository ever set `cut.k5`, `cut.k7` or `cut.kbox` (only settings dumps
    at their defaults).
  - `dnn_cut_cp` falls back to the rounds form in two places (`dnncut.C:2261-2263`, `2341-2342`).
    Neither can fire from bnbdrv:
    - bnbdrv never sets `atomic` (`bnb.C:1889`);
    - the registry bounds `cut.side` to 0..1;
    - `wc` is always a copy of the first solve's state;
    - the `DNN_ERROR` with 0 iterations needs an acceleration (finding 1).
- **Proposed change:**
  1. Add `cut.cp = 100:1000` to `tests/par/ship.par`, so both tests exercise the production form.
  2. Delete `dnn_cut_rounds`, the box, local-7, 5-point and atomic separators, the globals `g_box`
     and `g_l7` (a re-entrancy hazard today), and the two fallbacks (make them an error).
  3. Make the nine settings ghost rows.

  **State-file compatibility:**
  - Keep `dnn_pool_decode` accepting type 8 (box) cuts, and have `remap_pool` count them as
    dropped. The CP form already ignores inherited boxes: `CutProjector` takes only `cuts`.
  - Pools in existing state files hold types 0-3 only, unless some run set `cut.kbox`, which none
    did.
  - `DNNWarm` (`dnn.h:262-269`: m, scale, Z, Y) is untouched, so warm states read as before.
- **Lines removed:** about 750 [e] (dnncut.C about 680, dnncut.h about 25, bnb.C about 35,
  settings.C 9).
- **Changes results:** no for every recipe. For `ship.par` yes: its run switches forms, and its
  traces and node counts change. The tests compare a run with itself, so they stay valid. Run
  them once on the new form before deleting.
- **Risk:** low to medium. The shared pieces must stay: the triangle separator (types 0-3),
  `aggregate*`, `assemble`, `remap_pool`, `export_pool`, `CutProjector`, and `dnn_pool_bound`
  (`dnncut.C:1852`, production).

### 3. Remove `dnn_cp_bound`, `cp_selftest` and `pool.cp`

- **Category:** dead code.
- **Where:**
  - `dnn_cp_bound`, `dnncut.C:2120-2236`;
  - `cp_selftest`, `dnncut.C:1887-2118` (called only from `dnn_cp_bound`);
  - `cp_lifted_scale`, `dnncut.C:2237-2249`, which duplicates the inline loop at
    `dnncut.C:2146-2155`;
  - the pool-export block `dnncut.C:2186-2203`, which duplicates `dnn_cut_cp`'s at
    `2351-2373`;
  - `pool.cp` (`settings.C:93`, `bnb.C:1695-1716`, `1876`);
  - the make target `dnncuts` (`makefile:95-96`), which builds
    `experiments/dnn_cuts/dnncuts.C`.
- **What and why:** `pool.cp` is set by no file. The other caller is a finished experiment's
  driver.
- **Proposed change:**
  1. Delete the functions, the `DNNCPParams` struct, the `pool.cp` branch in `bnb.C` and the
     `pool_mid` it feeds.
  2. Drop the `dnncuts` target, or keep the experiment buildable at a tagged commit.
  3. Make `pool.cp` a ghost row.
- **Lines removed:** about 370 (dnncut.C 362, bnb.C about 15 [e]).
- **Changes results:** no.
- **Risk:** low. **Nathan's call** only on whether `experiments/dnn_cuts` should still build at
  `main`.

### 4. One place builds `DNNParams`, and its defaults are the registry's

- **Category:** clarity; correctness against drift.
- **Where:**
  - three hand-copied blocks: `bnb.C:1609-1633` (node solve), `bnb.C:690-695` (strong branching),
    `estimate.C:246-253`;
  - direct reads in `dnn_bound`: `dnn.C:659` (amx), `1253` (R32), `1876` and `1881` (cross),
    `1901-1922` (dscale), `1999` (FUSE), `2039` and `2053` (warm beta and damp), `2068-2069`
    (lazycert), `2093`;
  - `BetaSched`, which parses `dnn.beta_sched` on every call (`dnn.C:1758-1792`);
  - `DNNParams()`, `dnn.C:224-262`;
  - dnntest's reconciliation, `dnntest.C:294-345`.
- **What and why:**
  - The three blocks already differ. The strong-branching and estimate copies leave
    `hopeless_gap_ratio` and `hopeless_zone` at the constructor's 0. That is harmless only because
    both also set `hopeless_after = 0`.
  - The constructor's defaults are the pre-Nov 7 values. `bnb.C:1614-1617` lists them as "the old
    defaults, for reproducing earlier controls".
  - So `dnntest` with no flags runs a configuration no recipe uses: ADMM rather than PRSM, the
    Weyl path for `lam_hi`, cheb 2, refresh 20. `dnn_test.py`'s "default" mode therefore tests
    that configuration, not production. Its "tight-lam" mode is the one closest to production.
  - Ten settings are also read inside the bound, so a reader cannot see the bound's inputs from
    its signature. In 2000, everything `qpbnd` used arrived in `QPBParams`.
- **Proposed change:**
  1. Add `DNNParams dnn_params_from_settings()` in `dnn.C`. It fills every field that comes from
     the registry, including cross, cross_first, lazycert, cut.cp_lazycert, amx and beta_sched
     (parsed once into a field).
  2. The three call sites call it, then set only what is theirs: `hopeless_after` and `max_iter`.
  3. `dnn_bound` reads no settings.
  4. Set the constructor's defaults to the registry's values, or have the constructor call the
     function.
  5. Delete `par_to_settings`, `set_default` and `settings_to_par` from dnntest.
  6. Pass the old values explicitly in the `dnn_test.py` modes that need the dnn.py configuration
     (part B).
  7. The Weyl path (`tight_lam = 0`, `dnn.C:1013-1022`) is then selected by nothing. It can go, or
     stay as a dnntest flag.
- **Lines removed:** about 70 removed, about 35 added [e]. The gain is that each input is in one
  place.
- **Changes results:** **yes, for dnntest's default mode and the `dnn_test.py` modes that rely on
  it**, until they pass their old values explicitly. No change for bnbdrv: every field the solver
  takes from settings gets the same value.
- **Risk:** medium. Field by field, check that the solver's `DNNParams` is identical before and
  after: print it once per call site on nug20.

### 5. `make DNN=0` is broken, though `RUNNING.md:11` documents it

- **Category:** a bug in a documented build.
- **Where:** `state.C:23-28` includes `settings.h` only under `#ifdef HAVE_DNN`, but `state.C:321`
  and `state.C:444` call `settings_record()` and `settings_check_record()` unconditionally (state
  version 8).
- **Evidence:** in a scratch copy, `make DNN=0` fails with "settings_record was not declared".
  Moving the one `#include "settings.h"` above the `#ifdef` builds `bnbdrv`, and it solves nug12.
  `docs/meschach_removal/stage23/clean_build.sh` still tests `DNN=0`.
- **Proposed change:** move the include (state.C is cross-boundary), or retire `DNN=0` and its 22
  `#ifdef HAVE_DNN` blocks if no one needs a build without LAPACK.
- **Lines removed:** 0 (the fix), or about 60 [e] (retiring it).
- **Changes results:** no.
- **Risk:** none for the fix.

### 6. Dead QPB and matrix code, mostly since 2000

- **Category:** dead code.
- **Where:**
  - `qpbnd_parametric2`, `qpbnd2.C:152-228`. Only the `#else` branches of
    `#ifdef BRANCH_USES_QPBND` call it (`branch.C:1504, 1609, 1772, 2031`), and `branch.C:37`
    always defines that macro (cross-boundary).
  - `init_w`, `qpbnd2.C:49-79`, with its comment "why the hell does this cause a core dump".
  - `qp_obj`, `fw.C:160-200`.
  - `permcols`, `linalg.C:365-378`, and `rowdot`, `linalg.C:381-400`. Only a comment uses
    `rowdot`.
  - The `#ifdef VUNROLL` blocks in `my_m_mlt` and `my_mtrm_mlt` (`linalg.C:246`, `293`). They were
    never compiled. The one at 293 would be a bug if it were: it overwrites `limit` inside the loop
    over k.
  - `write_ampl_qpb` and `write_text_qpb` and their four helpers (`qpbnd.C:538-600`). They are
    reachable only from the console's debug toggle (`console.C:681`, `qpbnd.C:638-641`).
  - `pbnd()` and `qpbnd0()` are called only from `console.C:719` and `800`.
- **Evidence:** `--gc-sections` lists `qp_obj`, `permcols`, `init_w` and `qpbnd_parametric2` as
  the only unreferenced non-template functions in scope. The others were found by grep.
- **Proposed change:**
  1. Delete the first five items, and the `#else` branches in branch.C with them.
  2. Delete the console-only ones if the console's QPB debug commands are retired (that is the
     search reviewer's area).
- **Lines removed:** about 200 (110 in qpbnd2.C, 41 in fw.C, about 45 in linalg.C), plus about 65
  for the console-only ones and about 20 in branch.C.
- **Changes results:** no.
- **Risk:** none.

### 7. Bound codes 3, 5, 6 and 7, the FW improvement procedure, and FW patience

- **Category:** dead code (unselected features).
- **Where:**
  - The bound codes are in `util.h:61-68`, dispatched at `bnb.C:1527-1558`:
    - code 3 (`QP_BND_IMP`) sets `improve` and falls through to the parametric bound;
    - code 5 (`PB_BND`) calls `qpbnd` from uniform X, the same as code 0. It was already a
      misnomer in 2000;
    - code 6 (`EVB3_BND`) is the parametric bound unless `HAVE_EVB3`. That code was never in the
      repository: see `bnb.C:10, 991, 1494`, `console.C:10, 619, 786`, `driver.C:29`,
      `INCLUDES = -I$(EVB3)`;
    - code 7 (`BUFF_BND`) is referenced nowhere.
  - The improvement procedure (thesis §6.2, p. 172) is `try_to_improve` and `convex_comb`
    (`fw.C:618-762`), plus the `U_old`/`xstar_old` bookkeeping in `fw()` (`fw.C:373-379, 461-475,
    553-558`).
  - FW patience (`fw.patience`, `-w`) is `fw.C:40-62` and `86-104` and `fw.C:490-500`, plus
    `qpbnd.C:717, 721`, `driver.C:366-367, 485` and `settings.C:110`.
- **What and why:**
  - In every params file in use (recipes, estimates, `tests/params`, `tests/brute_force.py`'s list,
    `latest/PARAM*`), only codes 0, 1, 2 and 4 occur.
  - The improvement procedure is reachable only through code 3.
  - Nothing sets `fw.patience`. `bench/LOG.csv` rows 9-10 (Oct 26) found it neutral on large
    problems; the earlier gain came from the root bound shifting.
- **Proposed change:**
  1. Accept codes 0, 1, 2 and 4. Make 3, 5, 6 and 7 a clear error in `qap_read_params` that names
     the replacement (5 → 0, 6 → 1).
  2. Delete `try_to_improve`, `convex_comb`, the `improve` field and the `HAVE_EVB3` blocks.
  3. Delete the patience machinery and make `fw.patience` a ghost row.
  4. Keep `fw_best_begin/end`: it is in use.
- **Lines removed:** about 230 [e] in fw.C, bnb.C, util.h and driver.C, plus about 40 for the
  `HAVE_EVB3` blocks (cross-boundary).
- **Changes results:** no for any file in use. An old params file with code 3, 5 or 6 would now
  stop with an error instead of running.
- **Risk:** low. **Nathan's call** on the improvement procedure, since it is a thesis result.
  Deleting it loses no tree result, but it is the only implementation.

### 8. Delete `boost.C`

- **Category:** dead file.
- **Where:** `latest/boost.C` (774 lines).
- **What and why:**
  - It is not in the makefile's `OBJS` and was not in 2000's either.
  - It does not compile. Every `boost_N` is declared `void` and returns a value (`g++ -fsyntax-only`
    gives 156 errors).
  - The working version of these trees is in `lgb_train.C`, which branching uses (that is the
    search reviewer's area).
- **Proposed change:** delete the file.
- **Lines removed:** 774.
- **Changes results:** no.
- **Risk:** none.

### 9. `cut.damp1 = 0.3` is set in 18 recipes and ignored in all of them

- **Category:** clarity of the recipes.
- **Where:**
  - the 18 recipe and estimate files that set `cut.damp1=0.3`;
  - the warning at `bnb.C:1902-1910`.
- **What and why:**
  - Every one of those files also sets `cut.cp`, and the CP form has no Polyak steps.
  - Each worker prints the warning once: "with QAP_DNN_CUT_CP the cut phase ... ignores ... DAMP1".
  - The warning names the old environment variables, not the keys (`cut.damp1`).
- **Proposed change:**
  1. Drop `cut.damp1` from each problem's recipe when its next run starts. Not before: it is in
     the settings record, so removing it from a live run's recipe blocks that run's resume.
  2. Change the warning to name the keys.
  3. After finding 2, the setting is a ghost row and the warning goes.
- **Lines removed:** 18 recipe lines; the warning (about 10).
- **Changes results:** no. The value is ignored, but the settings hash changes, hence the timing.
- **Risk:** low with that timing.

### 10. The `DNN_CORE_AMX_*` knobs cannot be set through bnbdrv

- **Category:** dead code; a documentation error.
- **Where:** `amx_gemm.c:347-356` reads `DNN_CORE_AMX_IB`, `_KB`, `_NT` and `_ORDER` with
  `getenv`, and uses them in the `nt` and `ord` branches of the kernel (`amx_gemm.c:379-404`).
- **What and why:**
  - bnbdrv refuses them ("settings: variable(s) not accepted: DNN_CORE_AMX_IB") unless
    `QAP_ALLOW_UNKNOWN=1`, because they are `DNN_`-prefixed and not in the registry.
  - Only the finished experiment `wil50_feasibility/speed/nov6_core` used them.
  - `RUNNING.md:788` presents them as usable.
  - Per the file's own comment, every setting gives the same T bit for bit.
- **Proposed change:** keep the compile-time `AMX_IB` and `AMX_KB`. Delete the getenv block and the
  `nt=0` and `ord=1` branches, and fix `RUNNING.md`.
- **Lines removed:** about 30.
- **Changes results:** no (bit-identical by construction, and unreachable).
- **Risk:** none.

### 11. Build hygiene in the bound part of the makefile and the sources

- **Category:** small fixes.
- **Makefile:**
  - `INCLUDES = -I$(EVB3) -I./` expands to `-I -I./`, which adds a directory literally named
    `-I./`. It is a leftover of `HAVE_EVB3`; use `INCLUDES = -I.`.
  - `amx_gemm.o` is compiled without `-ffp-contract=off` (`makefile:83`). There are no C-level
    multiply-adds in the file today, but add the flag so that every file follows the
    reproducibility rule.
  - `clean` leaves `../experiments/dnn_cuts/dnncuts`.
- **Warnings in scope** (`-Wall -Wextra`). None of these is a bug:
  - unused variables: `fw.C:281-282` (`k`, `ai`), `linalg.C:274` (`l`, shadowed), `linalg.C:320`
    (`v`), `qpbnd.C:40` (`obj`), `qpbnd.C:64` (`k`), and `qpbnd.C:346` (`shift`, set but not
    used);
  - missing field initializers for `Cut` at `dnncut.C:1531, 1607, 1649, 1679`;
  - misleading indentation in `cp_selftest`'s lambdas (`dnncut.C:2085, 2088`), which goes with
    finding 3;
  - dangling `else` at `dlap.C:234, 268, 353`. This is the original Jonker-Volgenant code and
    correct as written. Add braces only if the file is touched anyway;
  - maybe-uninitialized at `dlap.C:344` (`min`) and `dlap.C:375` (`last`). Both are set before use
    on every path the algorithm takes.
- **Other:** `util.h:21` `qap_version_info` reads "[Jan 1, 2023]".
- **Lines removed:** about 15.
- **Changes results:** no.
- **Risk:** none.

### 12. Finished-experiment features in the bound (Nathan's call)

- **`child_bounds` and `want_red`** (`dnn.C:493, 1474, 1964, 2413, 2460, 2476, 2508, 2698-2706,
  2740-2749`, and `cert_poly`'s reduced-cost child bounds). They are reachable only through
  `dnntest -C`. Used by tuning/lines, tuning/elim, roadmap/certificate and new_cuts/facility, all
  finished. About 50 lines [e].
- **`dnn.gap_ratio`** (`dnn.C` give-up rule; `settings.C:37`): set by no file.
- **`cut.maxdepth`, `cut.xbar`, `cut.cp_wc_deficit`, `cut.cp_lazycert`**: set by no file. Each is a
  small branch.
- **`QAP_DNN_TRACE_HIST`** (diagnostic, `bnb.C:1682`): set by no file. Diagnostics cost nothing
  to keep.
- **`time_limit`** (`dnn.C:2599`): dnntest only. Three lines; keep.

---

## 3. Settings in scope

"Selected by" counts the files in use (recipes including `defaults.txt` and its `.par` files,
`experiments/estimates`, `tests/par`, `tests/params`, `bench/suites`). "None" means only finished
experiments or nothing. Every "remove" assumes ghost rows (section 1).

### DNN bound (`dnn.*`)

| setting | selected by | recommendation |
|---|---|---|
| `dnn.depths`, `dnn.maxgap`, `dnn.ext`, `dnn.warm`, `dnn.warm_y` | 74, 34, 67, 37, 35 files | keep |
| `dnn.giveup`, `dnn.giveup_warm`, `dnn.gu_zone`, `dnn.retry` | 37, 25, 46, 45 | keep |
| `dnn.gamma`, `dnn.gamma1`, `dnn.beta`, `dnn.cheb`, `dnn.refresh`, `dnn.tight_lam` | about 35 each (mostly at their defaults) | keep; make `DNNParams()` use the same defaults (finding 4) |
| `dnn.beta_sched` | 39 (kinds `two` and `w`/`wc` only) | keep; drop `rb`, `nodes=`, `force`, `f2` and `freeze` (finding 1) |
| `dnn.cross`, `dnn.cross_first` | 34, 14 | keep; read in one place (finding 4) |
| `dnn.lazycert` | 34 (default 1) | keep |
| `dnn.amx` | 18 | keep |
| `dnn.momentum` | none (measured negative) | remove (finding 1) |
| `dnn.dscale`, `dnn.dscale0`, `dnn.dscale_until` | none | remove (finding 1); Nathan's call if the tai-b lever is still wanted |
| `dnn.gap_ratio` | none | Nathan's call (finding 12) |

### Cut phase and pool (`cut.*`, `pool.*`, `ship.bits`)

| setting | selected by | recommendation |
|---|---|---|
| `cut.zone`, `cut.side`, `cut.grid`, `cut.regions` | 53, 41, 24, 5 | keep |
| `cut.cp`, `cut.cp_sweeps`, `cut.cp_iters`, `cut.cp_wc_gap`, `cut.cp_extrap` | 28, 12, 9, 8, 3 | keep |
| `cut.giveup`, `cut.giveup_depth`, `cut.handover`, `cut.stall` | 11, 10, 19, 10 | keep |
| `cut.rounds`, `cut.iters`, `cut.freeze` | 28, 28, 29 | keep (the CP form's iteration cap and stall window); consider renaming once the rounds form is gone |
| `cut.k` | default 1000 | keep (the CP form's separation size) |
| `cut.warmy` | 28 | keep |
| `cut.damp1` | 18, ignored in all | remove from recipes at each next run, then ghost (findings 2 and 9) |
| `cut.k5`, `cut.k7`, `cut.sub7`, `cut.kbox`, `cut.delta`, `cut.pgate`, `cut.nocap`, `cut.equip` | none (rounds form only) | remove with the rounds form (finding 2) |
| `cut.maxdepth`, `cut.xbar`, `cut.cp_wc_deficit`, `cut.cp_lazycert` | none | Nathan's call (finding 12) |
| `pool.on` | 29 | keep |
| `pool.cp` | none | remove (finding 3) |
| `ship.bits` | 64 (incl. `tests/par` via `ship_test.py`) | keep |

### Frank-Wolfe and QPB

| setting | selected by | recommendation |
|---|---|---|
| `fw.patience` (`-w`) | none (neutral, `bench/LOG.csv` rows 9-10) | remove (finding 7) |
| Bound code 0 (QP) | `tests/params/qp0.par` | keep |
| Bound code 1 (QP parametric) | 164 levels | keep |
| Bound code 2 (QP+GLB) | `latest/PARAM` files (esc32d, ste36a) | keep |
| Bound code 4 (GLB) | ste36a/b/c, `latest/glb.par` | keep |
| Bound codes 3 (improve), 5 (PB, really QP), 6 (EVB3, really parametric), 7 (BUFF, unused) | none | make an error that names the replacement (finding 7) |

### Experiment and diagnostic variables

| setting | selected by | recommendation |
|---|---|---|
| `DNN_FUSE` (experiment) | none | remove (finding 1) |
| `DNN_R32` (experiment) | none (named in `bench/envpar.py` and `coord/qapctl.py` usage text) | remove (finding 1) |
| `DNN_ADMM_WARM_BETA` (experiment) | 1 arm's environment (`tho40c_cross5.par`), never run on a tree | remove (finding 1); Nathan's call if that arm is still planned |
| `DNN_ADMM_WARM_DAMP` (experiment) | none | remove (finding 1) |
| `DNN_CORE_AMX_IB`, `_KB`, `_NT`, `_ORDER` (raw getenv, not registered) | none; bnbdrv refuses them | remove (finding 10) |
| `QAP_DNN_TRACE`, `QAP_DNN_POOL_CHECK`, `QAP_DNN_WARM_DIR` | tests and runs | keep |
| `QAP_DNN_TRACE_HIST` (diagnostic) | none | keep (diagnostic) |

---

## Notes

- **Cross-boundary items, mentioned briefly:**
  - `branch.C`'s `#else BRANCH_USES_QPBND` blocks and the `HAVE_EVB3` blocks in `bnb.C`,
    `console.C` and `driver.C`;
  - the cut-setting parsing in `bnb.C:1766-1927` and the `pool.cp` branch in `bnb.C`;
  - the `state.C` include that breaks `DNN=0`;
  - `RUNNING.md:788` on the AMX knobs;
  - the 18 recipes with `cut.damp1`.
- **What was not changed:** neither repository was edited. The scratch builds (and the one-line
  `state.C` patch used to prove finding 5) are under
  `/tmp/claude-0/-home-user/f096d970-f4ab-52d1-8c70-e0605bd8cf8a/scratchpad/review/`.
