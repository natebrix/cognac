# Building, running and benchmarking

How to build the branch-and-bound solver in `latest/`, run it on QAPLIB
instances, and compare performance between code or parameter changes.

## Build

Requires `make` and `g++`. The DNN bound, which is built by default,
also needs LAPACK (see `latest/makefile`) and a C compiler for
`latest/amx_gemm.c` (`cc`, which comes with g++ on the usual distributions).
`make DNN=0` builds without the DNN bound and needs neither.

```sh
make          # from the repo root: builds latest/bnbdrv (same as cd latest && make)
make test     # brute-force tests + regression check (see "Correctness checks")
```

To compile the solver with clang instead: `make CPP=clang++` (`latest/makefile`
calls the C++ compiler `CPP`). clang 18 crashes on `latest/amx_gemm.c` (an
LLVM bug with the AMX/bf16 flags), so `CC=clang` works only with `DNN=0`.
The solver no longer needs the Meschach library that used to be in
`src/MESCHACH/` (`docs/meschach_removal.md`): its matrix storage is
`latest/mat.h` and its eigensolver `latest/symeig.C`.

After changing solver code, run `make` again. It rebuilds whatever depends on
the files you changed, headers included (the objects' `.d` files list them).

You can switch between `make DNN=0` and `make DNN=1` in the same checkout.
Make records compiler flags and the LAPACK configuration in `latest/.build-*`
and recompiles affected objects when those settings change. Run
`python3 tests/build_modes_test.py` to test the switches in a temporary directory.

`bench.py` refuses to run a binary that is older than the sources in `latest/`,
since it records results under the current commit.

`latest/makefile` compiles with `-O3 -march=native -ffp-contract=off`, which
is about 2% faster than plain `-O3`. Don't drop `-ffp-contract=off`. Without
it, the compiler fuses multiply-adds where the CPU supports them, which
changes rounding, and then node counts depend on the machine.

## Run one instance

Always run from `latest/`. The solver looks for its parameter and symmetry
files relative to the current directory.

```sh
cd latest
./bnbdrv ../qaplib/nug12.dat                        # instance's own defaults
./bnbdrv -p PARAM/default.par ../qaplib/nug12.dat   # a specific params file
./bnbdrv -p PARAM/default.par -u 578 ../qaplib/nug12.dat   # start from a known upper bound
```

With no flags, the solver uses:

| What | Default | Notes |
|---|---|---|
| Params file | `./PARAM/<name>.par` | If this file doesn't exist, the solver stops with an error. The reader also rejects a file it cannot read as written ("Params file format" below). Only a few instances (nug*, kra30b, esc32d, rou15, scr15, tai17a, tai20a, ste36a, …) have their own params file, so pass `-p` for anything else. |
| Symmetry file | `./SYM/<name>.sym` | Optional. If missing, the solver prints "assuming no symmetry" and continues. |
| Initial upper bound | none (1e100) |  The solver finds incumbents itself and prints `New objective value: …` each time it improves. |

For a cold solve of nug20, nug21 or nug22, use the matching
`PARAM/nug20_witness.par`, `PARAM/nug21_witness.par` or
`PARAM/nug22_witness.par` from `latest/`. Each file sets the distance
grid for that instance. After the first incumbent, the DNN cut phase
can screen children with up to 20,000 reduced-cost visits each and
use verified solutions to improve the incumbent.

```sh
./bnbdrv -p PARAM/nug21_witness.par ../qaplib/nug21.dat
```

Other flags (`./bnbdrv` with no arguments prints help):

| Flag | Meaning |
|---|---|
| `-p F` | params file |
| `-s F` | symmetry file |
| `-u X` | initial upper bound (incumbent); rounded up to an attainable objective value (even, or integer) when it is not one |
| `-U F` | incumbent file `obj [perm]`, re-read every 50 nodes and on SIGUSR2; a lower value is adopted |
| `-F i:j,...` | start at the node with these assignments fixed; its depth is the number of fixes, so `-d D` counts from the root, not from this node |
| `-d X` | stop at tree depth X |
| `-f X` | scale reported times by X |
| `-e` | estimate tree size with Knuth-style dives (`latest/estimate.C`). Reads `./estimate.par`: six numbers, `start_dive_level trials print_every print_everything_every score_exponent ignore_depth` (the checked-in file is `2 1000 100 100 1.5 1000`). Without the file it silently uses the defaults in `estimate.h` (10,000 trials, exponent 1.0). Pass the known optimum with `-u`: dives are weighted by it. `rand()` is seeded only when `QAP_EST_SEED` is set, so set a different seed per process when running several in parallel; `QAP_EST_HIST=F` writes the per-dive history (depth, node estimate, time estimate) to F instead of `dive_history_nug25_2.txt`. `QAP_EST_SURV=b` (Nov 18) replaces Knuth's dives with survivor dives: every node of the start stack (`-e -r F`: the state's open nodes) is a stratum, bounded with its children; a dive goes on into a child that branches (weights exp(b x), x the shortfall over the depth's median), bounding all of each node's children, so it ends where the tree does. `QAP_EST_BUDGET` (wall seconds), `QAP_EST_DIVES` (JSON lines: coord/dives.py adds them up), `QAP_EST_WARM_KEEP`; experiments/estimator_replay for why |
| `-o F` | write the search state to F: at checkpoints, on `-t`, and at the end (with `-d D`, the open nodes at depth D) |
| `-k X` | with `-o`, checkpoint every X CPU seconds |
| `-t X` | with `-o`, stop after X CPU seconds, saving the state; exit code 3 |
| `-r F` | resume from state file F instead of the root |
| `--print-problem-id` | print the checkpoint fingerprint of the instance and effective symmetry, then exit |
| `--allow-legacy-state` | accept a pre-v11 state after independently checking its instance and symmetry |
| `--print-settings` | print the resolved settings (below) and exit; needs no instance. With `-p F` the params file's settings, hash and blocks are included |
| `--print-blocks` | with `-p F`: print the blocks as the settings hash covers them (conditions and the values that act, no names) and exit |
| `--allow-settings-change` | with `-r`: resume a state file written under other settings (a warning instead of a refusal) |

The flag `-x` (the DNN bound's depths, `dnn.maxgap`, `dnn.giveup`, `dnn.warm`) went with params version 1 on
Dec 6, 2026: a block lists the DNN bound ("The DNN bound" below), and `-x` is an error that says so.

The heuristic (`-h`), benchmark mode (`-b`), the console (`-c`, `-a F`), its
log file (`-l F`) and Frank-Wolfe patience (`-w W`, the key `fw.patience`) were
removed on Dec 3, 2026 (`docs/review_dec3.md`); each is now an unknown option.
Patience was neutral on the large suite (`bench/LOG.csv`, Oct 26) and set by
nothing. Its key's removal changed the settings hash, as did the other
removals of that day (the cut phase's rounds form, `pool.cp`, the ADMM
experiments) and the end of the hash's special cases (every policy key is
now hashed, defaults included), so a state file written before then
also needs `--allow-settings-change` to resume under the current settings.

A flag without its argument, a number that does not parse (`-u 3O00`), an
unknown option, two instance files, `-F` with `-r`, and `-t` or `-k` without
`-o` are errors (exit 1): the run stops instead of doing something other than
what was asked.

### Settings

Every setting the solver reads is an entry of one table (`latest/settings.C`:
key and/or environment name, type, default, range, class, one line of
description; `docs/settings_plan.md` is the plan, `CONTRIBUTING.md` "Where
settings live" the rule). The table is read once at startup, so every reader
sees the same value. Where a setting lives follows from its class:

- **policy** (changes the search): a key in the params file ("Params file
  format" below). The families are `dnn.*`, `cut.*`, `pool.*`, `ship.*`,
  `branch.*`, `sb.*`, `est.*`. A run-wide key goes in `[settings]`; a
  per-node one (most `dnn.*` and `cut.*`, every `branch.*` and `sb.*`) goes
  in `[settings]` as the default and in a `[dnn]`, `[branch]` or `[sb]`
  section for the blocks that name it. The table's where column says which.
- **experiment** (an A/B switch in flight): an environment variable (`DNN_*`).
  It graduates to a key or a default, or goes. None at present: the last
  ones went on Dec 3, 2026.
- **run** (this run's identity): the `-p` path, `QAP_EST_SEED`,
  `QAP_ALLOW_UNKNOWN`, `QAP_SB_PROGRESS`.
- **diagnostic** (output only): `QAP_DNN_TRACE`, `QAP_NODE_TRACE` (a line
  per node: format in `latest/bnb.C`), `QAP_DNN_POOL_CHECK`, `QAP_XBAR_DEBUG`,
  `QAP_EST_HIST`, `QAP_RC_TRACE`, `QAP_SB_TRACE`.

Each run prints the resolved table after it has read the params file, as the
dump `bnbdrv --print-settings [-p file.par]` gives on its own:

```
settings 84 hash 6c439f1d16cdae5c
setting dnn.maxgap 1 par policy
setting dnn.giveup 20 par policy
...
setting par.hash 55d020e04fff6735 par policy
setting par.file ../tests/par/ship_d1-3.par flag run
blocks 10 in this order, the first a node meets is its block; the DNN bound to depth 3, ...
block d0 | depth 0 | rule 9 candidates 30 lookahead_fw 25 (r9-la25-c30) | bounds qpb150 = qp-param fw 150 ...
...
```

One line per entry: name, value (`""` when empty), source (`default`, `env`,
`flag`, `par`) and class; then the blocks. A `[settings]` value is the
`setting` line's; a block's own values are on its `block` line. The hash
covers every policy and experiment entry, defaults included, so a changed
default changes it, and the blocks as `--print-blocks` prints them.

- **An unknown name is an error.** A `[settings]` key not in the table, a
  variable in the environment whose name starts with `QAP_DNN_`, `QAP_EST_`,
  `QAP_XBAR_`, `QAP_NODE_`, `QAP_RC_`, `QAP_SB_`, `QAP_GUIDE_` or `DNN_` and is not in the table, and a value that does not
  parse or is out of range all stop the run with exit code 2 and a message
  naming it. The environment name a policy setting had before Nov 9
  (`QAP_DNN_BETA`, `DNN_BETA_SCHED`, ...) is such an error, and the message
  names the key; `bnbdrv --settings-map` prints the whole map (one `OLD KEY`
  per line) and `bench/envpar.py` turns an old environment recipe into a
  params file with a `[settings]` section. `QAP_ALLOW_UNKNOWN=1` makes unknown
  and old names a warning, for bisecting old commits. Other `QAP_*` names
  (`QAP_ROLE`, `QAP_BUCKET`, ...) belong to the launchers and are not checked.
- **Check a cut schedule before launching** with
  `latest/bnbdrv --print-settings -p file.par`. The solver checks every field
  of a compound cut setting, including optional fields. For example,
  `cut.cp_sweeps = 2` uses one pass and `2:3` requests three. Both `2:`
  and `2:3x` are errors. For `cut.grid`, both dimensions must be positive.
  Padding the grid is fine, as in a 4 by 5 grid for nug17.
- **State files carry the record** (`QAP-STATE 8`: the hash and the entries
  set away from their defaults). `-r` refuses a file whose hash differs from
  the run's own settings, printing both records, unless
  `--allow-settings-change` is given. Version 7 and older files have no
  settings record. `bench/parallel.py` keeps the line verbatim in
  the task files it writes, so its workers are checked too.
- **Launchers check a golden dump.** `fullrun/settings.sh`'s `fullrun_check`
  diffs the binary's dump under `fullrun/fullrun.par` against the committed
  `fullrun/settings.golden`; any difference, a changed default included,
  fails it. The sampling launcher writes the dump to `settings.txt` beside
  each run's `env.json`.
- **`dnntest` reads the same keys** (`dnntest -p file.par`), its own flags
  (`-B`, `-g`, `-G`, `-H`, `-R`, `-Z`, `-r`, `-d`, `-L`) overriding the
  file, so a cold node solve and the search can run from one file.

The table, as `bnbdrv --settings-table` prints it (`make test` fails when this
copy differs; `tests/settings_doc.py --update` rewrites it):

<!-- settings-table-begin -->
| setting | where | type | default | range | class | what |
|---|---|---|---|---|---|---|
| `dnn.maxgap` | `[settings]` or `[dnn]` | number | `1` | 0..inf | policy | the DNN bound only at nodes whose own relative gap (inc - QPB)/(inc - root QPB) is at most this |
| `dnn.giveup` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | give up on a hopeless node after this many iterations (0: never) |
| `dnn.warm` | `[settings]` | integer | `0` | 0..1 | policy | 1: a child's ADMM starts from its parent's final state |
| `dnn.packet_geo` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1 enables warm complement proofs after RC for a dominant cell or location component. Requires dnn.warm = 1 and pool.on = 1. |
| `dnn.giveup_warm` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | a warm-started node gives up after this many iterations instead of dnn.giveup (0: the same floor; the cut phase is unaffected) |
| `dnn.ext` | `[settings]` | integer | `20` | 0..1000 | policy | below the deepest depth at which a block lists the DNN bound, a child of a DNN miss keeps it for this many levels, with [settings]' DNN values |
| `dnn.gamma1` | `[settings]` or `[dnn]` | number | `1.0` | 0..2 | policy | Peaceman-Rachford first dual step (0: none) |
| `dnn.gamma` | `[settings]` or `[dnn]` | number | `1.0` | 0..2 | policy | ADMM dual step length |
| `dnn.cheb` | `[settings]` or `[dnn]` | integer | `3` | 1..12 | policy | Chebyshev filter degree of the subspace eigensolver |
| `dnn.cheb_adapt` | `[settings]` or `[dnn]` | integer | `0` | 0..2 | policy | adaptive Chebyshev filter degree: 0 fixed dnn.cheb, 1 drop to 2 after 10 steps, 2 drop to 1 after 10 steps (keeps dnn.cheb after refresh/grow) |
| `dnn.tight_lam` | `[settings]` or `[dnn]` | integer | `2` | 0..10 | policy | the filter's upper end lam_hi from this many Lanczos steps (0: off) |
| `dnn.gap_ratio` | `[settings]` or `[dnn]` | number | `0` | 0..inf | policy | gap-ratio give-up rule in place of the extrapolation (0: off) |
| `dnn.gu_zone` | `[settings]` or `[dnn]` | number | `0.003` | 0..1 | policy | a give-up within this fraction of the cutoff is confirmed 100 iterations later (0: off) |
| `dnn.beta` | `[settings]` or `[dnn]` | number | `0.21` | 1e-06..100 | policy | ADMM penalty, as a multiple of dnn.py's m/3 |
| `dnn.refresh` | `[settings]` or `[dnn]` | integer | `120` | 1..1000000 | policy | full eigendecomposition every this many iterations |
| `dnn.warm_y` | `[settings]` | integer | `2` | 0..2 | policy | a child starts from its parent's Y too: 0 Z only, 1 restricted, 2 conditioned on its assignment |
| `dnn.beta_sched` | `[settings]` or `[dnn]` | text | `w=0.36` | text | policy | ADMM penalty schedule: two,f=F,t=T (F x base until iteration T), w=FW (warm calls), wc=FC (a cut phase's solve); e.g. two,f=1.6667,t=60,w=0.25,wc=0.7 ("": off) |
| `dnn.cross` | `[settings]` or `[dnn]` | integer | `2` | 0..100 | policy | extra certificates at the predicted cutoff crossing (0: off) |
| `dnn.cross_first` | `[settings]` or `[dnn]` | integer | `0` | 0..1000 | policy | with dnn.cross: one more extra certificate at this iteration of a warm call (0: off) |
| `dnn.lazycert` | `[settings]` or `[dnn]` | integer | `1` | 0..1 | policy | 1: Rump's test only at checks that can decide something |
| `dnn.amx` | `[settings]` | integer | `0` | 0..2 | policy | AMX bf16 kernels: 1 W*Y, 2 also CholQR and Rayleigh-Ritz (no effect without AMX) |
| `ship.bits` | `[settings]` | integer | `32` | 0..64 | policy | the parent's DNN state in state files: 0 none, 16 bf16, 32 fp32, 64 fp64 |
| `cut.zone` | `[settings]` or `[dnn]` | number | `0` | 0..1 | policy | run the cut phase when the uncut bound ends within this fraction of |incumbent| of the cutoff (0: off) |
| `cut.side` | `[settings]` | integer | `0` | 0..1 | policy | regions over the first (0) or the second (1) matrix |
| `cut.grid` | `[settings]` | text | unset | text | policy | R:C grid whose prefixes are the regions (unset: prefixes of the free elements) |
| `cut.regions` | `[settings]` | text | unset | text | policy | file of regions, one per line: original indices of cut.side (any sets; with cut.grid, added to its prefixes) |
| `cut.regions.hash` | `[settings]` | text | unset | text | policy | FNV-1a of the cut.regions file's bytes (set by bnbdrv; a resume with another file fails the -r check) |
| `cut.clusters` | `[settings]` | text | unset | text | policy | disjoint cluster partition for cross-cluster cuts: file path (one cluster per line, original indices of cut.side) or auto:K (UPGMA clustering into K clusters) |
| `cut.clusters.hash` | `[settings]` | text | unset | text | policy | FNV-1a of the cut.clusters file's bytes (set by bnbdrv; a resume with another file fails the -r check) |
| `cut.cc` | `[settings]` or `[dnn]` | text | unset | text | policy | K_TRI:K_PENT: separate up to K_TRI mixed cross-cluster triangles and K_PENT cross-cluster 5-point hypermetrics per round on cut.clusters (unset: off) |
| `cut.pent` | `[settings]` or `[dnn]` | integer | `0` | 0..1000000 | policy | up to this many single-region 5-point pentagonal/K5 hypermetrics separated per round on cut.regions (0: off) |
| `cut.warm_basis` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: carry the first DNN solve's subspace basis Xs into the cut phase (skips the cold refresh at CP iter 1) |
| `cut.rounds` | `[settings]` or `[dnn]` | integer | `12` | 1..1000 | policy | R: with cut.iters I and cut.freeze F, the phase's iteration limit R x I + F when cut.cp_iters is 0 |
| `cut.iters` | `[settings]` or `[dnn]` | integer | `300` | 1..1000000 | policy | I: see cut.rounds and cut.stall |
| `cut.k` | `[settings]` or `[dnn]` | integer | `1000` | 0..1000000 | policy | triangle cuts separated on the first solve's Y before the phase starts |
| `cut.stall` | `[settings]` or `[dnn]` | integer | `3` | 0..1000 | policy | S: after W = S x cut.iters iterations, the phase stops when its gap exceeds 3x the gain of the last W (0: off) |
| `cut.freeze` | `[settings]` or `[dnn]` | integer | `600` | 0..1000000 | policy | F: see cut.rounds |
| `cut.warmy` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: the phase starts from the first solve's Y as well as its Z |
| `cut.cp` | `[settings]` or `[dnn]` | text | `100:1000` | text | policy | k:K: the phase, one CP-ADMM solve, separates K triangles every k iterations |
| `cut.hyper` | `[settings]` or `[dnn]` | text | unset | text | policy | K:S[:T]: at each separation the phase also adds up to K rows (b.z - k)(b.z - k - 1) >= 0 on 4 to S members of a region, b = +-1 (the triangles are the 3-member rows), found by T searches a region (40 when not given); pool.on hands them to the children, which keep a row whose member they fix (unset: off) |
| `cut.swap` | `[settings]` or `[dnn]` | integer | `0` | 0..100000 | policy | K: interchange rows (optimality cuts: no exchange with one of the node's assignments improves a global optimum), the K most violated added at each separation of the phase; they travel in the pool (0: none) |
| `cut.swap_eff` | `[settings]` or `[dnn]` | number | `0.01` | 0..1 | policy | cut.swap adds only the rows violated by more than this times the norm of the row's matrix |
| `cut.giveup` | `[settings]` or `[dnn]` | text | unset | text | policy | T:G,...: from iteration T the phase stops when its gap to the cutoff is still above G (unset: the stall rule only) |
| `cut.cp_iters` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | CP-ADMM iteration limit (0: rounds x iters + freeze) |
| `cut.handover` | `[settings]` or `[dnn]` | text | unset | text | policy | N0:A:B[:PHI[:W[:P[:KAPPA]]]]: the phase stops when PHI x gap / rate, the iterations it still needs at the rate of its last W, exceeds C = m x (N0 + A g + B g^P), its children's cost at gap g in 0.1% of the cutoff, and (KAPPA > 0) rate x dC/dgap < KAPPA (unset: the stall rule) |
| `cut.cp_sweeps` | `[settings]` or `[dnn]` | text | `1:1` | text | policy | S[:P]: Dykstra sweeps and passes per CP-ADMM iteration |
| `cut.cp_extrap` | `[settings]` or `[dnn]` | text | unset | text | policy | E:GAMMA[:GUARD[:MODE]]: every E iterations the phase extrapolates its state by GAMMA times its change over the last E/2, guarded (unset: off) |
| `cut.cp_wc_gap` | `[settings]` or `[dnn]` | number | `0` | 0..inf | policy | a phase that starts within this of the cutoff keeps dnn.beta_sched's w instead of wc (0: off) |
| `cut.cp_wc_deficit` | `[settings]` or `[dnn]` | number | `0` | 0..1 | policy | a phase takes wc only when the first solve's primal objective is at least this fraction of |cutoff| below its bound (0: off) |
| `cut.cp_lazycert` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: the lazy certificate in the cut phase's solve too |
| `cut.rc_max_free` | `[settings]` or `[dnn]` | integer | `60` | 0..80 | policy | maximum free assignments for any two-level reduced-cost search (0 disables all). Visit budgets still apply |
| `cut.rc_compact` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: stream RC residuals into the reduction and store reduced pairs in 32 bits when exact, otherwise 64 bits |
| `cut.rc_auto_scale` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: choose the largest safe binary scale for each reduced-cost certificate (0: fixed 256). Applies to all RC searches |
| `cut.rc_nodes` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | maximum search visits across all stages of the two-level reduced-cost bound after CP-ADMM (0 disables the node bound) |
| `cut.rc_split` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: spend up to a fifth of cut.rc_nodes on ordinary stages, then use remaining visits on the final target with joint QAP pruning |
| `cut.rc_frozen_nodes` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | maximum visits for one reduced-cost proof at frozen exit, before retries or CP (0 disables). Requires a warm Y/Z start, retained cuts, an integral objective and no DNN time limit |
| `cut.rc_probe_nodes` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | maximum visits per reduced-cost proof at regular CP checks (default steps 10 and 50), before the iteration cap (0 disables). Requires inherited cuts, cut.warmy, an integral objective and no DNN time limit. Independent of exit RC |
| `cut.rc_probe_late` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: use cut.rc_probe_nodes at CP steps 100, 250, 500, 750 and 1000 instead of 10 and 50, accepting verified exact solutions as well as cutoff proofs |
| `cut.rc_probe_cp_gap` | `[settings]` or `[dnn]` | number | `0` | 0..1 | policy | maximum relative shortfall of the running CP best to start a late RC check (0 disables this test) |
| `cut.rc_probe_gl_gap` | `[settings]` or `[dnn]` | number | `0` | 0..1 | policy | maximum relative shortfall of the fresh GL bound to search at a late RC check (0 disables this test) |
| `cut.rc_probe_record` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: search only on a strict new high among fresh GL values observed at this node's late RC checks |
| `cut.rc_probe_max` | `[settings]` or `[dnn]` | integer | `30` | 0..80 | policy | additional limit on free assignments for cut.rc_probe_nodes |
| `cut.rc_child_nodes` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | maximum reduced-cost search visits per child on the chosen branching line after CP-ADMM (0 disables child screening) |
| `cut.rc_child_two_sided` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: keep forced LAP dual prices and branch on rows and columns in the first child screen, using cut.rc_child_nodes visits |
| `cut.rc_child_retry` | `[settings]` or `[dnn]` | integer | `0` | 0..100000000 | policy | additional visits per limited child, subject to cut.rc_child_retry_pct and cut.rc_child_retry_cap (0 disables retries) |
| `cut.rc_child_retry_pct` | `[settings]` or `[dnn]` | integer | `25` | 0..100 | policy | skip all retries when the number of first-pass visit limits exceeds this percent of the full line (0 disables retries, 100 removes the percentage limit) |
| `cut.rc_child_retry_cap` | `[settings]` or `[dnn]` | integer | `10` | 0..80 | policy | skip all retries when more than this many children hit the first visit limit (0 keeps only the percentage limit) |
| `cut.rc_child_witness` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: use verified exact minima from completed child screens to update the incumbent and omit solved children (requires cut.rc_child_nodes) |
| `cut.xbar` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: rules 8/9 take their marginals from the cut phase's final iterate when a phase ran (0: the first solve's) |
| `pool.on` | `[settings]` | integer | `0` | 0..1 | policy | 1: a node hands its cut pool to its children |
| `dnn.retry` | `[settings]` or `[dnn]` | integer | `0` | 0..1 | policy | 1: a warm-started first solve that ends unfathomed more than 1% of the incumbent below the bound the node inherited is solved again, without its inherited pool and then cold (bound_lab/tai_solves; in the DNN trace as retry S rlb X) |
| `branch.weighted` | `[settings]` or `[branch]` | integer | `1` | 0..1 | policy | rules 1, 3 and 4: weight the U sums by the row's gap fraction |
| `branch.weight` | `[settings]` or `[branch]` | number | `0.5` | 0..1 | policy | the weight of that fraction |
| `branch.xbar_lines` | `[settings]` or `[branch]` | integer | `1` | 1..64 | policy | rules 9, 11 and 12: candidate rows and columns per side from the DNN shortlist |
| `branch.la_exp` | `[settings]` or `[branch]` | number | `0` | 0..500 | policy | rules 10 and 11: L, a line's score is the sum, over the children QPB does not drop, of exp(L x the child's QPB shortfall / the node's QPB gap); they need it set (32 in the runs measured); 0: unset. Rule 12 sets its own exponent at each node, ln(m) / the median QPB increase, whatever this is |
| `sb.k` | `[settings]` or `[sb]` | integer | `4` | 1..1000 | policy | sb: the candidate rows, and the candidate columns where no symmetry is left, by sb.shortlist |
| `sb.shortlist` | `[settings]` or `[sb]` | text | `xbar` | text | policy | sb: how candidate lines are shortlisted: xbar (marginal sum x_ij^2), udb (parent U_dB), ycov (full-Y covariance), or hybrid (interleaved ycov and udb, falling back to ycov when QPB gap exceeds 28%) |
| `sb.all` | `[settings]` or `[sb]` | integer | `0` | 0..1 | policy | sb: 1: every free line is a candidate (0: sb.k rows and columns) |
| `sb.iters` | `[settings]` or `[sb]` | integer | `150` | 1..1000000 | policy | sb: warm ADMM iterations per child |
| `sb.screen` | `[settings]` or `[sb]` | text | unset | text | policy | sb: I:K: two-stage strong branching; stage 1 screens candidate lines at I (< sb.iters) warm ADMM iterations and keeps the best K, stage 2 runs sb.iters on those K (reusing children already fathomed in stage 1). Unset: single stage |
| `sb.power` | `[settings]` or `[sb]` | number | `1` | 0.01..1000 | policy | sb: P: a line's score is the sum over its children of shortfall^P (1: the sum of shortfalls) |
| `sb.exp` | `[settings]` or `[sb]` | text | unset | text | policy | sb: V: a line's score is the sum of exp(L x shortfall / the node's gap) - 1 (V = L > 0), or the Bellman characteristic root L solving exp(-L) + sum exp(-L x (1 - shortfall / gap + eps)) = 1 (V = auto or auto:eps, default eps = 0.10), or the power (V = 0). Unset: the power |
| `sb.early` | `[settings]` or `[sb]` | integer | `0` | 0..2 | policy | sb: 1 or 2: a candidate line is left as soon as its partial score passes the best complete line's, and its other children are not solved; the line chosen is the same. A line's children by decreasing marginal x_ij (1) or by increasing QPB bound (2). 0: every child of every candidate is solved |
| `sb.reuse` | `[settings]` or `[sb]` | integer | `0` | 0..1 | policy | sb: 1: a child of the chosen line that strong branching fathomed is not created, and the others start from the bound they reached there |
| `sb.gap` | `[settings]` or `[sb]` | number | `0` | 0..inf | policy | sb: only at nodes whose relative gap (inc - the node's DNN bound)/(inc - root QPB) is at least this (0: every node) |
| `est.xbar` | `[settings]` | number | `0` | 0..inf | policy | estimator: child weights x_ij^a from the DNN marginals (0: QPB scores) |
| `est.xbar_mix` | `[settings]` | number | `0.1` | 0..1 | policy | estimator: uniform share mixed into the x_ij^a weights |
| `par.hash` | the `-p` file | text | unset | text | policy | FNV-1a of the params file's bytes |
| `QAP_EST_SEED` | environment | text | unset | text | run | estimator: seed for rand() (unset: the fixed sequence) |
| `QAP_EST_SURV` | environment | text | unset | text | run | estimator: b, survivor dives with weights exp(b x); aBETA, survivor dives with weights exp(beta s), s the absolute shortfall; kQ, Knuth's dives inside each start node, g^Q of the child's QPB bound (estimate.C; unset: Knuth's dives from the root) |
| `QAP_EST_SAMPLE` | environment | number | `1` | 0..1 | run | estimator, QAP_EST_SURV: the share of the start nodes sampled as strata (weighted 1/pi) |
| `QAP_EST_ALLOC` | environment | text | `auto` | text | run | estimator, QAP_EST_SURV: neyman (dives where the variance per CPU s is; reads low with Knuth's heavy tails), equal (round the strata in turn), auto (equal for kQ, neyman for survivor dives) |
| `QAP_EST_SAMPLE_W` | environment | text | `unif` | text | run | estimator, QAP_EST_SAMPLE: unif, or qpb (each start node weighted g^2 of its own QPB bound) |
| `QAP_EST_BUDGET` | environment | number | `0` | 0..inf | run | estimator, survivor dives: stop starting dives after this many wall seconds, counted from the end of the strata's setup (0: estimate.par's trials) |
| `QAP_EST_MIN_DIVES` | environment | integer | `1` | 1..1000000 | run | estimator, survivor dives: every stratum with children that branch gets this many dives whatever the budget (then QAP_EST_BUDGET) |
| `QAP_EST_SAMPLE_DEPTHS` | environment | text | unset | text | run | estimator, survivor dives: D:F,D:F,... a start node at depth D is a stratum with probability F, whatever QAP_EST_SAMPLE (unset: QAP_EST_SAMPLE for every depth) |
| `QAP_EST_WARM_KEEP` | environment | integer | `8` | 0..1000000 | run | estimator: the strata whose children keep their parent's DNN state in memory (the rest spill it to a file, QAP_EST_SPILL_MB) |
| `QAP_EST_SPILL_MB` | environment | number | `1000` | 0..1e+09 | run | estimator: MB of spilled strata states a process may write beside QAP_EST_DIVES (past it a stratum's children start cold, without the parent's pool) |
| `QAP_EST_DIVES` | environment | text | unset | text | run | estimator, survivor dives: append a JSON line per stratum and per dive to this file |
| `QAP_EST_DNN_TRACE` | environment | integer | `0` | 0..1 | run | dives runs: 1, the coordinator's worker keeps the DNN trace of every node a dives unit bounds (coord/worker.py sets QAP_DNN_TRACE for the unit and drops this one); the solver ignores it. Registered so that a coordinating instance whose environment has it (a spec's ESTIMATE_ENV) can still run the solver: sko42-est2-261121's gates failed on it, Nov 21 |
| `QAP_SB_PROGRESS` | environment | text | unset | text | run | DNN strong branching: append every child solve to this file and reuse the ones already in it (a node whose process stopped mid-way repeats only what is missing) |
| `QAP_DNN_WARM_DIR` | environment | text | unset | text | run | parent-state store: write each parent's DNN state to this directory and reference it from state files (unset: inline) |
| `QAP_GUIDE_FILE` | environment | text | unset | text | run | guided search order: file holding a target objective and 0-based permutation images; while the incumbent is above the target, a child compatible with an image is pushed last (popped next), and a unit with -o returns once it reaches the target |
| `QAP_BLAS_THREADS` | environment | integer | `1` | 1..64 | run | BLAS threads per solver process (default 1; >1 only for uncontended critical-path solves) |
| `QAP_ALLOW_UNKNOWN` | environment | integer | `0` | 0..1 | run | 1: warn about unknown or retired solver environment variables and continue |
| `par.file` | `-p` | text | unset | text | run | -p: the params file |
| `QAP_DNN_TRACE` | environment | text | unset | text | diagnostic | append a line per DNN node to this file |
| `QAP_DNN_TRACE_HIST` | environment | integer | `0` | 0..1 | diagnostic | 1: the trace line carries the CP cut phase's running best at each check (| hist it:best ...) |
| `QAP_DNN_TRACE_FIRST` | environment | integer | `0` | 0..1 | diagnostic | 1: the trace line carries the first solve's value at each check (| fhist it:value ...; under dnn.lazycert a skipped check's estimate) |
| `QAP_NODE_TRACE` | environment | text | unset | text | diagnostic | append a line per node taken off the stack (fixes, bounds, how it ended, the branching line; bnb.C) to this file |
| `QAP_RC_TRACE` | environment | text | unset | text | diagnostic | append one line of reduced-cost bound and child screening results per attempted node to this file |
| `QAP_SB_TRACE` | environment | text | unset | text | diagnostic | append a line per strong-branching node (the line chosen, every candidate's score, solves, iterations, CPU; bnb.C) to this file |
| `QAP_DNN_POOL_CHECK` | environment | integer | `0` | 0..1000000 | diagnostic | check each assembled pool term on this many random permutations |
| `QAP_EST_HIST` | environment | text | `dive_history_nug25_2.txt` | text | diagnostic | estimator: the per-dive history file |
| `QAP_EST_CHILD_QPB` | environment | integer | `0` | 0..1 | diagnostic | estimator: 1 weights each child a dive may take (and the first draw) by its own QPB bound, not the parent's prediction |
| `QAP_XBAR_DEBUG` | environment | integer | `0` | 0..2 | diagnostic | 1: print the rule 8/9 line choice per node to stderr; 2: also every free line ranked by its marginal score |
<!-- settings-table-end -->

### Long runs: checkpoint and resume

```sh
./bnbdrv -p PARAM/default.par -u 3488 -o nug24.state -k 600 ../qaplib/nug24.dat   # checkpoint every 10 min
./bnbdrv -p PARAM/default.par -o nug24.state -k 600 -r nug24.state ../qaplib/nug24.dat  # after a crash
```

The state file (format in `latest/state.h`) holds the open nodes, the
incumbent, the root bound and all statistics, plus the Frank-Wolfe point of
each open node's parent (a child starts its bound there), with doubles at full
precision,
so a resumed run makes exactly the same decisions: the final node counts, FW
iterations and per-level tables equal an uninterrupted run
(`tests/resume_test.py`). A SIGUSR1 to a run started with `-o` also saves the
state and stops it at the next node. Since version 8 the file also records
the settings the run resolved ("Settings" above), and `-r` refuses a file
written under other settings unless `--allow-settings-change` is given.

**Check the exit code.** With `-o`, the driver writes a temporary file and
renames it over the checkpoint only after a successful close. A failed
periodic, stop or final save exits 1. The last successful checkpoint may
still be on disk. A timed or signalled stop with a saved frontier uses
exit 3. A normal finish or intentional `-d` pass exits 0.

**Match the problem.** Version 11 records a 64-bit fingerprint of the
original dimension, matrices, shift and parsed symmetry restrictions.
Use `./bnbdrv --print-problem-id ../qaplib/nug12.dat` from `latest/` to
compare it with the second line of a checkpoint. Moving or reformatting
the data preserves the fingerprint if the same symmetry applies. After
renaming an instance, pass the original `-s` file if the default lookup
would change. This detects accidental mix-ups. Neither override flag
permits a mismatch.

**Older checkpoints.** Versions 1–10 lack this fingerprint. After checking
the original data and symmetry yourself, add `--allow-legacy-state` to
the resume command and save to a new path with `-o`. The new file is bound
to that problem. The parallel launcher accepts the same option with
`--resume` for versions 8–10. Use the serial driver for earlier files.
Keep distributed runs on their launch build. See [coordinator migration](coord/README.md)
for runs from before params version 2.

With the DNN bound, a branched node's final ADMM state (Z and Y), from
which its children start, is held in memory only. It goes into the state file
(version 6) only with `ship.bits = 16|32|64` in the params file (bf16, fp32
or the exact doubles). With 64, a stopped and resumed DNN search is the uninterrupted
search node for node (`make shipcheck`): 64 ships the whole matrices, since
with `DNN_CORE_NOSYMV` (the default) Z and Y are symmetric to rounding only and
a mirrored upper triangle is not the parent's state; 16 and 32 ship the upper
triangles. Without it, nodes restored from a
file start their ADMM cold, which costs iterations but nothing else. This
matters for `bench/parallel.py`, whose tasks are state files: on nug30,
`ship.bits = 32` took 15% off the CPU on an identical tree.

**The parent-state store** (state version 9, `docs/parent_state_store.md`).
At m = 40 a shipped state is 10 MB of text, and every file that mentions the
parent carries it. With `QAP_DNN_WARM_DIR=DIR` in the environment the solver
writes each parent's state once to `DIR/<hash>.dnn` and the warm line says
`@<path>` instead (relative to the state file's directory when the store is
under it, absolute otherwise); a reader takes the token from that file, and
a missing file is an error, never a silent cold start. A state file and its
store directory travel together: copy `warm/` along with a checkpoint.
Without the variable the file is self-contained, as before. `make shipcheck`
checks that a stop and resume through the store is the same search node for
node.

### Several cores: bench/parallel.py

```sh
python3 bench/parallel.py qaplib/nug20.dat --jobs 4 --ub 2570
python3 bench/parallel.py qaplib/nug24.dat --jobs 4 --ub 3488 --checkpoint nug24.ckpt --checkpoint-every 600
python3 bench/parallel.py qaplib/nug24.dat --jobs 4 --ub 3488 --resume nug24.ckpt   # after a restart
```

For scale: nug25 with the known optimum as the incumbent (`--ub 3744
--jobs 4`, default.par at db8df94, 4 cores at 2.8 GHz) took 52,989,998 nodes,
18,353 CPU seconds and 78 minutes wall. `bench/sample_estimate.py` had
predicted 18,652 +- 11,627 CPU seconds from 600 sampled depth-3 subtrees. With
`--params PARAM/nug_deep.par` (rule 6 down to depth 6 and fewer "can't fathom"
FW iterations; tuned for grid instances, slower on esc16a and tai17a, see
bench/LOG.csv) the same run took 40,183,792 nodes, 12,362 CPU seconds and
53 minutes.

The root is solved serially and its children go into a pool; up to `--jobs`
solver processes each take a chunk of nodes. When a worker is idle and the
pool is empty, the busiest worker is sent SIGUSR1 and its remaining nodes are
split among the idle ones. Statistics are summed and printed in the solver's
own format (`Total Time` is CPU summed over workers). With a fixed upper bound
such as the optimum, node and FW totals are identical to a serial run
(`tests/parallel_test.py`). `--checkpoint F` periodically rewrites F, an
ordinary state file holding every open node (the pool plus the nodes the
running tasks were given) and the totals of the finished tasks, without
stopping any worker; `--resume F` continues it (redoing at most the tasks that
were in flight), or `bnbdrv -r F` finishes it serially. SIGTERM writes F the
same way before stopping the workers, and `--wall-limit S` stops the workers
at their next node after S seconds, writes F and exits 3. (Before Nov 8 2026
a checkpoint stopped every worker and launched nothing until the last had
exited, which on long-task instances such as tho40 idled 70% of the machine.) `bench.py run --jobs N` runs each
instance this way; compare such runs with `compare --time wall`.

The workers write their parents' DNN states to a parent-state store
(`--warm-dir`, default `WORKDIR/warm`; `--warm-dir ''` for the inline tokens
of before Nov 9 2026), so a task file carries a reference per parent instead
of 10 MB of text, and the coordinator never parses a token. A checkpoint is
written with references into its own `warm/` directory next to it (the
referenced files are hard-linked or copied there), so `F` and `warm/` are the
unit to keep or move; `--resume F` reads them from there.
`--checkpoint-inline` writes a self-contained checkpoint instead, for a
hand-off to another machine. At every checkpoint the store files no open
node references, and no running worker can still be writing, are deleted.

On this 4-vCPU container nug16a ran 3.2x faster in wall time with 4 workers and
nug17 2.7x; total CPU rises somewhat under full load, so expect less than
N-fold on shared machines.

Known optimal solutions are in `QAPSOLN/<name>.sln`. The first line is `n` and
the optimal objective, and the second line is the permutation (absent for
esc32d, kra30a, kra30a-old, kra30b, kra30b-old, tai25a and tho30, whose files
held `<value> ??`; they, nug27, nug28 and nug30, which lacked n on the first
line, were repaired on Nov 8 2026, and kra32's was rebuilt from a tabu
solution checked against the data file). `bench.py` reads only a first line
of exactly `n optimum` and treats anything else as unknown.

Three data files are scaled variants, not the QAPLIB originals: `qaplib/kra30a.dat`,
`kra30b.dat` and `kra32.dat` have the flow and distance matrices swapped and every
distance divided by 5, so their optima are 17,780, 18,284 and 17,740 (QAPLIB's
88,900, 91,420 and 88,700 divided by 5) and every bound on them is one fifth of
the literature's. The unscaled originals are `kra30a-old.dat`, `kra30b-old.dat`
and `kra32-old.dat`. Pass the matching `--ub` (17780 for `kra30a.dat`, 88900 for
`kra30a-old.dat`).

When the solver starts, it prints two facts about the instance that affect
the search:

- `objective values are even integers: fathoming tolerance 1.95`. A node is
  fathomed when its bound exceeds `incumbent - tolerance`. The tolerance is
  1.95 only when every objective value is provably even (A and B symmetric
  integer matrices, even a_ii·b_kk, even C), 0.95 for other integer data, and
  0 otherwise. This used to be 1.95 for every instance, which could cut off
  optima with odd values.
- `symmetrized B`. The bound assumes symmetric A and B. When only one of them
  is symmetric, the other is replaced by (M + M')/2, which leaves every
  objective value unchanged. If neither is symmetric (for example the bur
  family), the solver prints a warning and its results aren't reliable.

### Output

The run ends with a `---- RESULTS ----` block:

```
    Total Time: 0.243727 seconds        <- CPU time (clock()), not wall time
         Nodes: 2455 / 1635 / 65        <- nodes evaluated / fathomed / enumerated
    root bound: 477.493
 fw iterations: 132715                  <- total Frank-Wolfe iterations
```

After that come a per-depth table (nodes, fraction fathomed, fraction of
columns eliminated, time), a breakdown of which params level handled each
depth, and relative-gap statistics.

When the DNN bound ran, three more tables follow (Nov 9, state version
7, which saves their counts). From nug24 with the nug30 recipe:

```
DNN bound by level:
level    nodes	%fathom	%gaveup	      iters	 it/node	    time
 1           6	0.5000	0.5000	       1193	   198.8	   11.12
 2          69	0.9275	0.0725	       3017	    43.7	   26.47
 3         110	0.9727	0.0273	       3175	    28.9	   22.76
 4          63	1.0000	0.0000	       1404	    22.3	    8.00

Fathoms by cause:
level  fathoms	     qpb	     dnn	    cuts	  popped
 0           0	       0	       0	       0	       0
 1           3	       0	       3	       0	       0
 ...
```

`DNN bound by level`: the nodes the DNN bound ran on, the fractions it
fathomed and gave up on as hopeless (`dnn.giveup`), its ADMM
iterations and CPU seconds. `Cut phase by level` (only with
`cut.zone`): nodes, fraction fathomed, CPU. `Fathoms by cause` splits
each depth's fathoms: by QPB, by the DNN bound, by the cut phase, and nodes
popped after the incumbent improved past their bound (`qpb` is what is left
after the other three; a run resumed from a state file before version 7 has no
causes for its first part). Runs without the DNN bound print exactly what they did.

With DNN strong branching (`strong =`, below) the head has one more line and
a fourth table follows, both only where it chose a line.

```
 strong branch: 7 nodes, 448 child solves, 5220 iterations, 12.2 s

Strong branching by level:
level    nodes	  solves	      iters	    time
 1           7	     448	       5220	   12.20
```

by the depth of the node that branched: the nodes whose line it chose, the
child solves it ran, their ADMM iterations and CPU seconds. That time is in
the level table's and the total, and in none of the DNN tables.

`bnbdrv -p P -r F instance` on a state file with no open nodes prints its
statistics as a finished run's report and stops. `bench/parallel.py` and the
coordinator (`coord/`) use it to print the solver's own tables after their
summed RESULTS head.

### Params file format

A params file (version 2, Dec 6, 2026; `docs/params_v2_design.md`, `latest/params.h`) is a list of named
sections of `key = value` lines; `#` starts a comment. An example, after `tests/par/sb.par`:

```
[settings]
ship.bits = 64
dnn.giveup = 20
dnn.warm = 1
sb.k = 2

[qpb qpb150]
qpb.kind = qp-param
qpb.fw = 150
qpb.fw_giveup = 100
qpb.param_step = 30

[branch r4]
rule = 4
lookahead_fw = 25
candidates = 30

[branch r2]
rule = 2

[sb sb-d1-3]
sb.iters = 40

[block d0]
when = depth 0
branch = r4
bounds = qpb150

[block d1-3]
when = depth 1:3
branch = r4
strong = sb-d1-3
bounds = qpb150, dnn

[block rest]
branch = r2
bounds = qpb150
```

| section | holds |
|---|---|
| `[settings]` | the run-wide keys, and the default of every per-node key ("Settings" above: the table's where column) |
| `[block NAME]` | `when`, `branch`, `bounds` and `strong`: which nodes, and how they are bounded and branched |
| `[branch NAME]` | `rule`, `lookahead_fw`, `candidates`, and the `branch.*` keys that differ from `[settings]` |
| `[qpb NAME]` | `qpb.kind`, `qpb.fw`, `qpb.fw_giveup`, `qpb.param_step` |
| `[dnn NAME]` | the per-node `dnn.*` and `cut.*` keys that differ from `[settings]` |
| `[sb NAME]` | DNN strong branching's `sb.*` keys that differ from `[settings]` |

- **A node takes the first block whose `when` it meets**, in file order: `depth A`, `depth A:B` or `depth A:`
  (A and deeper), then optionally `, gap > G` and/or `, gap <= H`. The gap is (inc - b) / (inc - root QPB), b the
  bound the node inherited (its parent's, or the lookahead's prediction): 1 at the root and before an incumbent.
  One block has no `when`, the last: every other node.
- **`bounds = QPBNAME[, DNNNAME]`**: the `[qpb]` section's bound, then, where a second name is given, the DNN
  bound (latest/dnn.C) at the nodes it does not fathom whose relative QPB gap (inc - QPB) / (inc - root QPB) is at
  most `dnn.maxgap`, with that `[dnn]` section's values, or [settings]' for the built-in name `dnn`. A child of a
  DNN miss at the deepest depth at which a block lists the bound (the startup line `DNN bound in blocks ...` names
  it) keeps the bound for `dnn.ext` more levels, with [settings]' values.
- **`strong = SBNAME`**: DNN strong branching with that section's values ("DNN strong branching" below). It needs
  the block's DNN bound and `dnn.warm = 1`.
- **`qpb.kind`**: `qp` (QPB), `qp-param` (QPB, parametric), `qp-glb` (QPB and GLB), `glb` (Gilmore-Lawler), `pb`
  (QPB's Frank-Wolfe from J/n stopped after its first step, which is the projection bound, thesis Lemma 2.5.1).
  `qpb.fw` and `qpb.fw_giveup` (Frank-Wolfe iterations for the bound, and once the node cannot fathom) belong to
  the three QPB kinds, `qpb.param_step` (the parametric bound's step) to `qp-param` and `qp-glb`; `glb` and `pb`
  take no budgets.
- **`rule`**: 1 U-sum, 2 U-fathom, 3 strong, 4 lookahead, 6 eccentric, 7 eccentric lookahead, 8 DNN marginals,
  9 lookahead between the two marginal lines, 10 lookahead with the size score, 11 rule 9's lines with the size
  score, 12 the hybrid lookahead (8, 9, 11 and 12 use the DNN marginals where the bound ran; 10 and 11 need
  `branch.la_exp`). Rules 3, 4 and 7-12 read `candidates` (the best _ rows of U, or `all`) and, under a QPB kind,
  `lookahead_fw` (Frank-Wolfe iterations for each lookahead child, from the parent's X); rules 1, 2 and 6 read
  neither.

The reader checks what it can, and stops with exit code 2 and the file's line on an unknown section or key, a
key in the wrong section, a name used twice, a reference to no section or to one of another type, a section no
block uses, a `when` that does not parse, the catch-all block missing or not last, a block no node can reach
(earlier blocks take every node it describes), a value a rule or bound kind does not read or one it needs and
lacks, rule 10 or 11 without `branch.la_exp`, and strong branching without the DNN bound or `dnn.warm`. Each run
prints the blocks after the settings (`block NAME | when | rule ... | bounds ... | strong ...`), as
`--print-settings` does. The settings hash covers each block's condition and the values that act, not names,
comments or the order of the other sections; `bnbdrv --print-blocks -p F` prints the text it hashes.

`experiments/wil50_feasibility/fullrun/fullrun.par` and `infra/phase1/recipes/*.par` are complete examples;
`bench/envpar.py base.par --env OLD=VALUE ... -o new.par` adds a pre-Nov-9 environment recipe to a file's
`[settings]`.

Version 1 (until Dec 6, 2026) was positional: a symmetry flag, a depth limit, a number of levels, then per level
a gap and a depth threshold and seven numbers (rule, Frank-Wolfe iterations for the bound, when it cannot fathom,
for row selection, the bound kind, the parametric step, the best _ rows), then `[settings]`, where `dnn.depths`,
`sb.depths`, `cut.maxdepth` and `cut.giveup_depth` (and the flag `-x`) said where the DNN bound, strong branching
and the cut phase ran. Every tracked file was converted by `tools/params_v1_to_v2.py` (each block notes the
version-1 level it comes from; two files that set a depth limit say to pass `-d`); the old files and the solver
that reads them are at git tag `params-v1`. The new solver refuses a version-1 file with a message that names
both, and a state file written before resumes only with that build; a coordinator run from before resumes on
this one after verifying the original data and symmetry and converting the run in place
with `python3 -m coord.qapctl params-v2 RUN --backend B --allow-legacy-state` (coord/params_v1.py).
`python3 tools/params_v1_to_v2.py translate OLD.par NEW.par` converts a file; `check OLD.par [NEW.par]` compares
the two at every depth and on a grid of gaps.

Rule 5 (learned branching, whose coefficients file `latest/lgb_init.txt` was
never in the repository) and bounds 3 (QPB with the Frank-Wolfe improvement
procedure; 1 is QPB without it), 6 (EVB3, whose code was not built, so it ran
as bound 1) and 7 (never implemented) were removed on Dec 3, 2026: a params
file that names one is refused. Bound 5 (`pb`) stays: the QP bound with its
Frank-Wolfe budgets forced to one step from J/n, which is PB (the projection
bound's own code, `pbnd`, was never called, and went with them). No checked-in params file named a
bound among them; the three that named rule 5 (`buff.par`, `nug20_5.par`,
`top_5.par`) were removed with it.

Rule 6 branches on the free location farthest from the other free locations
(largest B entry), at no per-node cost. `PARAM/eccentric.par` is
`default.par` with rule 6 instead of lookahead at depths 3-4. It is much
faster on dense instances (nug20 2.1x, nug21 1.7x, tai17a 2.0x, standard
suite 1.3x) but slower where the flow matrix is sparse and lookahead pays
for itself (chr15a 1.4x slower, esc16a more than 2.9x slower), so it is not
the default. See `bench/LOG.csv`.

Rule 7 is lookahead on a smaller candidate set: the `candidates` most eccentric
free locations (columns) and the `candidates`-1 rows with the largest U sums,
instead of rule 4's `candidates` best rows and columns by U. `default.par`
uses it at depths 3-4 with `candidates = 3`. Measured against rule 4 there
(5 rows + 5 columns): standard suite time 0.938, nug24 0.937, large set
about 0.84 (esc16a 0.69, chr15a 1.13 slower). It keeps lookahead's payoff
on sparse-flow instances, which rule 6 loses.

Rules 8 and 9 use the DNN bound's marginals and fall back to lookahead where it
did not run.
- **Rule 8** branches on the line (row or column) of the DNN solution's
  marginals x̄ with the largest sum of squares: the line where the relaxation
  is most decided. On nug30 it took 16% off the CPU (4,904 to 4,133 s, depth-3
  misses 85 to 59). `PARAM/nug_deep_xbar_all.par` uses it at every node
  through depth 6; with the DNN bound from depth 1 it is the nug30 record
  setting.
- **On nug28 rule 8 lost 37%.** Rule 9 is a hedge: lookahead between the two
  marginal lines (rule 8's row and its column), chosen by the children's QPB
  bounds. It gives nug30 -13% and nug28 +8%
  (`experiments/wil50_feasibility/tuning`).
- **Rule 10** is rule 4's lookahead with another score (Nov 23;
  `experiments/branching_lab/ucheap` on `claude/cool-babbage-ilnogj`). The
  candidates are the branch's `candidates` best rows and columns by U sum,
  every free line when that number is m or more (rows only while symmetry is
  left). Every child of a candidate is bounded by QPB as rule 4 bounds it,
  with the branch's `lookahead_fw` Frank-Wolfe iterations. A child's shortfall s is the cutoff less that bound. The node
  branches on the line with the least sum, over the children QPB does not
  drop, of exp(L s / G), G the node's own QPB gap and L = `branch.la_exp` (a
  child QPB drops adds nothing): one child far from the cutoff outweighs
  several near it, which rule 4's sum of the children's bounds cannot see. It
  needs no DNN bound.
  - `branch.la_exp` has no default: a params file that uses rule 10 must set
    it, or the run stops at startup. 32 is the value of every run measured.
  - Measured with every line a candidate at every lookahead level of the
    nug30 recipe: nug30 3,420 nodes and 2,392 CPU s (rule 9: 4,285 to 4,365 and
    3,314 to 3,421), tho30 8,581 and 6,350 (14,815 and 9,375); the lookahead
    over every line is under 2% of that CPU. Under DNN strong branching at
    depth 1: 3,140 and 7,757 nodes. On three depth-3
    subtrees of tho40 every line gains nothing (1,862 nodes against rule 9's
    1,818, one subtree 38% larger): see rule 11. Not measured: a shortlist
    shorter than every line (by U sum), and any tai instance.
  - `PARAM/rule10.par` is the rule alone, for the brute-force check.
- **Rule 11** is rule 9 with rule 10's score: the candidates are the
  `branch.xbar_lines` rows and columns with the largest DNN marginal scores
  (rule 4's candidates where no DNN bound ran or symmetry is left, as for rule
  9), chosen by the exponential score on their children's QPB bounds. It needs
  `branch.la_exp` as rule 10 does.
  - Which of the two depends on the instance, as the width of rule 9's
    shortlist did (above): nug30 3,261 nodes under rule 11 against 3,420 under
    rule 10 with every line and 4,285 to 4,365 under rule 9; three depth-3
    subtrees of tho40 (`branch.xbar_lines = 2`) 1,607 nodes under rule 11,
    1,862 under rule 10 with every line, 1,818 under rule 9; tho30 14,303
    under rule 11 (one line a side: the marginal lines hold nothing there),
    8,581 under rule 10 with every line, 14,815 under rule 9.
- **Rule 12** (`BRANCH_HYBRID_LA`, Dec 1) is a two-stage hybrid lookahead rule:
  at each node it forms the rank-interleaved union of full-`Y` DNN covariance
  coupling energy (`sum ||Y_(ij),: - x_ij x||_2^2`) and smooth exponential
  parent-`U` score (`U_dB`, `sum exp(-k_U U_ij)` over open cells with
  `k_U = 0.5 ln(m) / median(U_open)`), taking `branch.xbar_lines` candidates
  per side (or `candidates` rows by `U_dB` under symmetry or without DNN), and
  scores them by rule 10's exponential QPB lookahead, whose exponent sets
  itself at each node, `k = ln(m) / median(dQPB)`, whatever `branch.la_exp`
  (rules 10 and 11's) says: every rule 12 result was measured so, and a file
  that has rule 10 at some depth needs `branch.la_exp` set (Dec 2). When the cheap bound's relative gap exceeds 28%
  and DNN marginals are present (such as `tai*b`), the node falls back to rule
  9's 1-per-side `xbar` shortlist and 2-step lookahead so a loose QPB bound
  cannot override the DNN lines. `PARAM/rule12.par` is the rule alone, for the
  brute-force check. See `docs/strong_branching_findings.md`.

### The DNN bound

A block lists it: `bounds = QPBNAME, dnn` (or a `[dnn]` section's name), "Params file format" above. The runs
below were made with version 1's flag `-x D1:D2[:G[:H[:W]]]` (until Dec 6, 2026): the bound at depths D1 to D2,
with `dnn.maxgap` G (default 1), `dnn.giveup` H (0) and `dnn.warm` W (0). In version 2 the same run lists the bound
in its blocks at those depths, with those keys in `[settings]`: `tests/par/default_ship64_d2-4.par` is
`default_ship64.par` under `-x 2:4:1:0:1`, `PARAM/nug30_record.par` the nug30 record's
`nug_deep_xbar9_all.par -x 1:7:1:200:1`. The flag is now an error that says so.

`latest/dnn.C` computes a certified lower bound from the doubly nonnegative
(DNN) SDP relaxation (experiments/dnn_bound). It is far stronger than QPB and
far more expensive, so it pays only near the top of the tree: nug20 with
`-x 2:2` takes 84,592 nodes and 117 s (QPB alone 526,205 nodes, 197 s), with
`-x 2:3` 141 nodes and 105 s. With 4 workers (bench/parallel.py --extra "-x ..."),
the known optimum as incumbent, 2.8 GHz:

| run | nodes | CPU s | wall |
|---|---|---|---|
| nug24 default.par, QPB only | ~25M | ~5,000 | ~25 min |
| nug24 default.par -x 2:3 | 299 | 796 | 4.4 min |
| nug25 default.par, QPB only | 52,989,998 | 18,353 | 78 min |
| nug25 nug_deep.par -x 2:3 | 10,234,599 | 5,065 | 22 min |
| nug25 nug_deep.par -x 2:4 | 4,622,159 | 4,055 | 18 min |
| nug25 nug_deep.par -x 2:5 | 717 (DNN: 710, 678 fathomed, 3,256 s) | 3,279 | 15 min |
| nug27 nug_deep.par -x 2:5 | 675 (DNN: 663, 641 fathomed, 4,405 s) | 4,428 | 20 min |
| nug28 nug_deep.par -x 2:5 | 1,736 (DNN: 1,727, 1,664 fathomed, 12,926 s) | 12,976 | 62 min |
| nug30 nug_deep.par -x 2:5:1:300, then 2:6:1:300 | 45,486,332 (DNN: 5,615, 5,403 fathomed, 26,770 s) | 40,555 | ~3.0 h (experiments/nug30_solve) |
| nug30 nug_deep.par -x 2:6:1:300 (clean run) | 6,532,419 (DNN: 5,764, 5,551 fathomed, 17,192 s) | 18,614 | ~1.3 h (experiments/nug30_solve) |
| nug30 nug_deep.par -x 2:6:1:300 (A/B, ff1f044, 2.8 GHz container) | 6,532,419 (DNN: 5,764, 5,551 fathomed, 26,726 s) | 28,428 | ~2.1 h |
| nug30 nug_deep.par -x 2:7:1:300:1 (same machine) | 5,817 (DNN: 5,807, 5,595 fathomed, 23,537 s) | 23,618 | 1.7 h (experiments/nug30_solve) |
| nug30 nug_deep.par -x 2:7:1:300:1 + Peaceman-Rachford, degree 4 (Nov 1, 2.1 GHz) | 4,528 (DNN: 4,518, 4,355 fathomed, 11,677 s) | 11,748 | 50.5 min (experiments/wil50_feasibility/stronger_bounds/search) |
| **nug30 record setting (Nov 5, 2.1 GHz, below)** | **3,820 (DNN: 3,819, 3,678 fathomed, 3,248 s)** | **3,270** | **14.2 min** (experiments/nug30_solve/nov5_cloud) |
| nug25 nug_deep.par -x 2:5:1:300 (at 0a179fc, 2.8 GHz) | 761 (DNN: 754, 720 fathomed, 1,086 s) | 1,100 | 4.7 min |
| nug25 nug_deep.par -x 2:5:1:300:1 (warm start) | 717 (DNN: 710, 678 fathomed, 1,039 s) | 1,055 | 4.5 min |

The same runs on an Apple M2 Pro laptop (6 P + 4 E cores, Accelerate,
`--jobs 8`, 2026-10-29). CPU is summed over 8 workers, so compare wall:

| run (M2 Pro, 8 workers) | nodes | CPU s | wall |
|---|---|---|---|
| nug25 nug_deep.par -x 2:5:1:300:1 (4 workers, OpenBLAS) | 750 (DNN: 743, 709 fathomed, 554 s) | 684 | 2.6 min |
| nug27 nug_deep.par -x 2:5 | 676 (DNN: 663, 641 fathomed, 1,357 s) | 1,363 | 3.3 min |
| nug28 nug_deep.par -x 2:5 | 1,736 (DNN: 1,727, 1,664 fathomed, 3,994 s) | 4,003 | 9.2 min |
| nug30 nug_deep.par -x 2:7:1:300:1 | 585,550 (DNN: 5,834, 5,619 fathomed, 8,240 s) | 8,355 | 19.7 min (experiments/nug30_solve) |
| nug30 nug_deep.par -x 2:7:1:300:1 (Apple M1, 4 P + 4 E cores, 8 workers) | 536,075 (DNN: 5,858, 5,643 fathomed, 18,231 s) | 18,383 | 42.9 min (experiments/nug30_solve) |
| nug30 record setting (Nov 4) | 3,844 (DNN: 3,843, 3,701 fathomed, 1,826 s) | 1,838 | 5.4 min (experiments/nug30_solve) |
| **nug30 record setting (Nov 7, below)** | **3,934 (DNN: 3,933, 3,788 fathomed, 1,358 s)** | **1,370** | **3.3 min** (experiments/nug30_solve) |
| kra30a, the nug30 record setting, `--ub 17780` (scaled file; Nov 7) | 198 (DNN: 197, 190 fathomed, 100 s) | 101 | 18 s (experiments/kra30_solve) |
| kra30b, the nug30 record setting, `--ub 18284` (scaled file; Nov 7) | 3,446 (DNN: 3,445, 3,315 fathomed, 1,252 s) | 1,261 | 3.1 min (experiments/kra30_solve) |
| tho30, the nug30 record setting, `--ub 149936` (Nov 7) | 18,410 (DNN: 18,403, 17,680 fathomed, 6,354 s) | 6,401 | 15.6 min (experiments/tho30_solve) |
| **nug30 record setting + rule 9 (`nug_deep_xbar9_all.par`; Nov 8)** | **3,705 (DNN: 3,704, 3,563 fathomed, 1,256 s)** | **1,270** | **3.0 min** (experiments/nug30_solve) |
| tho30, record setting + rule 9 (Nov 8) | 14,822 (DNN: 14,819, 14,213 fathomed, 4,683 s) | 4,733 | 10.9 min (experiments/tho30_solve) |
| tho30, record setting + side-1 cut phase through depth 2 (Nov 8) | 17,786 (DNN: 17,779, 17,056 fathomed, 6,113 s) | 7,172 | 17.1 min (experiments/tho30_solve) |
| tho30, the same with the CP form (`cut.cp = 100:1000`; Nov 8) | 17,786 (DNN: 17,779, 17,056 fathomed, 5,957 s) | 6,994 | 17.3 min (experiments/tho30_solve) |
| kra30b, record setting + rule 9, `--ub 18284` (Nov 8) | 1,686 (DNN: 1,685, 1,620 fathomed, 644 s) | 651 | 1.8 min (experiments/kra30_solve) |
| kra32, record setting + rule 9, `--ub 17740` (no symmetry file; Nov 8) | 10,807 (DNN: 10,806, 10,440 fathomed, 5,554 s) | 5,603 | 13.8 min (experiments/kra30_solve) |
| kra30a-old, record setting, `--ub 88900`, no symmetry file (Nov 8) | 873 (DNN: 872, 842 fathomed, 369 s) | 373 | 56 s (experiments/kra30_solve) |
| kra30b-old, record setting, `--ub 91420`, no symmetry file (Nov 8) | 28,112 (DNN: 28,111, 27,072 fathomed, 17,929 s) | 18,063 | 47.4 min (experiments/kra30_solve) |
| kra32, record setting, `--ub 17740` (scaled file, no symmetry file; Nov 8) | 10,852 (DNN: 10,851, 10,484 fathomed, 7,368 s) | 7,406 | 17.7 min (experiments/kra30_solve) |
| sko42t (grid second, `SYM/sko42t.sym`), record setting, `--ub 15812` (Nov 8, stopped after 5.5 h) | 9,651 bounded, 9,318 fathomed, 3,168 open and growing | 32,988 so far | checkpoint kept, not finished (experiments/sko42_solve) |
| tho40t (grid second, `SYM/tho40t.sym`), record setting + rule 9, `--ub 240516`, traced (Nov 8, stopped after 5 h) | 29,254 bounded, 28,271 fathomed, 5,440 open | 40,691 so far | not finished; with a depth-2 sweep, tree estimated at 6e5-3e6 nodes (experiments/tho40_estimate) |

With plain `-x 2:5` the trees match the Xeon runs exactly (nug27, nug28).
With the give-up threshold and warm starts (`-x ...:300:1`) a few decisions
at the cutoff go the other way: nug25 took 750 nodes instead of 717, and on
nug30 two depth-7 nodes missed where the Xeon fathomed all 96, so 580,000
QPB-only nodes followed below depth 7 (84 CPU s, 1% of the run). Per DNN
node the laptop is about 3x faster than the 2.8 GHz Xeon (depth 3: 1.9 s
against 5.8; depth 4: 1.2 against 3.5).

**The nug30 record setting** (Nov 7: 1,370 CPU s and 3 min 16 s on the
M2 Pro with 8 workers; the Nov 5 subset of it, without the last line of
switches, took 3,270 CPU s and 14 min 9 s on 4 cores of a 2.1 GHz Xeon; how
each switch got there is in `experiments/nug30_solve/README.md`) **is the
solver's default since Nov 8 2026**: with no `[settings]` section,

```sh
python3 bench/parallel.py qaplib/nug30.dat --jobs 8 --ub 6124 \
    --params PARAM/nug30_record.par \
    --checkpoint nug30.ckpt --checkpoint-every 300
```

gives the record tree (3,716 nodes with rule 9, verified node for node
against the explicit recipe). A `[settings]` key still overrides every
default, and writing the recipe out is harmless. The defaults that changed
on Nov 8, old -> new, for anyone whose A/B control was "unset" (the keys are
Nov 9's names; until then each was an environment variable, `QAP_DNN_BETA`
for `dnn.beta` and so on, `bnbdrv --settings-map` lists them):

| setting | old default | new default | setting | old default | new default |
|---|---|---|---|---|---|
| `dnn.gamma1` | 0 | 1.0 | `DNN_CHOLQR_PASSES` | 2 | 1, then removed Nov 9 |
| `dnn.gamma` | 1.6 | 1.0 | `DNN_R32_NONCERT` | 0 | 1, then removed Nov 9 |
| `dnn.cheb` | 2 | 3 | `dnn.cross` | 0 | 2 |
| `dnn.tight_lam` | 0 | 2 | `dnn.lazycert` | 0 | 1 |
| `dnn.beta` | 0.3 | 0.21 | `DNN_CORE_NOSYMV` | 0 | 1, then removed Nov 9 |
| `dnn.refresh` | 20 | 120 | `DNN_NOSYMW` | 0 | 1, then removed Nov 9 |
| `dnn.warm_y` | 0 | 2 | `DNN_CORE_REFRESH_PARTIAL` | 0 | 1, then removed Nov 9 |
| `dnn.ext` | 0 | 20 | `dnn.beta_sched` | unset (off) | `w=0.36` (`""` turns it off) |
| `dnn.gu_zone` | 0 | 0.003 | `ship.bits` | 0 | 32 |

"Removed Nov 9": the variable and its losing code path are gone
(`docs/settings_plan.md`, step 1), so the winning behaviour is unconditional
and the name is an error. `DNN_GUARD_DIV` (20) and the `DNN_CERTX*`
experiment went the same way. The `dnn.*` keys apply to the search and, with
`dnntest -p`, to `dnntest`, whose cold solves are unaffected by
`dnn.beta_sched = w=...` (a warm-child factor). The cut phase (`cut.*`,
`cut.cp_lazycert`) stays opt-in. The previous form of this block,
for the record (an environment that the solver now rejects;
`bench/envpar.py` converts it):

```sh
export QAP_DNN_GAMMA1=1.0 QAP_DNN_GAMMA=1.0 QAP_DNN_CHEB=3 QAP_DNN_TIGHT_LAM=2 \
       QAP_DNN_BETA=0.21 QAP_DNN_REFRESH=120 QAP_DNN_WARM_Y=2 DNN_CHOLQR_PASSES=1 \
       QAP_DNN_EXT=20 QAP_DNN_GU_ZONE=0.003 QAP_DNN_SHIP=32 DNN_R32_NONCERT=1 \
       DNN_ADMM_CROSS=2 DNN_CORE_LAZYCERT=1 DNN_CORE_NOSYMV=1 DNN_NOSYMW=1 \
       DNN_CORE_REFRESH_PARTIAL=1 DNN_BETA_SCHED=w=0.36
```

It is tuned on nug30. Rule 8 lost 37% on nug28, so for other sizes
compare against `nug_deep.par` or rule 9 first.

It needs LAPACK. On macOS the makefile links Apple's Accelerate framework
(on the M2 Pro, 30 ms per ADMM iteration on a nug30 m=28 node against 40 ms
with scipy-openblas32 and 73 ms on the Xeon; Accelerate's per-process speed
drops about 1.5x with 10 processes running, since the AMX units are shared,
but total throughput still rises up to 10). The solver cannot set
Accelerate's thread count, so `export VECLIB_MAXIMUM_THREADS=1` before
running several solver processes by hand; `bench/parallel.py` sets it for
its workers, and `bnbdrv` warns when it is unset and a block lists the DNN bound. Elsewhere, `pip
install scipy-openblas32` gives an OpenBLAS the makefile finds (it falls
back to the system liblapack/libblas, ~7x slower); `make DNN=0` builds
without it (then a params file whose blocks list the DNN bound is an error). Rebuild after installing or removing
the OpenBLAS wheel. Its floating-point results depend on the BLAS kernels
chosen for the CPU, so node counts with the DNN bound can differ between machines
(rarely: only a bound within ~1e-6 of the cutoff decides differently).
`make dnncheck` validates the bound itself; `python3 tests/brute_force.py
--params tests/params/dnn.par` checks it inside the search.

The DNN settings, as `[settings]` keys of the params file (the table above
has every one with its default; each has its experiment report; the values
here were the opt-in ones before Nov 8): `dnn.gamma1 = 1.0 dnn.gamma = 1.0`
the Peaceman-Rachford step and `dnn.cheb = 4` the filter degree
(experiments/eigensolver: 1.5x less DNN CPU on nug30); `dnn.tight_lam = 2`
with `dnn.cheb = 3` (degree-4 strength at 85% of the cost);
`dnn.gap_ratio = 0.65` the gap-ratio give-up rule
(experiments/wil50_feasibility/tuning); `dnn.ext = 20` keeps the DNN bound
up to 20 levels below a last-level miss instead of handing its subtree to
QPB alone, and `dnn.gu_zone = 0.003` makes a give-up within 0.3% of the
cutoff wait 100 iterations for confirmation (both from J.-P. Goux's nug30
solver; experiments/wil50_feasibility/tuning/goux). `cut.zone = 0.002` adds
a cut phase after a DNN miss that ends within that fraction of the cutoff:
one CP-ADMM solve with regional triangle cuts (latest/dnncut.h) projected in
its Y-step, `cut.k` (1000) of them separated on the node's own iterate
first and `cut.cp = k:K` (`100:1000`) K more every k iterations, up to
`cut.cp_iters` iterations (0: `cut.rounds` x `cut.iters` + `cut.freeze`,
names kept from the earlier form); `cut.grid = R:C` the grid whose row and
column prefixes are the regions (wil50 `5:10`; nug30 `5:6` with
`cut.side = 1`, the second matrix). Every value stays certified
(experiments/wil50_feasibility/stronger_bounds, roadmap/admm/cpadmm).
`cut.hyper = K:S[:T]` (unset: off; tried at `300:6` and up to `10000:6:5000`)
adds up to K more rows at each separation, on 4 to S members of a region: with
z the members' 0/1 memberships in the region, signs b = +-1 and an integer k,
`(b.z - k)(b.z - k - 1) >= 0`. The triangles are the three-member rows. The
rows are found by T greedy searches a region from random starts (40 when T is
not given): on tai50b's root the gain doubles from T = 40 to T = 5000 at no
measurable cost, and K has to grow with T. With
`pool.on` a child inherits these rows and keeps one whose member it fixes
(experiments/tai80b_ideas/coarsecuts, Dec 20, 2026). The setting governs
separation only: a block that leaves it unset adds no such rows, and still
prices and hands on those already in the pool, as it does the triangles.
`cut.swap = K` (0: off) adds the K most violated interchange rows at each
separation of a node below the root: for an assignment r:a of the node and a
free cell (s,b), "with b at s, exchanging the two must not lower the cost".
These are optimality cuts, true at every global optimum and not at every
permutation. A fathom stays valid; a bound the traces report with
`cut.swap` on is NOT the node's minimum, so keep it out of runs whose
bounds are analysed as node minima. The DNN trace marks a first solve that
priced inherited rows with `kept_swap N` and a phase with `swap A/N`; the
node trace has no mark, and a child's inherited bound carries none either.
A block with `cut.swap = 0` drops the interchange rows of the pool it
inherits (unlike the count rows). `cut.swap_eff` (0.01) is the least
violation, as a share of the row's norm, that adds a row
(experiments/tai80b_ideas/swapcuts, Dec 20, 2026). Two limits, neither
tried: the rows' coefficients are plain double sums, exact for integer data
(every QAPLIB instance here) and not rounded down for any other; and with
the reduced-cost keys a completion cheaper than the node's bound, possible
only with these rows, is discarded as inconsistent, which loses that
incumbent and the node's child screening but no optimum. Unset, neither
setting enters the settings hash, so state files written before them resume. The
earlier form, rounds of solves with a Polyak step on the cut multipliers
(`cut.delta`, `cut.k5`, `cut.k7`, `cut.kbox`, `cut.pgate`, `cut.nocap`,
`cut.damp1`, `cut.equip`, `cut.sub7`), was removed on Dec 3, 2026: every
recipe ran the CP form. On nug30 the cut phase (in the rounds form) cost
more than it saved (+34% CPU on the laptop, +42% on the cloud), so the
record setting leaves it off.

**Two-level reduced costs.** At the end of a CP-ADMM phase that leaves the
node open, the solver can use both the outer and inner Gilmore–Lawler
reduced costs from a single certified iterate. Set either budget in
`[settings]` or override it in a named `[dnn]` section. Both default to
zero. They count search visits, independent of processor speed.

- `cut.rc_max_free` applies to the parent, child, frozen and live RC
  searches. Its default of 60 preserves the previous size limit. Set it
  to 0 to disable all four, or up to 80 to allow larger reduced problems.
  With a cap of 70 on tai80b, for example, the first eligible nodes have
  ten fixed assignments. The limit is inclusive and a named `[dnn]`
  section can override it. Raising a cap does not enable any visit budget.
- `cut.rc_auto_scale = 1` chooses fixed-point precision separately for
  each frozen, live or exit certificate. A parent and its child screens
  share the exit certificate. For the current residual matrix `M` it picks
  the largest power of two `S` from 256 through 2^22 such that every
  `floor(S M[i,j])` fits within ±10^12. If none fits, that check provides
  no proof. The upper limit protects signed 64-bit search budgets.
  The default of zero keeps the historical scale of 256. This switch
  enables no searches on its own.
- `cut.rc_probe_max` sets an additional ceiling for live CP checks only.
  The effective live limit is the smaller of the two settings. To allow
  RC everywhere in a tai80b recipe with positive budgets, set both to 80.
  A cold root can use only the parent and child searches. Frozen and
  live checks also need a warm start with inherited cuts.
- `cut.rc_nodes` sets the total budget for improving this node's lower
  bound. Only completed stages can raise it. A stage that proves an
  exact minimum also supplies a permutation. The solver checks its
  cost on the full instance before updating the incumbent.
- `cut.rc_split = 1` changes only the exit parent search. Give the
  ordinary stages one fifth of `cut.rc_nodes` (rounded down). If they
  leave the node open, keep each completed bound and spend the remaining
  visits directly on the final target. Price rows and columns and break
  tied B-side domains by remaining flow. When off-diagonal data are
  nonnegative, check the true fixed and fixed-to-free objective as a
  second necessary condition. The two bounds are tested independently.
  A zero parent budget still disables parent search.
- `cut.rc_child_nodes` sets a separate budget for each child on the
  chosen branching line. Forcing one assignment turns its pair costs
  into linear costs for a smaller assignment problem. A child stays
  open if its search runs out of visits without a proof.
- `cut.rc_child_two_sided = 1` uses the retry search on the first
  pass. It keeps the forced assignment LAP dual prices, then prices and
  branches on both rows and columns. It spends only the ordinary
  `cut.rc_child_nodes` budget. The default is 0. This leaves parent and
  during-CP searches unchanged. A separately enabled retry starts the
  same search from scratch, so give it more visits than the first pass.
  See the [warm sko49 comparison](experiments/triangle_slack/frontier_review/grid/).
- `cut.rc_child_retry = 500000` gives each interrupted child up to
  500,000 additional visits in a fresh search. First finish screening
  the entire selected line. Keep all completed results. Retry all
  limited children together if there were no invalid results and both
  limits below allow it. The retry reuses the dual prices from its forced
  assignment LAP, then prices and branches on both sides. A failed retry
  leaves that child open. Zero (default) or a zero first-pass budget
  disables retries. This setting works independently of `cut.rc_split`.
- `cut.rc_child_retry_pct` sets the maximum percentage of first searches
  that can hit the visit limit, measured against the **full line**.
  With `m` free assignments before branching, the solver allows up to
  `floor(m * pct / 100)` interruptions, even when another bound has
  already removed children. The default is 25. Set 0 to disable retries
  or 100 to remove the percentage restriction.
- `cut.rc_child_retry_cap` adds an absolute ceiling (default 10). Set
  it to 0 to keep only the percentage test. For example, at 57 free
  assignments with the absolute ceiling removed, 25% admits 14 limited
  children, 35% admits 19 and 36% admits 20. If either ceiling is
  exceeded the entire retry pass is skipped. Neither limit turns on
  retries by itself. See the [Taillard threshold study](experiments/triangle_slack/selective/threshold/).
- `cut.rc_child_witness = 1` lets a completed child screen supply a new
  incumbent. This requires a positive `cut.rc_child_nodes` budget and
  works with or without parent search. The default is zero. The solver
  restores the full permutation, checks the forced pair and recomputes
  the objective on the original instance. Only a verified exact minimum
  allows the solver to omit that child and use its permutation. Siblings
  use the same incoming cutoff. After screening, the best checked
  permutation can tighten the incumbent. The parent's lower bound stays
  unchanged. A failed check keeps the child open.

  A node whose last child disappears this way still records a branch
  (`B`) with zero children. A guide hit follows the usual checkpoint
  path. Adding this policy key changes the settings hash even at zero.
  For checkpoints predating it, reproduce the original settings and
  review the mismatch before resuming with `--allow-settings-change`.

Both experimental policies default to off. A four-way comparison
holds `cut.rc_nodes = 5000000` and `cut.rc_child_nodes = 20000` fixed,
toggling `cut.rc_split` between 0 and 1 and `cut.rc_child_retry`
between 0 and 500000. See the [matched trials](experiments/triangle_slack/selective/).
Neither changes the frozen or live probes.

**One RC proof before CP.** Set `cut.rc_frozen_nodes = 100000` in
`[settings]` or a named `[dnn]` section to test the final integer target
once at the end of a warm child's first frozen-pool solve. The default
is zero. The check runs only when ordinary certification leaves the node
open, after lazy exit checks and before any DNN retry or cut phase. It
requires inherited Y and Z (`dnn.warm = 1` and `dnn.warm_y` positive),
retained cuts (`pool.on = 1`), no DNN time limit and an integral objective.
It is independent of `cut.zone`, `cut.warmy` and the CP probe size limit.

The check certifies the current R-step multiplier with the inherited cut
weights and exact assignment solves. Only a complete proof that every
completion exceeds the cutoff can change the result. This records a DNN
fathom (`D`) and skips CP. A budget miss or unusable certificate leaves
the normal bound and warm state intact. See the
[validation experiments](experiments/admm_loop/early_rc/validation/).

**Early RC proofs during CP.** Set `cut.rc_probe_nodes = 100000` for a
trial with at most 100,000 search visits at each of iterations 10 and
50. The default is zero. This independent option requires surviving
inherited cuts, `cut.warmy = 1`, no DNN time limit, and at most
`cut.rc_probe_max` free assignments (default 30). A probe runs only at
a regular check before the iteration limit, after normal stops, and
skips a check that rolled back an extrapolation. It uses a fresh
certificate even when the frozen bound still dominates. The original
schedule accepts only proofs that every completion exceeds the cutoff.
See the [paired tests](experiments/admm_loop/early_rc/).

**Later checks and exact solutions.** Set `cut.rc_probe_late = 1` to move
the checks to steps 100, 250, 500, 750 and 1,000. This still requires a
positive `cut.rc_probe_nodes` and respects `cut.rc_probe_max`. An ordinary
exit at a scheduled step takes priority. The probe tests the final integer
target directly. If a completed search finds a lower optimum, the solver
restores the full permutation, checks its objective against the original
matrices and installs it before closing the node. A budget miss leaves CP
running with the same warm state. Partial minima are discarded.

New RC keys enter the settings hash even at their defaults of zero.
Check the effective policies when resuming an older checkpoint before
using `--allow-settings-change`. The independent frozen and post-CP checks
keep their existing limits. For instance, a local trial on tai60b can add
these three lines to the `[settings]` section of `tai60b_frozen.par`.

```ini
cut.rc_probe_nodes = 200000
cut.rc_probe_max = 60
cut.rc_probe_late = 1
```

**Adaptive admission for late probes.** These three optional keys work
independently. A zero disables the corresponding test. For the
[paired trials](experiments/triangle_slack/probe_budget/next/), keep
the late schedule above, set `cut.rc_probe_nodes = 2000000` and add

```ini
cut.rc_probe_cp_gap = 0.00125
cut.rc_probe_gl_gap = 0.001
cut.rc_probe_record = 1
```

For either bound `b`, the relative shortfall is
`(cutoff - b) / max(1, abs(cutoff))` at the CP entry cutoff. Equality
passes a gap test. First check the running certified CP best. If its
shortfall exceeds 0.125%, skip the entire probe. Otherwise compute a
fresh GL certificate. Skip packing and search if the GL shortfall
exceeds 0.1% or the value fails to beat every earlier finite fresh
GL value observed in this CP solve. The first finite value sets
the record, even when too wide to search. A skipped start contributes
no GL observation. Each later eligible step gets another chance.
An admitted walk gets the full visit limit. Only a completed proof
can change the search result. A skip can delay a useful proof.

**Compact RC storage.** Independently, `cut.rc_compact = 1` streams
the integer residual into the reduction at frozen, live and exit
checks. It keeps the constant row and a scratch row, then stores
the nonnegative pair costs as unsigned 32-bit integers whenever
possible. A sum above `UINT32_MAX` widens the entire table to 64 bits
before storing the sum. Both tables coexist during conversion.
Precision, visit limits and proof rules are unchanged. The default
is the original dense certificate. See the [packing measurements](experiments/triangle_slack/frontier_review/packing/production/).

Set `QAP_RC_TRACE` to a file path to append one record per attempted node.
`ready 1` means an exit certificate was available. Compare `base`
with `bound` for the node, and `excluded` with `children` for its
chosen line. `parent_nodes` and `child_nodes` count visits, including
unfinished searches. `updated 1` marks a new incumbent from parent
search. `cpu` includes
recertification at exit, the node search and any child screening.

On a usable exit certificate, `scale` gives the integer ticks per objective
unit. `gl_loss` is the difference between the floating GL value and the
packed GL value divided by that scale. It excludes the separate reserve
in the constant term. The frozen check reports `frozen_scale` and
`frozen_gl_loss`. Live checks append their iteration, e.g. `scale100`
and `gl_loss100`. These diagnostics never increase the bound.

When children were screened, `child_solved` counts verified minima below
the incoming target, `child_limited` counts unfinished searches and
`child_invalid` counts unusable tests. If any minimum was verified,
`child_best`, `child_fix` and `child_perm` give the best value, the
forced pair and the full permutation in zero-based original indices.
The trace records these even with adoption disabled. `child_updated 1`
marks an incumbent improvement from the screen. `excluded` counts all
children omitted, including solved ones only when adoption is enabled.
The DNN trace precedes screening. The node trace shows the final cutoff.

`parent_split 1` identifies a parent walk with the split policy.
When retrying is enabled, `retry_count` records how many children were
retried. `retry_excluded`, `retry_solved`, `retry_limited` and
`retry_invalid` partition that count. A verified minimum counts as
solved whether or not adoption is enabled. `child_solved`,
`child_limited` and `child_invalid` are final child outcomes.
`retry_visits`, `retry_leaves` and `retry_cpu` are already included in
`child_nodes`, `child_leaves` and `cpu`, respectively.

For an attempted frozen check, `frozen_it` is the exit iteration,
`frozen_ready` indicates a usable reduction, `frozen_best` is the
original frozen result and `frozen_gl` is the fresh scalar certificate.
`frozen_visits` counts visits, `frozen_hit` marks a proof, and
`frozen_cpu` is already included in the first DNN solve. On a frozen
hit the CP handover fields `ready` and `cpu` are both zero.

The first solve in `QAP_DNN_TRACE` also records these frozen fields on
an attempt. Both traces include `frozen_cutoff`, the cutoff when the
test ran. Use `frozen_cutoff - frozen_best` to measure the original
gap even if a proof replaced the returned bound, a retry replaced the
solve or the incumbent later improved. Phase 1's `--trace` exports
these fields in `dnn.txt.gz`.

Both the RC trace and the cut section of the DNN trace record live probes.
`frozen` gives the incoming bound, `probe_hit` gives the closing iteration
(zero on a miss), and `probe_cpu` gives total probe CPU seconds including
failures. These seconds already count toward CP. `probe_updated 1` marks a
new incumbent from the probe. For step N, `probeN` counts visits, `readyN`
indicates a usable certificate, `glN` is the fresh assignment bound and
`bestN` the running CP best before this check. Later probes also report
`leavesN` and `cpuN`. The original `probe10` and `probe50` fields are zero
when the later schedule runs. Without exit RC, `base` and `bound` in the
RC trace bracket the cut phase if it ran, otherwise the frozen check.
On a scheduled skip, `skipN` is `cp` before certification, `gl` on
a wide fresh GL gap or `record` on a repeated or lower GL value.
Visits, leaves and `readyN` are zero. The `cp` case reports `glN -inf`.
The other two include certification in `cpuN`. Phase 1's `live.txt`
shows skips separately from attempted walks and failures. Use its
`combined_cpu_s` when there are skips. The progress CSV uses outcomes
`skip_cp`, `skip_gl` and `skip_record` and includes all observed costs.
The trace has no effect on the settings hash.

The during-CP and post-CP checks require a cut phase (`cut.zone` positive).
All RC checks leave the ordinary search in place above the relevant size
limit, without a finite cutoff or without a usable integer certificate.
Keep the same build and settings across workers and resumes. Adding
`cut.rc_child_two_sided` changes the settings hash for DNN recipes
even at its default, as did `cut.rc_child_retry_pct`,
`cut.rc_child_retry_cap`, `cut.rc_split`, `cut.rc_child_retry`,
`cut.rc_auto_scale` and `cut.rc_max_free`. Finish earlier runs with
their original solver.

The search uses one 64-bit mask per set through 64 free assignments
and a 128-bit mask above that. The compiled ceiling is 80. At size
`m`, the dense certificate and pair costs together require
`8 * ((m*m+1)^2 + m^4)` bytes per active solver, about 198 MiB at 60
and 625 MiB at 80. Allow additional memory for the search scratch
space, DNN and warm starts. See the [tai80b pilot](experiments/triangle_slack/tai80b/).
See the [Taillard comparison](experiments/triangle_slack/production/README.md)
for the derivation, recipes and measured costs.

Later switches, all used in the nug30 record setting except the last two
items (defaults in parentheses; experiment reports in
`experiments/wil50_feasibility/`):
- `dnn.beta = F`: the ADMM penalty is F·m/3 (0.3).
- `dnn.refresh = N`: a full eigendecomposition every N iterations (20).
  Goux's 0.21 and 120 together took 20% off nug30 (`tuning/goux`); on wil50
  they do not pay.
- `dnn.warm_y = 2`: a child starts from its parent's final Y, conditioned
  on its new assignment, as well as its Z (0: Z only; `warm_y/`). With it, a
  child's warm start (`dnn.warm = 1`) carries the primal too.
- One CholQR pass in the subspace step (was `DNN_CHOLQR_PASSES`, default 2;
  `roadmap/node_speed.md`). Unconditional since Nov 9.
- `ship.bits = 32`: carry the parent's ADMM state in state files, as
  above (0).
- `dnn.amx = 1`: Intel AMX bf16 kernels for the subspace products, on CPUs
  with AMX-BF16 only (`amx/`).
- The wil50 cut-phase switches `pool.on` and `cut.warmy` (`pool_search/`,
  `pipeline_ab/`). Unused on nug30.
- `dnn.beta_sched = two,f=1.6667,t=60,w=0.7` (unset): a schedule for the ADMM
  penalty. Cold calls start at 1.6667 x the base penalty and drop to the base
  at the first full eigendecomposition at or after iteration 60. Warm-started
  calls run at 0.7 x the base throughout (`speed/beta_sched/`). On wil50: 13%
  less CPU on 32 cold nodes, and on the node-10 subtree with the production
  candidate 1.14x fewer DNN iterations on 232 matched nodes, 1.25x end to end
  (`pipeline_ab/`, arm `fast`). Not yet tried in a nug30 search, whose base
  penalty is 0.21. The warm factor swept Nov 6 on 24 wil50 warm children
  (`speed/nov6_admm/`): the response is monotone from 0.85 down to 0.15, and
  `w=0.25` fathoms the same children in 43% fewer iterations than 0.7 with
  every miss higher; the key `wc=F` gives the solve of a cut phase its own
  factor (unset: `w` for both; before the Nov 6 fix, pooled children took `wc`
  too). In the search (`pipeline_ab/`, laptop, Nov 6): `w=0.25,wc=0.7` gives
  1.24x fewer DNN iterations and 1.12x less DNN CPU on the node-10 subtree's
  232 matched nodes, so the wil50 production candidate is now
  `dnn.beta_sched = two,f=1.6667,t=60,w=0.25,wc=0.7`. `w=0.25` for the cut
  rounds as well (`wlow`) lost: the rounds took 1.5-1.9x the iterations.
  The schedule's other kinds and keys (`rb`, `f2`, `force`, `freeze`,
  `nodes`) were removed on Dec 3, 2026 and are now an error.
- `dnn.cross = 2` (unset): between two regular certificates (every 10
  iterations), certify once more at the iteration where the running best is
  predicted to cross the cutoff (`speed/nov6_admm/`): fathoms come 0-9
  iterations earlier (4.2 per fathom on 24 warm children, 1.05x their CPU),
  nothing else changes. In the search: 1.035x in DNN iterations and 1.04x in
  DNN CPU (`pipeline_ab/`, Nov 6). `dnn.cross_first` was the same study's
  other probe (measured not worth it; off by default), with
  `DNN_ADMM_WARM_DAMP` and `DNN_ADMM_WARM_BETA` (a warm solve's own penalty
  schedule), both removed on Dec 3, 2026.
- R's rank term in fp32 except on certificate iterations (was
  `DNN_R32_NONCERT=1`; unconditional since Nov 9; `speed/r32_noncert/`). 4.2% less per wil50 iteration without
  AMX, 2.5% on nug30; about 1% with `dnn.amx = 1` (the `fast` arm above).
- `dnn.lazycert = 1` (unset): Rump's Cholesky test of the certificate only
  at checks that can decide something (the first, any whose polyhedral value
  could clear the cutoff, the last iteration, and the stopping check and the
  stored best at the exit); the same fathom decisions and returned lb by
  construction (`speed/nov6_core/`).
- The subspace tracker's full eigendecomposition back-transforms only the
  columns it reads (was `DNN_CORE_REFRESH_PARTIAL=1`; unconditional since
  Nov 9; bit-identical eigenvectors, about a third of the refresh saved;
  `speed/nov6_core/`).
- No symmetrisation pass after the expand and forward transforms (was
  `DNN_CORE_NOSYMV=1` with `DNN_NOSYMW=1`; unconditional since Nov 9); the
  iterate is symmetric to rounding only and the certificate evaluates the
  symmetric part exactly (`speed/nov6_core/`).
- The AMX kernel's blocking, W load hint and product order were knobs for
  microbenchmarks (`DNN_CORE_AMX_IB/KB/NT/ORDER`, `speed/nov6_core/`; every
  setting gave the same product bit for bit) until Dec 3, 2026, when they
  were fixed at the values every run used.
- Removed on Dec 3, 2026, set by no recipe: the ADMM accelerations (Anderson,
  Halpern, `dnn.momentum`), the diagonal scaling `dnn.dscale*`, `DNN_FUSE`
  and `DNN_R32` (`docs/review_dec3.md`, B3). Their names are an error with a
  note.

Which branching rules the gap thresholds actually reach matters at the DNN
depths. The gap thresholds in `nug_deep.par` send nearly every depth-3 and
depth-4 node (QPB relative gap about 0.02) to the last block, rule 2, so
changing the depth 3-4 block does nothing there. `PARAM/nug_la4.par` ignores the gap and uses rule 4 lookahead (30
candidates) on every node through depth 4, rule 6 to depth 6: on nug28 with
`-x 2:5` it changed the DNN misses by one node at depth 4 (5 to 4) and one
at depth 5 (0 to 1), DNN CPU -2%, within run-to-run variation. A miss at
depth d always has n-d children, so only the number of misses can change.
More QPB lookahead is not a lever. Branching on the DNN marginals is: rule 8
in every block (`nug_deep_xbar_all.par`) cut nug30's depth-3 misses from 85
to 59 and its CPU by 16% (above), though it lost on nug28.

### Geographic packets

Set `dnn.packet_geo = 1` in `[settings]` or a named `[dnn]` section.
It defaults to off and needs `dnn.warm = 1` and `pool.on = 1` in
`[settings]`. The branching rule still chooses the row or column.
After the cut phase and child RC screening, the solver considers the
surviving children on that line. It uses the nonnegative part of the
outgoing DNN diagonal as mass.

* On either axis, set aside a single assignment if it carries at least
  90% of the surviving mass.
* Otherwise, on a column, set aside one connected component if it
  carries at least 90%. Use the original locations, including fixed
  ones, and connect pairs at distance at most 10% of the diameter.
  This step requires symmetric, nonnegative off-diagonal distances in A.

Skip the test for zero mass, no qualifying set, fewer than two children
outside it, or a missing warm state or cut pool. Otherwise test all
outside children together in one warm DNN solve with the parent's cuts
held fixed and a 200-iteration limit. Only a certified bound above the
cutoff removes children. A miss leaves every child in its original order.
Each attempt adds a `| geo cell` or `| geo region` section to the node's
`QAP_DNN_TRACE` record. Its CPU time is included in node CPU.

### DNN strong branching (strong, sb.*)

`strong = SBNAME` on a block ("Params file format" above) turns it on at that
block's branching nodes, with the `[sb]` section's values over `[settings]`'
`sb.*` keys (Nov 22; `experiments/branching_lab/root` and
`experiments/branching_lab/port` for the measurements). It chooses the line in
place of the block's rule; everything else about the node is unchanged. Without
`strong` the search is node for node what it was. (Version 1, until Dec 6,
2026: `sb.depths = D1:D2` in `[settings]`, and `sb.all`, `sb.power`, `sb.gap`
and `sb.exp` as lists by depth.)

- **What it does at a node.** The candidates are the `sb.k` rows and the `sb.k`
  columns chosen by `sb.shortlist` (`xbar` default: marginal sum `x_ij^2`; `udb`:
  smooth exponential parent-`U` score `U_dB`; `ycov`: full-`Y` covariance energy;
  `hybrid`: interleaved `ycov` and `udb`, falling back to `ycov` when the QPB
  relative gap exceeds 28%), or every free line with `sb.all = 1`. With symmetry left only rows are candidates and a row's
  children are the columns the node would create. Every child of a candidate that
  QPB does not already drop is bounded with `sb.iters` ADMM iterations, started
  as its own first solve would be (warm from the node, under the node's cut pool
  where it hands one on), with no give-up and no cut phase; a child's bound is
  never taken below the one it inherits (QPB's for it, or the node's own DNN
  bound, which holds for every child). A child solve fails when it ends
  unfathomed below QPB's bound for the child, or with no certificate. (Not the
  1% test of a node's own solve: a child solve stops at `sb.iters`, and one that
  is only short of converged ends above QPB's bound.) With `dnn.retry = 1` a
  failed child is solved again as a node's own would be: without the pool, then
  cold, each with `sb.iters`, and the best certified bound counts. The trace
  counts the children retried and those still failed, which score as the node
  itself does. A line's score is the
  sum over its children of shortfall^P, the shortfall being the cutoff less the
  child's bound (0 when it fathoms); the node branches on the line with the
  least, ties to the larger shortlist score.
- **The exponent.** `sb.power = P`, default 1 (the plain sum; version 1's default
  was the 8th power at the root, and the root `[sb]` sections of the translated
  files say so). At a root every child is far from fathoming and a row is as bad as its worst
  children: the sum's first choice was the worst tree run at nug30 and at tho30;
  the 8th power's is the best root row run at nug30, production's at tho30, and
  at tho40 row 2 for every power from 2 to 12. Below the root many children
  fathom or nearly and their number counts: on nug30 the 8th power at depths 1
  and 2 gave 3,374 nodes where the sum gave 3,020.
- **The exponential score and Bellman characteristic root.** `sb.exp = V`:
  `V = L > 0` scores a line by the sum
  over its children of exp(L x shortfall / gap) - 1 in place of the power,
  the gap being the cutoff less the node's own bound (the most a child can fall
  short; known before any child is solved, so `sb.early` works as with a power).
  `V = auto` (or `auto:eps`, default `eps = 0.10`) solves the self-consistent
  Bellman characteristic equation `exp(-L) + sum exp(-L x (1 - shortfall / gap + eps)) = 1`
  for `L >= 0` (lower `L` wins; exact `sb.early` pruning fires as soon as the
  evaluated prefix sum plus `exp(-L*)` exceeds 1). `V = 0`, or unset: the
  power. A subtree's
  work is close to exponential in its root's shortfall, and this is that law as a
  score: at wil50's depth-2 nodes it takes column 9 where the plain sum takes
  column 49 or a row, at about half the work under row 31 by that law; at four
  such nodes (31 to 44 CPU h each under row 31 in `wil50-261126`), found and
  solved inside one run with `sb.early = 2` and `sb.reuse = 1`, the node cost
  0.56 to 0.89 of the same node under the run's recipe, by one binary on one
  machine (0.72 over the four; the firing is 18% of that, and column 9's
  children alone cost 0.59 of row 31's). Any L from 4.5 to 8 takes the cheap
  line at all 24 nodes fired at wil50 and sko42, and L up to 5 the best line at
  the six truth nodes (`experiments/line_truth` on `claude/cool-babbage-ilnogj`).
  `sb.exp = auto` removes depth tuning and gave 7,935 nodes on full `tho30`
  against 8,436 for fixed `L = 5` (`docs/strong_branching_findings.md`).
  A power's choice does not depend on the unit of the shortfall; this form's
  does, which is why the unit is the node's gap in both paths. An experiment: no
  recipe sets it.
- **Two-stage progressive screening.** `sb.screen = I:K` (`1 <= I < sb.iters`,
  `K >= 1`): when a node has at least `2 x K` candidate lines, stage 1 screens
  all candidates at `I` warm ADMM iterations per child with exact top-`K`
  `sb.early` pruning and keeps the best `K`; stage 2 continues each unfathomed
  child of those `K` lines for the remaining `sb.iters - I` iterations from its
  stage-1 ADMM state (`warm_primal = 1`; the states wait in RAM when `m <= 20`, else
  in files under `$TMPDIR`, else `/tmp`: fp32 upper triangles, about 10 MB a child at
  m = 41, or the whole fp64 matrices with `ship.bits = 64`; a killed solver leaves them,
  so the coordinator's worker gives each unit attempt a `TMPDIR` in its own directory,
  removed when the attempt ends; with `sb.early > 0` stage 1
  keeps only those of lines still in contention, and `QAP_SB_TRACE`'s
  `screen states S, peak P` counts them), skipping children already
  certified fathomed in stage 1, ordering remaining children by decreasing
  stage-1 shortfall, and taking the tighter certified bound across both stages.
  Unset: single stage.
- **Where it needs the DNN bound.** A node needs its own DNN state: a block with
  `strong` must list the DNN bound, and `dnn.warm = 1`, or the run stops at startup.
- **The gap gate.** `sb.gap = G`: only at nodes whose relative gap (incumbent -
  the node's last DNN bound) / (incumbent - root QPB bound) is at least G. The
  same quantity as a block's `gap >` condition, with the node's DNN bound in place
  of the bound it inherited, and tested after the node is bounded. For example an
  `[sb]` section with `sb.all = 1` on the root's block, one without on the depth-1
  blocks, and one with `sb.gap = 0.06` on the depth-2 blocks: every row at the
  root, the shortlist at every depth-1 node, and at the depth-2 nodes at least 6%
  of the root gap short.
- **Leaving a losing line early.** `sb.early = 1` (or 2): a line's score is a sum of
  nonnegative terms, so once its partial sum passes the best complete line's it cannot
  win, and its remaining children are not solved. Lines are taken in decreasing
  marginal score; within a line the cells already known come first, then the children
  by decreasing x_ij of the node's marginals (1) or by increasing QPB bound (2). The
  line chosen is the one every solve would choose (to the rounding of the sums). The
  trace marks a line left early with `>` before its partial score, and scores are
  then over the largest shortfall a child of the node can have, not over the largest
  found. Default 0: every child is solved, and the trace has every line's full score.
- **Using the chosen line's solves.** `sb.reuse = 1`: a child of the chosen line that
  strong branching fathomed is not created (it counts with the children eliminated
  at branching), and the others start from the bound they reached there. Both are
  certified bounds; the tree can differ where a child's higher starting bound moves
  it to another block of the params file. The children's states at `sb.iters` are
  not handed on: each child's own first solve still starts from the node's.
- **What it costs, and where it is counted.** Its CPU is the run's: in the total
  time, in the level table's time at the node's depth, and on its own in the
  RESULTS line `strong branch: N nodes, S child solves, I iterations, T s` and
  the table "Strong branching by level". State version 11 always includes
  the counters introduced in version 10. A child solve, a retry included, is
  not a node. One node costs (2 x `sb.k` x m - `sb.k`^2) x `sb.iters`
  iterations at dimension m - 1 at most (`experiments/branching_lab/budget` for
  the open instances: about 1% of a run at depth 1, more than the run at depth 3).
- **`QAP_SB_TRACE=file`** (diagnostic): a line per strong-branching node:
  `sb depth D fixes F gap G | chose LINE score S open K | N solves, R reused, Y retried, Z failed, I iterations, T CPU s, largest shortfall X | LINE:marginal:score:open ...`,
  then `| reuse N children, F fathomed` with `sb.reuse = 1`, and `| screen states S, peak P`
  when `sb.screen` screened: the stage-1 states saved for stage 2 and the most held at once.
- **`QAP_SB_PROGRESS=file`** (run): every child solve is appended to the file and a
  child already in it (the same settings hash, root bound, node, cell, `sb.iters`
  and cutoff) is not solved again, so a node whose process stopped mid-way repeats
  only what is missing. Within a process the child solves are kept in memory
  whether or not the file is set, so the estimator's dives pay for a node once. The
  coordinator does not manage this file: it helps where the file outlives the
  process (a laptop, an instance that restarts), not across a lost instance. The
  root's own pass is kept by the coordinator's root cache as before.
- **The settings hash.** The `sb.*` keys are hashed like every policy key,
  defaults included. (Until Dec 3, 2026 they were hashed only with `sb.depths`
  set, some of them only when set, so that older state files kept resuming.)
- **The marginals.** The shortlist's marginal scores are the node's own copy:
  strong branching does not change what rules 8 and 9 or the estimator's `est.xbar`
  see at a node where strong branching does not choose the line.
- `make sb` (`tests/sb_test.py`) checks the statistics, the trace, the progress
  file, `bench/parallel.py`'s totals, the gate and the strong-branching counters
  with the feature enabled, gated off and disabled.

## Correctness checks

`make test` runs both of these. Run it before measuring any change.

**Brute force** (`tests/brute_force.py`, about 10 s). This generates small
random instances (n = 2 to 8) and finds each optimum by enumerating every
permutation. It covers four families: nug-like grids, heavy ties, asymmetric
B, and a linear cost term. It runs the solver under 7 params settings
(`PARAM/default.par`, `rule1`–`rule4`, `glb`, and `tests/params/qp0.par` for
the plain QP bound), each with no upper bound, the optimum as upper bound, and
optimum + 2. Every run must report a root bound no greater than the optimum,
never report an objective below it, report only objectives some permutation
attains, and finish on the optimum. Instances come from a fixed seed. Use
`--seed N` for different ones and `--solver PATH` to test another build.

**Regression** (`bench/bench.py check`, about 15 s on the quick suite). This
reruns a suite and requires the objective, node, fathomed and enumerated
counts, Frank-Wolfe iterations and root bound to match `bench/reference/`
exactly.

- `--tolerance 0.02` allows relative differences, for example when a change
  can resolve ties differently.
- `--suite standard` checks every instance in the reference.
- `--tree DIR` checks a build in another source tree.
- When a change is *meant* to alter the search, regenerate the reference
  with `bench.py check --update` (runs the standard suite), commit
  `bench/reference/` with the change, and say why the counts moved.
- The reference was made on an x86 Xeon, and an Apple M2 Pro matches it
  exactly (checked Nov 5). Before Nov 5 the M2 did not: Meschach was
  compiled with fused multiply-adds, which ARM always has, and nug15's root
  QPB bound came out 984.79 against 986.55. The fix was to build Meschach
  with `-ffp-contract=off` (`docs/meschach_removal.md`, stage 0); since
  Nov 6 Meschach is gone and its replacements are compiled with the
  solver's flags, `-ffp-contract=off` included. Laptop node
  counts from before Nov 5 (the nug30 record's 3,844, for one) came from
  the old build and will not reproduce exactly.

The two checks catch different things. We planted two bugs: lower bounds
raised by 3, and an elimination test that was off by one. The brute-force
test failed 720 and 169 runs respectively. On QAPLIB with `--ub opt`, both
bugs *reduced* node counts, and every instance still reported `ok`. An
invalid bound looks like an improvement on real instances, so it's only the
brute-force test that can tell them apart.

## Benchmarking: comparing changes on an apples-to-apples basis

`bench/bench.py` (Python 3, standard library only) runs a suite of instances
under fixed settings, records results, and compares two recorded runs.

```sh
# 1. baseline: build and run the commit you branched from, in a separate worktree
python3 bench/bench.py run --suite quick --rev cognac --label base

# 2. candidate: build and run your working tree
python3 bench/bench.py run --suite quick --build --label mine

# 3. compare (A = baseline, B = candidate); --log records the result in bench/LOG.csv
python3 bench/bench.py compare base mine --log --note "rule 4 uses 30 FW iterations"
```

`--rev` checks out any commit or branch under `bench/.worktrees/` (gitignored),
builds it once, and reuses that binary on later runs. That way the baseline is
always built and run on the same machine as the candidate. For a commit from
before Meschach's removal (Nov 6), it builds `src/MESCHACH` first, with
`MESCHACH_CC` as the C compiler if that is set. Commits from before
the Meschach `isatty` fix (for example `master` at `16a72e8`) don't build with
modern g++. Commits before `0aa6ed8` build, but they have the bound bugs fixed
there, and their node counts include subtrees pruned wrongly. Use `0aa6ed8`
or later as a baseline. See [CONTRIBUTING.md](CONTRIBUTING.md) for when to
log results and how.

Sample comparison:

```
  instance     nodes A     nodes B     B/A      time A    time B     B/A  status
--------------------------------------------------------------------------------
     nug12         249         249   1.000    0.210337   0.20562   0.978  ok
...
geometric mean B/A over 9 instances solved in both:  nodes 1.000   solver time 0.978   (< 1 means B is better)
```

### What is held fixed, and why

1. **Same params file for every instance.** Runs default to `PARAM/default.par`.
   Many per-instance files were hand-tuned, so mixing them would compare
   tuning, not algorithms. To test a params change, point `--params` at a new
   file for the candidate run. `--params auto` reproduces the solver's own
   per-instance default and is meant for regression checks, not comparisons.
2. **Upper bound is set to the known optimum** (`--ub opt`, the default). This
   takes the heuristic's luck in finding good incumbents early out of the
   measurement, so node counts measure the bound plus branching only. This is
   the usual convention when comparing QAP branch-and-bound codes. Use
   `--ub none` to measure the full solve, including incumbent finding.
3. **Nodes are the primary metric.** Node counts are deterministic and don't
   depend on the machine, so you can compare them across machines and days.
   The harness warns if repeats disagree.
4. **Time is secondary and only valid on the same machine.** By default
   `compare` uses solver CPU time (`--time wall` for wall time). Run both sides
   on the same, otherwise idle machine and with the same build flags. Use
   `--repeats 3` to take the median wall time. `compare` warns when hostname,
   CPU, params, params-file contents or upper-bound mode differ between the two
   runs. The solver runs with one BLAS thread (`OPENBLAS_NUM_THREADS`,
   `OMP_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS` set to 1 unless already set):
   until Nov 5 an idle OpenBLAS pool added about 0.36 s of CPU to every run,
   so CPU times of sub-second instances in older results are inflated by that.
5. **Correctness is checked.** Each instance's status is `ok`, `timeout`,
   `error(...)`, or `wrong(...)`. `wrong(below-opt)` means a solution better
   than the known optimum was reported, and `wrong(not-opt)` (with `--ub none`)
   means the search finished without finding the optimum. The command exits
   nonzero on `wrong` or `error`. Ratios only include instances that are `ok`
   in both runs.
6. **Summary uses geometric means** of per-instance B/A ratios, so a 2x
   improvement on a small instance counts as much as one on a large instance.

### Suites

Suites are plain text files in `bench/suites/`, one instance name per line,
with `#` for comments. Times are CPU seconds with `PARAM/default.par` and
`--ub opt` on a 2.3 GHz Xeon.

| Suite | Use | Approx. total time |
|---|---|---|
| `quick` | smoke test after every change | ~15 s |
| `standard` | the run that goes in `bench/LOG.csv` (see CONTRIBUTING.md) | ~3 min |
| `large` | before merging branching, lookahead or bound-strategy changes | ~34 min |

Lookahead (rules 3 and 4 at the top levels) takes about 75% of the time on
`standard` but much less at larger sizes: 50% on nug20, 36% on nug21, and
14–19% on esc16a and chr15a. A speedup that only touches lookahead therefore
looks bigger on `standard` than it is. `large` sets its own 30-minute
per-instance timeout (`#! timeout 1800` in the suite file).

You can also pass instances directly: `bench.py run --instances nug12 had14`.

### What gets recorded

Each run writes `bench/results/<label>/`:

- `results.csv`: one row per instance (status, optimum, objective, nodes /
  fathomed / enumerated, root bound, FW iterations, solver time, median and
  min wall time, params file).
- `meta.json`: git commit and dirty flag, binary hash, params file hashes,
  hostname, CPU, compiler, settings, timestamps, and `--notes`.
- `logs/<instance>.log`: full solver output, starting with the exact command.

`bench/results/` is gitignored because timings only mean something on the
machine that produced them. To share a baseline, `git add -f` its folder.

`compare --log` appends one summary row to `bench/LOG.csv`, which *is*
committed. The row records the date, author, suite and settings, both commits,
how many instances were solved, geometric-mean node and time ratios, the
worst node ratio, any wrong or errored instances, the machine, and your note.
`--log` refuses to write a row when either run had uncommitted changes, or
when the runs differ in params, upper bound, instance list or machine. Pass
`--force-log` to record such a row anyway, and the warnings are saved with it.
