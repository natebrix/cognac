# nug30 laptop record attempts

We time a complete proof on the M2 Pro with eight workers, tracing enabled and the optimum
supplied (`--ub 6124`). The record is the fastest wall time. Use `run.sh ARM[@JOBS] ...` for
recipes under `par/`. Repeating a label adds a suffix. Each `runs/*/env.txt` records the
revision and host load.

## Dec 12, 2026 · 48.29 seconds with the optimized cut projection

The [fastest proof](runs/r5_project-2/log.txt) used depth-two ordering, selective
residual norms and the optimized cut projection. In the [four-run Mac comparison](next/),
mean cut-phase CPU time fell from 93.06 to 86.80 seconds (6.73%) and mean wall time
from 49.19 to 48.43 seconds (1.55%). All four proofs visited the same 578 nodes.
The production solver includes both ADMM optimizations. Depth-two ordering remains
an experiment, available in the [R5 driver](next/run.py) as part of `project`.

## Dec 12, 2026 · 48.91 seconds with depth-two ordering and selective residual norms

The [eight-run comparison](next/) at `349ed2ee` used [r4_rc20k.par](par/r4_rc20k.par)
throughout. The [fastest proof](runs/r5_both-2/log.txt) took **48.91 seconds**, with
49.25 seconds on the other combined run. Mean wall time fell from 52.87 seconds to
49.08 seconds (7.2%). Computing residual norms only when needed cut CPU time by
2.7–2.8% under either sibling order.
Use the [R5 driver](next/run.py) to reproduce the ordering experiment.

## Dec 12, 2026 · 52.13 seconds with reduced-cost screening

[The four runs](runs/) were made at `23815a11` with no local solver edits and archived in
`6bab354b`. To repeat them in the same order, run from the repository root

```sh
caffeinate -i experiments/nug30_record/run.sh r4_cheb2 r4_rc20k r4_rc20k r4_cheb2
```

| Run | Nodes | DNN CPU s | Cut CPU s | Total CPU s | Wall s |
|---|---:|---:|---:|---:|---:|
| [r4_cheb2-5](runs/r4_cheb2-5/log.txt) | 954 | 313.08 | 92.29 | 412.86 | 57.00 |
| [r4_rc20k-3](runs/r4_rc20k-3/log.txt) | 579 | 263.04 | 93.76 | 368.33 | **52.13** |
| [r4_rc20k-4](runs/r4_rc20k-4/log.txt) | 579 | 263.19 | 93.60 | 368.31 | 52.31 |
| [r4_cheb2-6](runs/r4_cheb2-6/log.txt) | 954 | 311.85 | 91.72 | 410.95 | 57.43 |

Relative to the two same-session controls, mean wall time fell **8.7%** (57.215 to
52.220 seconds) and mean CPU time fell **10.6%** (411.905 to 368.320 seconds). The best
time beat the previous 58.97-second record by 6.84 seconds. The controls also beat that
record, so the paired comparison is the useful estimate of the effect of screening.

[The new recipe](par/r4_rc20k.par) changes only `cut.rc_child_nodes` from
[the control](par/r4_cheb2.par). The limit is 20,000 visits per child on the selected line
after CP, overridden to zero in `dnn-d1`. Depth zero uses QPB only. The separate parent
search stays off. Each run finished at 6124 with zero open nodes and passed
[`tree_check.py`](../../tools/tree_check.py). Matching the histories in `nodes.txt` gives
the same 36 branching nodes and lines and the same 13 cut fathoms in all four runs.

| Child depth | Control nodes | RC nodes | Leaves skipped | Mean CPU s on those leaves in the controls |
|---|---:|---:|---:|---:|
| 3 | 532 | 297 | 235 | 33.50 |
| 4 | 135 | 41 | 94 | 11.39 |
| 5 | 52 | 6 | 46 | 5.05 |
| Total | 719 | 344 | 375 | 49.94 |

Every skipped node was a DNN leaf and 370 took at most 20 iterations. The net saving
was 43.585 CPU seconds. The difference from 49.94 includes screening and all timing and
numerical changes on the shared nodes. The first DNN solves went from 25,800 iterations
to 21,824, while the 48 CP phases went from 5,776 to 5,775 iterations. These are Mac
counts. A four-worker Linux replay had 573 nodes with screening.

## Dec 9–10 on the laptop: four-round sweep breaks 60 s — new record, 58.97 s [m]

Four rounds of `experiments/nug30_record/run.sh` on the M2 Pro (8 jobs, `UB = 6124`, traces on, params v2, commits
`49ef4f34` through `743cff91`) cut the Nov 23 record (`g5e_r11x2_gu83_rt`: **82.8–82.9 s wall, 586 CPU s**) by
**28.9% in wall time** and **29.6% in CPU** down to **58.97 s wall / 412.8 s CPU** (`par/r4_cheb2.par`, run
`runs/r4_cheb2-2/`):

| round / run | key change (cumulative from previous winner) | nodes | DNN s | cut s | CPU s | wall s |
|---|---|---:|---:|---:|---:|---:|
| baseline `g5e_r11x2_gu83_rt-4` | Nov 23 record rerun on current solver | 856 | 366.5 | 213.2 | 586.2 | 82.92 |
| R1 `combo_r11` | `dnn.cross_first = 5`, `cut.cp_extrap = 100:1:30:2`, `cut.cp_wc_gap = 19`, d1 `cut.cp_iters = 400`, `cut.cp_sweeps = 2:1`, `cut.cp_lazycert = 1` | 828 | 322.9 | 160.4 | 489.6 | 68.56 |
| R1 `r12` / `combo_r12` | Rule 12 vs Rule 11 (5×6 grid prefers Rule 11, root `r23`) | 972 / 890 | 408.8 / 366.2 | 224.2 / 192.4 | 639.6 / 564.6 | 92.54 / 79.17 |
| R2 `r2_all_300` | `dnn.cross_first = 7`, d1 `cut.cp_iters = 300`, `wc = 2.0`, `cut.cp_sweeps = 3:1` | 954 | 338.7 | 127.3 | 473.0 | 65.14 |
| R2 `r2_all_250` | same with d1 `cut.cp_iters = 250` (lower CPU, 926 nodes) | 926 | 332.6 | 121.0 | 460.5 | 65.44 |
| R3 `r3_sep50` | `dnn.giveup_warm = 100`, `dnn.cross_first = 8`, d1 `cut.cp = 50:1000`, `cut.cp_iters = 200`, `wc = 2.4` | 898 | 324.9 | 106.3 | 437.8 | 61.28 |
| R3 `r3_turbo` | same + d1 `cut.cp_iters = 150`, d2+ `cut.cp_iters = 250` (9 jobs: 61.46 s, hits E-cores) | 954 | 329.3 | 97.0 | 433.3 | 61.08 |
| **R4 `r4_cheb2-2`** | **`r3_turbo` + `dnn.cheb = 2`, `dnn.tight_lam = 1`, `dnn.refresh = 200`** | **954** | **313.2** | **92.2** | **412.8** | **58.97** |
| R4 `r4_cheb1-2` | `r3_turbo` + `dnn.cheb = 1`, `dnn.tight_lam = 1` | 1,008 | 331.7 | 95.8 | 435.3 | 59.60 |
| R4 `r4_d1gap-2` / `r4_sub60-2` | `dnn.gap_ratio = 0.01` on d1 (exited at iter 60 outside `cut.zone = 0.03`, skipping all d1 cut pools) | 1,674 / 1,757 | 1,159.6 / 1,101.6 | 110.8 / 107.5 | 1,281.4 / 1,221.0 | 171.94 / 162.80 |

Every completed arm proved optimality (`6124`) with zero open nodes. Three mechanisms drove the **−24 s** drop:
1. **Depth-1 cut-phase acceleration (`136.7 s → 26.0 s`, 5.3× faster):** on `nug30`, depth-1 cut phases exist only to seed
   depth-2 cut pools (0 of 9 fathom under `r4_cheb2`). Tightening `cut.cp = 50:1000`, `cut.cp_iters = 150`, `wc = 2.4`,
   `cut.cp_sweeps = 3:1`, `cut.cp_extrap = 100:1:30:2`, and `cut.cp_lazycert = 1` cut total cut-phase CPU from
   **213.2 s → 92.2 s (-56.8%)** while keeping depth-2+ trees small.
2. **Cheaper leaf first solves (`dnn.cross_first = 8`):** 73% of `nug30` leaves fathom within 20 iterations, so testing
   the primal/dual crossing at iter 8 catches easy fathoms early (note: this is `nug30`-specific; `cross_first = 5` was
   +59% worse on `tho40`).
3. **Subspace kernel speedup (`dnn.cheb = 2, dnn.tight_lam = 1, dnn.refresh = 200`):** cut DNN `ms/iter` by **-7.5%**
   on the exact same 954-node tree (`r4_cheb2-2` vs `r3_turbo`: 412.8 vs 433.3 CPU s, **-4.7% CPU / -2.1 s wall**),
   breaking the 60-second barrier at **58.97 s** (and now being tested at n = 50 in `infra/phase1/specs/tai50b-modern.spec`).

## Nov 23: the record recipe under rules 10 and 11 (candidates; not yet run on the laptop)

Rules 10 and 11 (RUNNING.md; cognac 7db305d9) are rules 4 and 9 with a size score on the children's QPB bounds.
`g5e` with rule 9 replaced, each the whole search as `run.sh` runs it (from 6124, traces on), but on a cloud
container with 4 jobs, so only the ratios mean anything for the laptop [m, `experiments/branching_lab/ucheap/record`
on `claude/cool-babbage-ilnogj`]:

| arm | change from g5e | root row | nodes | CPU s | wall s (4 jobs) |
|---|---|---|---|---|---|
| `g5e` | none | r0 | 1,302 | 1,385 | 353 |
| `g5e_r11` | rule 11 for rule 9, `branch.la_exp = 32` | r23 | 993 | 1,166 | 300 |
| `g5e_r10` | rule 10 with every line for rule 9 | r23 | 965 | 1,227 | 311 |
| **`g5e_r11x2`** | rule 11, `branch.xbar_lines = 2` | r23 | **909** | **1,066** | **271** |
| (3, 4, 8 lines a side) | | r23 | 991, 1,019, 1,047 | 1,160, 1,199, 1,250 | 296, 304, 317 |
| (`branch.la_exp` 16, 64 at 2 lines) | | r23 | 979, 1,041 | 1,192, 1,245 | 302, 316 |
| `g5e_r11x2_gu83` | and `cut.giveup = 100:8,300:3` | r23 | 828 | 1,032 | 261 |

- `g5e` reproduces the record's tree there (1,302 nodes), so the comparison is with the record itself.
- `g5e_r11x2` takes 23% off the CPU and the wall time; at that ratio the laptop's 103 s becomes about 80 s [e].
  Most of it is depth 3: 692 nodes and 484 CPU s under `g5e`, 504 and 288 under `g5e_r11x2`, the level the
  conclusion below names.
- The neighbours of `g5e_r11x2` (other widths, other exponents) are 9 to 17% slower, so part of its lead is the
  luck of one tree: expect 0.77 to 0.85 of the record's time, not exactly 0.77 [e].
- `g5e_r11x2_gu83` is 3% less CPU again; on Nov 19 the same stop rule lost 1% on `g5e`. Run both.

To try for the record on the laptop (8 jobs, about 5 minutes for the three):

```
git pull
caffeinate -i experiments/nug30_record/run.sh g5e g5e_r11x2 g5e_r11x2_gu83
```

`g5e` first gives the evening's baseline (101.5 to 103 s). Each line printed ends with the wall time; every run
must end at 6124 with no open node (the script says so if not). A run from 6126, the optimum found rather than
given: `--ub 6126` in `run.sh`, not tried here.

## Nov 23 on the laptop: rule 11 blows up on one failed pooled solve; the same arms with `dnn.retry = 1` [m]

The laptop (M2 Pro, 8 jobs, commit 1458dd02), `runs/`:

| run | nodes | CPU s | wall s | load at the start |
|---|---|---|---|---|
| `g5e-3` | 1,302 | 724 | **104.6** | 2.4 |
| `g5e-4` | 1,302 | 751 | 116.0 | 2.1 (5.9 over 15 min) |
| `g5e_r10` | 965 | 659 | **101.4** | 19.4 (a rule-11 run still stopping) |
| `g5e_r11`, `g5e_r11-2`, `g5e_r11x2` | 1,292, 10,635, 15,299 when stopped | 1,362, 12,746, 17,788 | | |

- **`g5e` and `g5e_r10` give the cloud container's trees node for node** (1,302 and 965). `g5e_r10` is 0.91 of `g5e`'s
  CPU on the laptop (0.89 on the container) and 3% faster in wall time.
- **Every rule-11 run on the laptop failed at the same node.** Laptop and container trees agree at 905 of the
  container's 909 nodes and differ at one, depth-2 node `23:8,4:4`: its first solve under the pool its parent
  `23:8` handed down certified 6,122.48 on the container, fathomed (cutoff 6,122.05), and **-9,023.44** on the
  laptop (`runs/g5e_r11x2/dnn.txt`: hopeless after 110 iterations, 683 cuts kept). The node branched and its
  subtree inherited the failed state: 4,630 first solves with a negative bound, every one `warm 1 pool 1`, and
  32,005 nodes left to QPB. It is the failed pooled solve of sko42-261120 (`experiments/estimates/sko42/zone_nov19`,
  "Failed pooled solves"); the two machines' arithmetic put one borderline solve on either side of it.
- **`g5e` has no `dnn.retry`** (the record's recipe predates it); `sko42.par`, `sko49.par` and tho40c have
  `dnn.retry = 1`, which solves such a node again without the pool, then cold. Rule 11's lines are not the fault:
  they lead the tree past a node whose pooled solve is near the edge.
- **`g5e_r11x2_rt.par` and `g5e_r11x2_gu83_rt.par`** are the two candidates with `dnn.retry = 1`. On the cloud
  container `g5e_r11x2_rt` gives `g5e_r11x2`'s tree node for node (909 nodes, the same decision at every one, no
  retry fired), 1,095 CPU s and 279 s wall at 4 jobs (1,066 and 271 before): the retry costs nothing where no
  solve fails.

To try for the record again on the laptop:

```
git pull --no-rebase
caffeinate -i experiments/nug30_record/run.sh g5e g5e_r11x2_rt g5e_r11x2_gu83_rt
```

## Nov 23 on the laptop, with the retry: a new record, 82.8 s [m]

Two rounds of `run.sh g5e g5e_r11x2_rt g5e_r11x2_gu83_rt` (8 jobs, commit 272c9451). In the first, solvers left
over from the stopped rule-11 runs were still running (load 23 to 25 at the rule-11 arms' starts), so only the
second round counts:

| run | nodes | CPU s | wall s | load at the start |
|---|---|---|---|---|
| `g5e-6` | 1,302 | 721 | 106.4 | 2.6 |
| `g5e_r11x2_rt-2` | 937 | 588 | 83.0 | 7.7 |
| **`g5e_r11x2_gu83_rt-2`** | **856** | **587** | **82.8** | 9.8 |
| (first round: `g5e-5`, `g5e_r11x2_rt`, `g5e_r11x2_gu83_rt`) | 1,302, 937, 856 | 845, 651, 656 | 144.1, 98.2, 99.3 | 4.9, 23.5, 24.8 |

- **82.8 s, against the record's 103 s (0.80)**, and 0.78 of the same round's `g5e`. Both rule-11 arms end at 6124
  with no open node; the two rounds give the same trees.
- **The retry rescues the node that broke rule 11 here**: at `23:8,4:4` the pooled first solve still certifies
  -9,023, the retry without the pool and then cold (`retry 3`) certifies 6,122.33 and the node fathoms, as on the
  container. A second node, `23:8,4:0`, also retries (`retry 1`: 5,965 under the pool, 6,098 without it, then its cut
  phase), which the container never needed: 937 nodes here against its 909.
- The CPU ratio to `g5e` (0.82) is close to the container's (0.77 at 4 jobs). The stop rule (`gu83`) shrinks the
  tree 9% here for the same CPU, as on Nov 19.

## Nov 19, 2026 · One change at a time against g5e [m]

The Nov 16 baseline was `g5e` ([recipe](../bound_lab/nug30_phase), [laptop notes](../bound_lab/laptop/README.md)),
1,302 nodes, 722 CPU seconds and 103 seconds wall on eight M2 Pro workers with incumbent 6124.
Each Nov 19 arm changed one setting in `par/g5e.par`, checked by diff. The solver was
`70eac8d7` with no tracked changes under `latest/`.

All on one evening (18:32-19:03). Both `g5e` runs, at the start and the end, give the same tree.

| run | change from g5e | nodes | DNN iterations | CPU s | wall s |
|---|---|---|---|---|---|
| `g5e` | none (start of the round) | 1,302 | 52,019 | 716 | **101.5** |
| `g5e-2` | none (end of the round) | 1,302 | 52,018 | 716 | **102.5** |
| `g5e-j9` | 9 jobs | 1,302 | 51,996 | 743 | 102.5 |
| `g5e-j10` | 10 jobs | 1,302 | 51,999 | 753 | 100.9 |
| `b3r40` | `dnn.beta = 0.3`, `dnn.refresh = 40` (sko42's) | 1,384 | 55,160 | 747 | 106.9 |
| `gu83-2` | `cut.giveup = 100:8,300:3` | 1,163 | 50,888 | 720 | 104.8 |
| `wcg10` | `cut.cp_wc_gap = 10` | 1,302 | 51,653 | 724 | 103.5 |
| `two` | `dnn.beta_sched = two,f=1.6667,t=60,w=0.36,wc=1.44` | stopped | | | |

Every completed run ends at 6124 with no open node. Run-to-run noise is about 1% of wall time.
During the round, Santa (the security agent) used about 60% of a core and `mediaanalysisd` about 35%.

- **The record reproduces** on today's code: 101.5 and 102.5 s against 103.
- **More jobs do not help.** The 9th and 10th workers run on the efficiency cores. They add CPU and
  give back about 1 s of wall time, which is within the noise. Wall time is already about 88% of
  CPU / 8.
- **sko42's beta and refresh lose 5%.** The `g2s` gain in the bound lab came from sko42's phase
  penalty, which `g5e` already has.
- **A looser stop rule shrinks the tree 11% but costs more than it saves.** It spends 122 s in cut
  phases against 100.
- **`cut.cp_wc_gap = 10` changes almost nothing.** Few phases start within 10 of the cutoff.
- **The two-phase schedule breaks the DNN bound on nug30.** From depth 5 on, 373 first solves
  certify values near -170,000 to -180,000 (`runs/two/dnn.txt`). The values are valid but useless,
  so nothing fathoms there and the tree grows without end. It was stopped after 18 minutes at 2,331
  nodes. The same schedule, with sko42's own `w=0.25,wc=0.7` on beta 0.3, is in `sko42.par`, so it
  should be checked there.
- `runs/gu83` is void. Its solvers were killed by mistake while `two` was being stopped. `gu83-2` is
  the rerun.

## Where the CPU goes in g5e (Nov 16 run, `../bound_lab/laptop/runs_nug30/g5e/dnn.txt`)

| depth | nodes | fathomed | CPU s | of which cut phase |
|---|---|---|---|---|
| 1 | 9 | 0 | 170 | 144 |
| 2 | 225 | 199 | 202 | 54 |
| 3 | 692 | 681 | 244 | 30 |
| 4 | 297 | 294 | 78 | 9 |
| 5 | 78 | 78 | 19 | 6 |

## Nov 19 conclusions

For the cheap settings tried here, g5e is at a local optimum: no single change gains more than the
noise. A new record needs a structural change that cuts CPU, since wall time is already close to
CPU / 8. The candidates are:

- fewer or cheaper depth-3 first solves, where 692 nodes take 244 s;
- the depth-1 phases, which never fathom but whose pools carry the tree;
- the cost per DNN iteration.

When there is one to try, the next record should be run from 6126, with the optimum found rather
than given.
