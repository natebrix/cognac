# Computational results: every problem solved to optimality with the current code

Compiled Dec 5 2026 from `/home/user/cognac` (branch `claude/solver-paper`, one commit visible: 851e1122, a
shallow clone, so no commit named below could be dated or diffed from git). Read-only: nothing was run except
reading files. Paths are relative to `/home/user/cognac`. **[m]** measured, **[e]** estimated, as the sources
mark them. Derived numbers show their arithmetic. Times: the records are in UTC; Pacific is UTC - 8 h (PST)
for every date here. No AWS account number appears below (S3 bucket names would read `qap-coord-ACCT-eu-north-1`).

Contents: 1 master table; 2 per-depth statistics; 3 the 2000 figures and the 2026 figures on the same problems;
4 verification; 5 anomalies and caveats; 6 what is missing; Appendix A per-level tables copied from the run records.

---

## 1. Master table

### 1.0 Status of each problem before these solves, as the repository states it

| problem | n | best known (file) | open before? (what the repo claims, and where) | result here |
|---|---|---|---|---|
| nug30 | 30 | 6,124 (`QAPSOLN/nug30.sln`) | no: solved 2000 (thesis p. 157-162) | proved again; the optimum given as incumbent in every run |
| tho30 | 30 | 149,936 (`QAPSOLN/tho30.sln`) | no ("the 2002 grid run", `experiments/tho30_solve/README.md`, marked there "[unverified from memory]") | proved again; optimum given |
| kra30a / kra30b / kra32 | 30 / 30 / 32 | 88,900 / 91,420 / 88,700 | no (kra30a Hahn et al., kra30b MWQAP 2000: thesis p. 168) | proved again; optimum given |
| tai35b, tai40b | 35, 40 | 283,315,445 / 637,250,948 | no: "tai35b and tai40b by Gonçalves, Pessoa et al. (2015, RLT2 on GPUs) and again by Fujii et al." (`experiments/bound_lab/literature/README.md`, Q1) | proved again from optimum + 1, two routes each |
| sko42 | 42 | 15,812 (`QAPSOLN/sko42.sln`) | **no**: "Not open: Fujii et al. solved it in 2021 (15,812; 6.0e6 nodes, 5.12e5 s on 5,184 cores, about 740,000 core-hours)" (`docs/next_runs.md`, "sko42 on the laptop"; literature README Table: 6,019,419 nodes, 7.4e5 core-hours) | proved again from 15,814, four complete runs |
| tho40 | 40 | 240,516 (`QAPSOLN/tho40.sln`) | **yes**: "No proof had been published (… Fujii et al. 2021 projected 3.7e7 nodes with their rule P and did not run it)" (`docs/next_runs.md`, "tho40: solved"); "Solving tho40 would be a first as far as any reachable source shows" (literature README, Bottom line 1) | best known proved optimal (found by the search from 240,518) |
| tai50b | 50 | 458,821,517 (`QAPSOLN/tai50b.sln`) | **yes**: "Nothing published solves tho40, sko49, wil50 or tai50b"; best published lower bound 431,245,612 (literature README) | best known proved optimal (from 458,821,518), six complete solves |
| tai60b | 60 | 608,215,054 (`QAPSOLN/tai60b.sln`) | **yes**: "Open: best known 608,215,054, best published lower bound 592,829,061 (2.5%)" (`docs/next_runs.md`, "tai60b: after tai50b") | best known proved optimal (from 608,215,055) |
| wil50 | 50 | 48,816 (`QAPSOLN/wil50.sln`) | **yes** (literature README as above; `experiments/bound_lab/COMMON.md` lists "the open QAPLIB instances (tho40, wil50, sko42, sko49, tai50b)" - sko42 is listed there but is not open, see above) | best known proved optimal (from 48,818) |
| sko49 | 49 | 23,386 (`QAPSOLN/sko49.sln`) | yes (same sources) | **not solved**; see 1.9 |

Caveat on "open": the literature sweep says the current QAPLIB site (`qaplib.mgi.polymtl.ca`) was **not reachable**
from its session; its status claims rest on arXiv, an NHR project page dated April 15 2025 and searches through
November 2026, and it reports that the Fujii group "has been running tai50b" with no result published
(`experiments/bound_lab/literature/README.md`, Access and Q1). A paper must re-check QAPLIB directly.

No run found a solution better than the best known value: every proof ends on QAPLIB's value. Second optimal
solutions: see 1.10.

### 1.1 The runs of record on EC2 (the open instances), one row per complete solve

All in eu-north-1 (`runs/*/region.txt`), all through the coordinator, all traced, solver built on each machine
with scipy-openblas32. "c7a core" = AMD EPYC 9R14 (the `steps.txt` machine line; specs say c7a, m7a and r7a
"are one EPYC 9R14 core", `runs/tai50b-261202-r9/spec.txt`). CPU s and wall s are the coordinator's
(`results.txt` last line, `compare.txt`, `status.json`); CPU h = CPU s / 3,600.

| problem | run | launched - finished (Pacific) | commit (`launches.tsv`) | recipe | incumbent given -> value proved | = best known? | nodes / fathomed / enumerated | DNN-bounded nodes (DNN-fathomed) | CPU s; CPU h | machine | wall s (coordinator) | slots | cost recorded |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tai50b | `tai50b-261116` | Nov 16 2:53 pm - Nov 16 8:35 pm (22:53 - 04:35 UTC) | 749b36b2 (docs say "cognac 1e75fe3's recipe") | `infra/phase1/recipes/tai50b.par` + `tai50b.regions` | 458,821,518 -> 458,821,517 | yes | 8,216 / 8,010 / 1 | 8,173 (7,603) | 477,579.04; 132.66 | one c7a.16xlarge, Spot | 15,817.40 (4.39 h) | 64 | none; `usd_per_hour` 0.696200 |
| tai60b | `tai60b-261117` | Nov 16 9:14 pm - Nov 18 5:11 am (05:14 Nov 17 - 13:11 Nov 18 UTC) | 316361fc, relaunch at 8df95737 | `recipes/tai60b.par` + `tai60b.regions` | 608,215,055 -> 608,215,054 | yes | 331,149 / 323,657 / 1 | 326,060 (305,384) | 12,948,960.83; 3,596.93 | two m7a.16xlarge (Spot, then one on demand) | 109,253.29 (30.35 h) | 128 | none; 0.678600 per Spot instance-hour, on-demand "?" |
| tai50b | `tai50b-r9` | Nov 18 6:40 am - 12:18 pm (14:40 - 20:18 UTC) | e406a047 | `recipes/tai50b_r9.par` | 458,821,518 -> 458,821,517 | yes | 6,629 / 6,445 / 1 | 6,567 (6,085) | 419,519.84; 116.53 | one c7a.16xlarge, Spot | 15,603.67 (4.33 h) | 64 | none; 0.630900 |
| sko42 | `sko42-261120b` | Nov 20 6:40 am - 11:24 am | 4c0e166a | `experiments/estimates/sko42/sko42.par` | 15,814 -> 15,812 | yes | 128,431 / 125,140 / 1 | 128,424 (120,211) | 1,941,536.07; 539.32 | c7a.2xlarge coordinator + 2 Spot workers (c7a/m7a/r7a.16xlarge) | 16,650.32 (4 h 37 min) | 135 | none |
| tho40 | **`tho40-261122`** | Nov 22 8:40 am - Nov 23 3:47 pm (run created 12:13 pm after the root) | 30b82149 | `recipes/tho40c_sb.par` | 240,518 -> 240,516 | yes | 2,720,424 / 2,641,077 / 1 | 2,720,417 (2,494,780) | 24,460,548.59; 6,794.60 | c7a.2xlarge + 4 Spot workers | 99,262.15 (27 h 34 min) | 263 | none |
| sko42 | `sko42-261124` | Nov 23 6:33 pm - Nov 24 4:45 am (created 11:32 pm) | f801ef08 | `recipes/sko42_d2r10_sb.par` | 15,814 -> 15,812 | yes | 68,312 / 66,609 / 1 | 68,307 (63,625) | 1,176,911.67; 326.92 | c7a.2xlarge + 2 Spot workers | 18,772.90 (5 h 12 min) | 135 | none |
| wil50 | **`wil50-261126`** | Nov 26 7:05 am - Dec 1 12:26 pm (created 7:12 am) | 28177ac8; relaunched at 125ff0f7 (Nov 28 9:14 pm) and 2b81342a (Nov 30 9:52 pm) | `recipes/wil50_d2r10_g150xl2_sb.par` | 48,818 -> 48,816 | yes | 3,269,588 / 3,195,908 / 1 | 3,269,579 (3,000,003) | 108,423,880.37; 30,117.74 | c7a.2xlarge + 4 Spot workers | 450,812.74 (125 h 13 min, downtime included) | 263 | none |
| tai50b | `tai50b-261202-r9` | Dec 1 4:47 pm - 10:16 pm | b2b4c85a | `recipes/tai50b_r9.par` | 458,821,518 -> 458,821,517 | yes | 6,629 / 6,445 / 1 | 6,567 (6,085) | 374,220.30; 103.95 | c7a.2xlarge + 1 Spot worker (r7a.16xlarge per `experiments/tai50b_ab`) | 14,946.60 (4 h 09 min) | 71 | none |
| tai50b | `tai50b-261202-r12` | Dec 1 4:47 pm - 10:14 pm | b2b4c85a | `recipes/tai50b_r12.par` | same | yes | 7,135 / 6,959 / 1 | 7,064 (6,551) | 409,952.28; 113.88 | same | 14,780.18 (4 h 06 min) | 71 | none |
| sko42 | `sko42-261202-base` | Dec 2 10:48 am - 7:07 pm | 13a65628 | `recipes/sko42_d2r10_sb_early.par` | 15,814 -> 15,812 | yes | 67,641 / 65,943 / 1 | 67,627 (62,985) | 1,117,319.27; 310.37 | c7a.2xlarge + 1 c7a.16xlarge Spot worker | 22,003.71 (6 h 06 min) | 71 | none |
| sko42 | `sko42-261202-r12` | Dec 2 10:49 am - 6:35 pm | 13a65628 | `recipes/sko42_d2r10_sb_early_r12.par` (the default since) | 15,814 -> 15,812 | yes | 57,451 / 56,090 / 1 | 57,445 (53,436) | 1,003,328.92; 278.70 | same | 20,081.59 (5 h 34 min) | 71 | none |

Sources per row: `infra/phase1/runs/RUN/{results.txt, compare.txt, status.json, readout.md, launches.tsv,
recipe.sh, spec.txt}`; every `compare.txt` ends "PASS: the optimum". Arithmetic examples: 108,423,880.37 / 3,600
= 30,117.74 h = 1,254.9 CPU-days (/ 24) = 3.44 CPU-years (/ 365.25); 24,460,548.59 / 3,600 = 6,794.60 h = 283.1
CPU-days; 12,948,960.83 / 3,600 = 3,596.93 h = 149.9 CPU-days. `docs/next_runs.md` gives the same figures
rounded (6,795 "c7a CPU h (283 CPU-days)"; 3,597 "m7a core-hours, 150 CPU-days"; 133 "c7a core-hours").

Notes that belong with the table:
- **Wall time is not the whole elapsed time.** The coordinator's wall starts when the run is created, after
  `qapctl init` (the root's bound and, with strong branching, its firing, on one process). tho40-261122: launched
  16:40 UTC, created 20:13 ("the root (bound and strong branching, row 2) 3.4 h inside `qapctl init`"), finished
  23:47 next day: 31 h 07 min from launch [arithmetic], 27 h 34 min of run. sko42-261124: "the root about 5 h
  inside `qapctl init` (launched 02:33 UTC, the run created 07:32), then 5.2 h" (`docs/next_runs.md`).
  sko42-261202: the root's strong branching "ran as one process for 2 h 04 min" (`experiments/sko42_ab/README.md`).
  Whether the root's CPU is inside "Total Time" is stated for the Dec 2 A/Bs ("the root is included") and shows in
  each level-0 row (e.g. tho40-261122 level 0: 12,309.74 s; sko42-261124: 17,523.39 s).
- **Slots busy**: wil50 91.6%, tho40 93.9%, tai60b 93.0%, sko42-261120b 86.6%, sko42-261124 45.9%, sko42-261202
  71.2% / 70.0%, tai50b-261116 46.9%, tai50b-r9 41.7%, tai50b-261202 35.0% / 38.8% (`results.txt` last lines).
- **Slots are solver processes**, 7 on the coordinator's c7a.2xlarge (8 cores) and 64 per 16xlarge worker
  (`spec.txt`: "coordinator c7a.2xlarge on demand, 7 slots; workers N x (c7a.16xlarge,m7a.16xlarge,r7a.16xlarge) spot,
  64 slots each"). The worker group is a mixed-type Spot group; the actual type of each worker is in
  `runs/RUN/hosts/*/out/steps.txt` ("machine: instance_type ..."), not tabulated here.
- **Cost in dollars: not recorded for any run.** `launches.tsv` has a `usd_per_hour` column filled only for the
  three single-instance Spot launches of Nov 16-18 (0.6962, 0.6786, 0.6309) and "?" or "-" otherwise. The docs
  quote rates only: "$0.0077 a core-hour on a c7a.4xlarge, Nov 15" (`docs/next_runs.md`), "$0.63 on Spot" against
  "$2.50 to $3 an hour per c7a.16xlarge" on demand (`docs/review_nov18_runs.md`). A derived figure for
  tai50b-261116 only, not a recorded one: 0.6962 $/h x (22:53 to 04:35 = 5.70 h) = about $4.

### 1.2 nug30 (n = 30, optimum 6,124, given as the incumbent in every run: `--ub 6124`)

| run | date | commit | settings | nodes (fathomed) | DNN nodes (fathomed) | CPU s | machine | wall | workers | source |
|---|---|---|---|---|---|---|---|---|---|---|
| first solve, mixed settings | Oct 28-29 | d431c39 | `PARAM/nug_deep.par -x 2:5:1:300`, then `2:6` | 45,486,332 (38,587,819) | 5,615 (5,403) | 40,555 | 4 cores, cloud Xeon 2.8 / 2.1 GHz mixed | about 3.0 h | 4 | `experiments/nug30_solve/README.md`, `run1-4.log` |
| clean run | Oct 29 | f8107dd | `nug_deep.par -x 2:6:1:300` | 6,532,419 (5,455,913) | 5,764 (5,551) | 18,614 | cloud Xeon, mostly 2.1 GHz | about 1 h 20 min | 4 | same, `clean_run*.log` |
| laptop "3 min" record | Nov 8 | f60f77e | `PARAM/nug_deep_xbar9_all.par` (rule 9), `-x 1:7:1:200:1`, the Nov 7 environment switches | 3,705 (3,563) | 3,704 (3,563) | 1,270 (log: 1,269.84) | Apple M2 Pro (6 P + 4 E cores), Accelerate | **180 s** (log: 179.56) | 8 | `experiments/nug30_solve/README.md`; `experiments/wil50_feasibility/tuning/refine/nug30_rule9_j8_m2pro.log` |
| c7a, coordinator | Nov 13 9:28 pm PST (Nov 14 05:28 UTC) | acf08a6 | recipe `nug30trace` (`infra/phase1/recipes/nug30.par`), 6124 | 3,688 (3,547), 0 enumerated | 3,687 (3,547) | 2,544.94 | one c7a.4xlarge on demand | 325.03 s | 16 slots (49.9% busy) | `infra/phase1/runs/nug30-c7a/` |
| laptop record, `g5e` | Nov 16 | solver 5f644a13 (tag `run/nug30-2026-11-16-m2pro`, `README.md`) | `g5e` (`experiments/bound_lab/nug30_phase`; cut phase) | 1,302 | (52,018 DNN iterations) | 722 (log: 721.96) | M2 Pro | **103 s** (log: 102.66) | 8 | `experiments/bound_lab/laptop/README.md`, `runs_nug30/{summary.txt,g5e/log.txt}` |
| c7a worker group smoke | Nov 18 5:42 pm PST | 1017e6cd | `recipes/nug30.par` | 3,688 (3,547) | 3,687 (3,547) | 2,527.19 | c7a.2xlarge + 1 Spot worker | 437.38 s | 71 slots (8.3% busy) | `infra/phase1/runs/nug30-smoke-261119/` |
| **laptop record, current** | Nov 23 | README: 272c9451; the run's `env.txt`: 4363eb82 | `experiments/nug30_record/par/g5e_r11x2_gu83_rt.par` (rule 11, `branch.xbar_lines = 2`, `cut.giveup = 100:8,300:3`, `dnn.retry = 1`) | 856 (824) | 855 (805); cut phase 50 (19) | 586.81 | M2 Pro | **82.83 s** | 8 | `experiments/nug30_record/README.md`, `runs/g5e_r11x2_gu83_rt-2/log.txt` |

Other complete nug30 runs in the records (same 3,688-node tree unless noted): `nug30-a` (c7g.4xlarge Graviton,
16 slots, 4,961.3 CPU s, 435.9 s, e0e1bc2c; totals equal to `bench/parallel.py`'s), `nug30-trace-a` (c7i.xlarge, 2
slots, 2,026.8 CPU s, 1,063.7 s), `nug30-live` (2 slots, 2,215.4 CPU s, 1,143.1 s; no `launches.tsv`, machine not
recorded), `nug30-local-a` (laptop, 8 slots, 3,716 nodes, 1,423.2 CPU s, 285.7 s; "PASS: totals equal to parallel.py
and the optimum"). Cloud-container record setting Nov 5: 3,820 nodes, 3,270 CPU s, 849 s on 4 cores of a 2.1 GHz Xeon
(`experiments/nug30_solve/nov5_cloud/`).

So "nug30 in 3 minutes on a laptop" is the Nov 8 run exactly (180 s wall, 1,270 CPU s, 3,705 nodes, 8 workers, M2
Pro); the record has since moved to 103 s (Nov 16) and **82.8 s** (Nov 23). None of these starts from 6,126: "The
record is counted in wall time and from the optimum given (`--ub 6124`), as every nug30 record so far … the next
record should be run from 6126, with the optimum found rather than given" (`experiments/nug30_record/README.md`).

### 1.3 tho30 (n = 30, 149,936 given)

| run | date | commit | settings | nodes (fathomed) | DNN nodes (fathomed) | CPU s (M2 Pro, 8 workers) | wall | source |
|---|---|---|---|---|---|---|---|---|
| nug30 recipe, rule 8 | Nov 7 | afe298b | `nug_deep_xbar_all.par -x 1:7:1:200:1` | 18,410 | 18,403 (17,680) | 6,401 | 937 s | `experiments/tho30_solve/README.md`, `tho30_nug30recipe_j8_m2pro.log` |
| rule 9 | Nov 8 | f60f77e | `nug_deep_xbar9_all.par` | 14,822 (14,215) | 14,819 (14,213) per `RUNNING.md` | 4,733 | 653 s | same; `tho30_rule9_j8_m2pro.log` |
| rule 8 + cut phase (CP form) | Nov 8-9 | 9d6e216 | `cutd2_cp.par` | 17,786 in the log; **17,470 on every rerun** | 17,779 (17,056) | 6,994 | 1,040 s | same (a non-reproduced count, see 5) |
| rule 9 + CP, `branch.xbar_lines = 8` | Nov 9 | 6335dea | `line_truth/cutd2_cp_r9.par`, k = 8 | 11,205 (10,737) | - | 3,942 | 544 s | `experiments/xbar_lines_sweep/README.md` |
| strong branching `sb.exp = auto` | Dec | not stated | `tho30_sb_auto150` | 7,935 | - | 4,490 | not stated | `docs/strong_branching_findings.md` (table row "`tho30` full"); `RUNNING.md` l. 860 |

### 1.4 kra30a, kra30b, kra32 (optimum given; scaled files unless "-old")

| instance | date | commit | nodes (fathomed) | DNN nodes (fathomed) | CPU s (M2 Pro, 8 workers) | wall | source |
|---|---|---|---|---|---|---|---|
| kra30a (17,780 = 88,900 / 5) | Nov 7 | b326767 | 198 | 197 (190) | 101.4 | 17.8 s | `experiments/kra30_solve/README.md` |
| kra30b (18,284 = 91,420 / 5), rule 8 | Nov 7 | b326767 | 3,446 | 3,445 (3,315) | 1,260.8 | 187.2 s | same |
| kra30b, rule 9 | Nov 8 | 9d6e216 | 1,686 (1,620) | 1,685 (1,620) | 651 | 110 s | same |
| kra30a-old (88,900, no symmetry file) | Nov 8 | f60f77e | 873 (842) | 872 (842) | 373 | 56 s | same |
| kra30b-old (91,420, no symmetry file) | Nov 8 | f60f77e | 28,112 (27,072) | 28,111 (27,072) | 18,063 | 2,844 s | same |
| kra32 (17,740 = 88,700 / 5, no symmetry file), rule 8 | Nov 8 | f60f77e | 10,852 (10,484) | 10,851 (10,484) | 7,406 | 1,065 s | same |
| kra32, rule 9 | Nov 8 | 9d6e216 | 10,807 (10,440) | 10,806 (10,440) | 5,603 | 826 s | same |

The scaled data files have flow and distance swapped and distances divided by 5 (`RUNNING.md` l. 349-355);
`QAPSOLN/kra32.sln` "said 17,780; fixed on Nov 8 to 17,740 (88,700/5) with an optimal permutation from a tabu search".

### 1.5 tai35b and tai40b (from optimum + 1; `experiments/bound_lab/tai_solves/README.md`, Nov 16)

| instance | route | nodes | DNN iterations | CPU s | machine | wall | value proved |
|---|---|---|---|---|---|---|---|
| tai35b | `comb` regions, 6,190-iteration root | 922 (root + 921; 45 branched; fathomed QPB 26 / DNN first solve 837 / cut phase 12; 1 enumerated) | 125,232 | 5,275 (root 583 + 4,692) | 4 cores, cloud Xeon 2.3 GHz | 10 min root + 35 min on 3 cores | 283,315,445 from 283,315,446 |
| tai35b | second route: `combh`, 1,690-iteration root | 890 | - | - | same | - | same |
| tai35b | coordinator local mode, cognac 1e75fe3, tai50b recipe's settings | 981 (111 units) | - | 6,942 | cloud box, 4 slots | 2,344 s | same (`docs/next_runs.md`, "The gate") |
| tai35b | `tai50b.sh INST=tai35b`, solver 5f644a13 | 981 (112 units) | 188,121 | 6,558 | cloud box, 4 slots | 37 min | same (`experiments/bound_lab/laptop/README.md`) |
| tai40b | `combh` regions, 6,470-iteration root | 733 (root + 732; 37 branched; QPB 61 / DNN 628 / cut phase 5; 1 enumerated) | 75,582 | 4,862 (root 1,227 + 3,635) | same Xeon | 21 min root + 49 min on 1-2 cores | 637,250,948 from 637,250,949 |
| tai40b | second route: `comb`, 1,970-iteration root | 726 | - | - | same | - | same |

These were run level by level (`bfs.sh`) with a build carrying three patches outside the repository
("No patch is committed to `latest/`"): a rehearsal, not coordinator runs of record. First published solves, as
that README quotes them: 2.6 million nodes (tai35b), 278,000 (tai40b).

### 1.6 tai50b: all six complete solves (458,821,518 -> 458,821,517 each)

| run | date | where | rule at the bottom | nodes | DNN nodes (fathomed) | cut phases (fathomed) | CPU s | wall | source |
|---|---|---|---|---|---|---|---|---|---|
| laptop rehearsal | Nov 16 | M2 Pro, 10 slots, solver 11094c69 | 2 | 8,206 (8,000 fathomed, 1 enumerated) | 8,163 (7,592) | 571 (358) | 247,515 (68.8 core-h) | 11.0 h | `experiments/bound_lab/laptop/README.md` |
| `tai50b-261116` (run of record) | Nov 16 | c7a.16xlarge, 64 slots | 2 | 8,216 | 8,173 (7,603) | 570 (356) | 477,579 | 4.39 h | 1.1 |
| `tai50b-r9` | Nov 18 | c7a.16xlarge, 64 slots | 9 | 6,629 | 6,567 (6,085) | 482 (294) | 419,520 | 4.33 h | 1.1 |
| laptop `tai50b-gz0nm` | Nov 18-19 | M2 Pro, 8 slots, 458f1379, `recipes/tai50b_gz0nm.par` | 9 | **5,085** (4,969 / 1) | 4,999 (4,171) | 828 (679) | 182,500 | 7.6 h (27,323 s) | `infra/laptop/runs/tai50b-gz0nm/{README.md,results.txt}` |
| `tai50b-261202-r9` | Dec 1 | c7a.2xlarge + r7a.16xlarge | 9 | 6,629 | 6,567 (6,085) | 482 (294) | **374,220** | 4.15 h | 1.1 |
| `tai50b-261202-r12` | Dec 1 | same | 12 | 7,135 | 7,064 (6,551) | 513 (315) | 409,952 | 4.11 h | 1.1 |

### 1.7 sko42: every run

| run | outcome | nodes | CPU | notes | source |
|---|---|---|---|---|---|
| laptop, nug30 recipe | Nov 8: **stopped after 5.5 h, not finished** | 9,651 bounded, 3,168 open | 32,988 s M2 Pro | f60f77e, from 15,812 | `experiments/sko42_solve/README.md` |
| `sko42-z10-261118`, `sko42-z25-261118` | Spot reclaimed both about 30 min in (187 and 147 units merged) | - | - | first arm launched without `--trace` | `docs/review_nov18_runs.md`; `runs/sko42-z10-261118/NOTE.md` |
| `sko42-zone-261119-z10`, `-z25` | part-way (`results_partial.txt`) | - | - | cut.zone pair | `infra/phase1/runs/` |
| `sko42-261120` | **STOPPED part-way** (`qapctl stop`) at 12 h 48 min | 756,482 (302,600 DNN) | 5,873,798 s = 1,631.6 h | no `dnn.retry`: "one failed pooled solve (36:7,28:0, certified -36,269 against its parent's 15,640) grew a 236,000-node, 387 CPU h subtree" | `runs/sko42-261120/readout.md`, `runs/sko42-261120b/spec.txt` |
| `sko42-261120b` | COMPLETE | 128,431 | 539.3 h | `sko42.par` with `dnn.retry = 1` | 1.1 |
| `sko42-est-*`, `sko42-est2-*` | estimates, not solves | - | - | | `infra/phase1/runs/` |
| `sko42-261124` | COMPLETE | 68,312 | 326.9 h | + strong branching at depths 0-1 (13 nodes, 3,590 child solves, 110,891 CPU s = "9.4% of the run"), rule 10 at depth 2; ratio to 261120b 0.61 CPU, 0.53 nodes | 1.1; `docs/next_runs.md` |
| `sko42-261202-base` | COMPLETE | 67,641 | 310.4 h | + `sb.early = 2` | 1.1; `experiments/sko42_ab/README.md` |
| `sko42-261202-r12` | COMPLETE, **best CPU** | 57,451 | 278.7 h | + rule 12 from depth 3: "10.2% less CPU and 15.1% fewer nodes" | same |

Yardstick quoted in the repo: Fujii et al. 2021, 6,019,419 nodes, 5.12e5 s on 5,184 cores, 7.4e5 core-hours
("Core-hours are wall time times cores, computed here", literature README). 7.4e5 / 278.7 = about 2,650 [arithmetic;
different machines and a different accounting: theirs is wall x cores, ours summed solver CPU].

### 1.8 tho40: every run

| run | outcome | figures | source |
|---|---|---|---|
| `tho40-a` | Nov 14 05:55 UTC, c7a.16xlarge on demand, 97cf26c: abandoned at 1,714 s wall, 10,118 nodes ("whose 32 GB disk filled in 30 [minutes]") | status "running", no results file | `runs/tho40-a/status.json`; `infra/phase1/README.md` l. 328; `docs/parent_state_store.md` |
| `tho40-b` | Nov 14 8:46 am PST (16:46 UTC), one c7a.16xlarge **on demand**, 64 slots, a6dadac, `recipes/tho40.par` (no cut phase), from 240,518. **Stopped by hand** Nov 16 noon PST (20:00 UTC) "after 51 h": 3,325,118 nodes (3,226,537 fathomed, 0 enumerated), 11,636,678.85 CPU s = 3,232.4 h = 134.7 CPU-days, 9,955 units merged and 1,030 not, "61,541 open, incumbent still 240,518 (240,516 not found). Not to be resumed." | not a proof | `runs/tho40-b/{status.json,results_partial.txt,export_manifest.json}`; `docs/next_runs.md` "For the launcher" |
| `tho40ab-0`, `tho40ab-32`, `tho40sub-g/i`, `tho40-tune-261119-*`, `tho40-est*` | subtree A/Bs, tuning samples and estimates; not solves | - | `infra/phase1/runs/` |
| **`tho40-261122`** | COMPLETE: the run of record | 1.1. Strong branching: 13 nodes, 3,216 child solves, 478,570 iterations, 70,421.39 CPU s ("0.3% of the run"). DNN bound 13,451,587.58 s; cut phase 225,636 nodes, 146,190 fathomed, 10,820,001.78 s. Root QPB bound 196,746.05. 60,793 units. | `runs/tho40-261122/results.txt`; `docs/next_runs.md` "tho40: solved (Nov 23)" |

There is no second complete tho40 solve.

### 1.9 wil50 and sko49

**wil50-261126** (the only complete wil50 solve): 1.1. Further figures from `runs/wil50-261126/results.txt`:
root QPB bound 46,131.51; FW iterations 494,463,460; DNN bound 58,489,254.09 s; cut phase 269,576 nodes, 195,511
fathomed, 49,031,822.05 s; strong branching 15 nodes (depth 1 only), 4,080 child solves, 548,621 iterations,
365,728.87 CPU s; 157,418 units; CPU / wall = 240.51. 48,816 was found at 123 h 03 min into the 125 h 13 min run
("18:15:48 New objective value: 48816 (unit …, verified, version 1)", third coordinator's `coordinator.log`).
No narrative write-up of this solve exists in the repository (no "wil50: solved" section in `docs/next_runs.md`);
the facts are in the run record, `docs/coordinator_throughput.md` and `experiments/estimates/README.md`.

**sko49: not solved.** `docs/next_runs.md` ("sko49 next", Dec 4) sizes it at 17,000 to 165,000 CPU h [e] by four
readings ("one to two and a half weeks most likely, five days at best, four weeks not ruled out" on 295 slots).
An estimate run, `sko49-est-261204`, was launched Dec 3 9:02 pm PST (05:02 UTC Dec 4; commit 0e601d42,
`recipes/sko49_d2r10_sb.par`, 295 slots, private, 36 h limit): its record holds only `launches.tsv`, `recipe.sh`,
`spec.txt`, `region.txt`: **no result is in the repository**. A tuning round (`specs/sko49-tune.spec`, four arms)
is planned from its pause; the four recipes pass the path check (Dec 4).

### 1.10 Second optimal solutions

- **wil50**: "wil50's best known solution has a zero-gain exchange, so there is a second permutation of value
  48,816" ("not an automorphic image by this test alone; not looked into further";
  `experiments/bound_lab/swapcuts/README.md` l. 119-125, `experiments/bound_lab/README.md` l. 125). The path check
  toward `wil50.sln` ends with "the leaf enumerated 48,816 (another optimal permutation)"
  (`experiments/tho40b_analysis/path_check/README.md`). The permutation itself is **not written down** in the
  repository, and neither is the one wil50-261126 found.
- **tai60b**: no second solution under the cutoff: the mirror subtree `44:58` (175,311 nodes) holds "no solution
  under the cutoff" (`experiments/tai60b_postmortem/README.md`).
- **nug30**: "Three other solutions with the same solution value are equivalent via symmetry" (thesis p. 157).
- Each run ends with "1 enumerated" leaf; none of the records reports a count of optimal solutions.

### 1.11 Anything else found

- **nug27, nug28** (optimum given, `nug_deep.par -x 2:5`, Oct 29): nug27 676 nodes, 1,363 CPU s, 3.3 min and nug28
  1,736 nodes, 4,003 CPU s, 9.2 min on the M2 Pro with 8 workers; 675 nodes / 4,428 s / 20 min and 1,736 / 12,976 s /
  62 min on the 2.8 GHz cloud Xeon with 4 (`RUNNING.md` l. 576-594). Not rerun with the current recipes ("Rule 8
  lost 37% on nug28").
- **ste36a, ste36b, ste36c**: first recipes and path checks only (PASS, Nov 26); no solve
  (`infra/phase1/recipes/ste36*.par`, `defaults.txt`, path_check README).
- **tai80b**: not attempted: "tai80b stays out of reach" (root closes 46% of the published gap;
  `experiments/bound_lab/tai80b_2d/README.md`).
- nug17 (`runs/nug17-*`) and nug20 (`runs/nug20-local-noub`) are infrastructure tests.
- No `infra/phase1/exports/` directory and no `public/` tree are in the repository: the website's shards live in S3
  under `public/runs/RUN/tree/` (bucket `qap-coord-ACCT-eu-north-1`) and are read by `brixius-web`.

---

## 2. Per-depth statistics

**The repository has them for every coordinator run**: `infra/phase1/runs/RUN/results.txt` carries, by level,
(a) the thesis's Table 5.12 layout ("level nodes %fathom %c.elim time"), (b) "Strategy breakdown" (Table 5.13's
layout), (c) "Relative gap information" (Table 5.14's), (d) "DNN bound by level" (nodes, %fathom, %gaveup,
iterations, it/node, time), (e) "Cut phase by level" (nodes, %fathom, time), (f) "Fathoms by cause" (qpb / dnn /
cuts / popped), and (g) "Strong branching by level" where used. Appendix A copies (a), (d), (e), (f) for the runs
of record. The laptop nug30 logs carry the same sections (`experiments/nug30_record/runs/*/log.txt`).

What is not in `results.txt` and where it can be regenerated:
- **Branched nodes per level** are not printed; fathoms are ("Fathoms by cause", column `fathoms`). They can be read
  off the node trace (outcome letter per node: `B` branched, `D` DNN-fathomed, …; format in `latest/bnb.C`).
  `experiments/sko42_ab/README.md` has such a table for the two Dec 2 sko42 arms (nodes / branched / CPU h by depth,
  from `nodes.txt.gz`).
- **Node traces in git** (`nodes.txt.gz`): tai50b-261116, tai50b-r9, tai50b-261202-r9/-r12, tai60b-261117,
  sko42-261120 (partial), sko42-261120b (also `dnn.txt.gz`), sko42-261124, sko42-261202-base/-r12, nug30-c7a,
  nug30-trace-a, the tuning arms. **Not in git: tho40-261122, wil50-261126, tho40-b** ("the node trace, over 25 MB,
  stays in the export and the store", `docs/next_runs.md`). Regenerate with `python3 -m coord.qapctl export RUN
  --backend aws:… --out DIR` (node and DNN traces; `coord/export.py`) or `qapctl nodes RUN`; for wil50-261126 the
  docs warn `qapctl nodes` "would read its 157,418 units from the store one at a time (hours)".
- **Published tree shards** (`public/runs/RUN/tree/`, written by `coord/tree.py` through `coord/publish.py`): the
  same nodes with bounds rounded to 0.01 and CPU to 0.0001 s. wil50-261126: 12,941 shards, about 0.4 GB [e];
  `docs/next_runs.md` gives the `aws s3 sync` command and the three `experiments/estimator_replay/*.py` tools
  that read them. `experiments/tai60b_postmortem/chains.py` reads tai60b's shards the same way.
- **Readouts**: `coord/readout.py` (`qapctl readout RUN`) and `infra/phase1/readouts.py` regenerate `readout.md`
  (totals only, not per-level).
- **Analysis tools on a trace**: `experiments/tho40b_analysis/{ntrace.py,bound_value.py,giveups.py,livetree.py}`
  (`livetree.py levels` gives levels from a published tree), `experiments/tai50b_ab/diverge.py` (two traces side by
  side), `experiments/tai60b_postmortem/est_by_level.py` (actual against estimated by level, thesis Table 4.1 layout).

Two things a paper's table must explain (both visible in Appendix A):
- **`%fathom` can exceed 1** at deep levels (e.g. wil50 level 26: 24.0000 with 1 node; tho40 level 16: 24.0000;
  sko42-261124 level 20: 22.0000). There the "Fathoms by cause" count includes `popped` nodes (children discarded
  when popped after the incumbent improved: wil50 level 26: 24 popped, 1 node), so the ratio is fathoms / nodes
  bounded, not a fraction. The 2000 table never exceeds 1.
- **`%c.elim` is 0 through the DNN depths** (children are not eliminated by the DNN bound) and non-zero only near
  the bottom; the 2000 table's Elim column is 0.04 to 0.82 from level 3 on.

Summary of the runs of record by cause of fathom. The four causes sum exactly to each run's fathomed count
(column sums of "Fathoms by cause", shown under each table of Appendix A), so "DNN bound: N nodes, F fathomed" in a
`results.txt` header is the fathoms of the **first DNN solve**, and "cut phase: … fathomed" is in addition to it:

| run | nodes | fathomed | by QPB | by the first DNN solve | by the cut phase | popped (discarded after the incumbent improved) | branched or enumerated = nodes - fathomed [arithmetic] | DNN CPU s | cut-phase CPU s | strong-branching CPU s |
|---|---|---|---|---|---|---|---|---|---|---|
| wil50-261126 | 3,269,588 | 3,195,908 | 7 | 3,000,003 | 195,511 | 387 | 73,680 | 58,489,254.09 | 49,031,822.05 | 365,728.87 |
| tho40-261122 | 2,720,424 | 2,641,077 | 6 | 2,494,780 | 146,190 | 101 | 79,347 | 13,451,587.58 | 10,820,001.78 | 70,421.39 |
| tai60b-261117 | 331,149 | 323,657 | 5,088 | 305,384 | 13,180 | 5 | 7,492 | 5,431,383.79 | 7,318,057.58 | none |
| sko42-261202-r12 | 57,451 | 56,090 | 5 | 53,436 | 2,482 | 167 | 1,361 | 503,092.27 | 421,231.67 | 75,279.19 |
| sko42-261124 | 68,312 | 66,609 | 4 | 63,625 | 2,859 | 121 | 1,703 | 575,300.45 | 486,713.52 | 110,891.26 |
| tai50b-261116 | 8,216 | 8,010 | 42 | 7,603 | 356 | 9 | 206 | 195,250.14 | 279,589.56 | none |
| tai50b-261202-r9 | 6,629 | 6,445 | 61 | 6,085 | 294 | 5 | 184 | 154,913.03 | 217,570.26 | none |

Checks [arithmetic]: wil50 7 + 3,000,003 + 195,511 + 387 = 3,195,908; tho40 6 + 2,494,780 + 146,190 + 101 =
2,641,077; tai60b 5,088 + 305,384 + 13,180 + 5 = 323,657. "nodes - fathomed" includes the 1 enumerated leaf and,
if popped nodes are not among "nodes", is not exactly the branched count: the branched count per level should be
taken from the trace's outcome letters, not from this subtraction.

---

## 3. The 2000 figures, and the 2026 code on the same problems

### 3.1 From the thesis (`docs/sources/nb_thesis.txt`; page numbers are the thesis's own)

| quantity | value | where |
|---|---|---|
| nug30 nodes | 11,892,208,412 | p. 157 (text), Table 5.2 p. 152 |
| nug30 Frank-Wolfe iterations | 574,254,156,532 | p. 158 |
| nug30 average / maximum workers | 652.7 ("653 machines") / 1,009 | p. 158; Table 5.7 p. 159 |
| nug30 wall clock | 597,872 s (= 6.92 days [597,872 / 86,400]); started June 8 2000 11:05, completed June 15 21:20; "stopped five times for various reasons, and resumed" | Table 5.7 p. 159; p. 161 |
| nug30 total CPU, all workers | 346,640,860 s | Table 5.7 |
| nug30 equivalent CPU on an HP-C3000 | **218,823,577 s** (= 2,532.7 days = 6.93 years [/ 86,400, / 365.25]); average machine speed 0.560 of a C3000; parallel efficiency 93% | Table 5.7 |
| the same in Table 5.2 | 218,366,867 (time column, "normalized execution times") | Table 5.2 p. 152: **the two tables differ by 456,710 s** |
| nug30 per-level table | Table 5.12 p. 162: 28 levels (0-27), nodes / Fathom / Elim. / Time; copied in `experiments/nug30_solve/nug30_2000_levels.txt` (e.g. level 10: 2,660,681,036 nodes, 0.8540, 0.6635, 45,069,685.33 s) | p. 162 |
| incumbent | a permutation of value 6,124 from Skorin-Kapov's tabu search; the repo's docs say the run "was given 6126, the optimum + 2, and found 6124 itself" (`experiments/nug30_solve/README.md`; the thesis passage read here does not state the + 2; `docs/sources/README.md` attributes it to the 2002 paper, which is not in the repository) | p. 157 |
| kra30b nodes, normalized time | 5,136,036,412; 84,089,376 | Table 5.2 p. 152 |
| kra30b wall, workers, CPU | "approximately 3.8 days"; workers "averaged approximately 417, and peaked at 780"; "1.36 x 10^8 CPU seconds … expended by worker machines"; "approximately 2.7 years" on one HP-C3000 | p. 168 |
| nug27, nug28 | 399,258,758 nodes, 7,037,780; 2,547,412,140 nodes, 57,432,518 | Table 5.2 |
| nug24, nug25 | 20,287,796 nodes, 274,896; 70,981,238 nodes, 720,162 | Table 5.2 |
| **kra32, tho30** | **not in the thesis** (it has tho30 only in bound tables, kra32 nowhere). They are in the 2002 paper, which "is not in this repository (publisher's copyright)". The repo's own statement, "tho30 took the 2002 grid run about 15 CPU-years at ~34e9 QPB nodes", is marked "[unverified from memory]" (`experiments/tho30_solve/README.md`) | - |

Machine: "HP9000/785/C3000 workstation" (thesis Appendix A.4, l. 9388 of the text file).

### 3.2 2000 against 2026 on the same problems

| problem | 2000 (thesis) | 2026, this code | sources |
|---|---|---|---|
| nug30 | 11,892,208,412 nodes; 218,823,577 C3000 CPU s; 597,872 s wall; 653 workers on average | laptop (M2 Pro, 8 workers, optimum given): Nov 8 3,705 nodes, 1,270 CPU s, 180 s; Nov 16 1,302 nodes, 722 CPU s, 103 s; **Nov 23 856 nodes, 586.81 CPU s, 82.83 s**. c7a.4xlarge, 16 slots: 3,688 nodes, 2,544.94 CPU s, 325.03 s | 1.2 |
| kra30b | 5,136,036,412 nodes; 84,089,376 normalized s; about 3.8 days, 417 workers | 1,686 nodes, 651 CPU s, 110 s (M2 Pro, 8 workers, rule 9, scaled file with symmetry) | 1.4 |
| kra32 | not in the repository | 10,807 nodes, 5,603 CPU s, 826 s (no symmetry file) | 1.4 |
| tho30 | not in the repository (unverified "about 15 CPU-years at ~34e9 QPB nodes") | 11,205 nodes, 3,942 CPU s, 544 s (Nov 9); 7,935 nodes, 4,490 CPU s with strong branching | 1.3 |
| nug27 / nug28 | 399,258,758 / 2,547,412,140 nodes; 7,037,780 / 57,432,518 s | 676 nodes, 1,363 CPU s / 1,736 nodes, 4,003 CPU s (M2 Pro, Oct 29 settings) | 1.11 |

Ratios [arithmetic, different machines]: nug30 nodes 11,892,208,412 / 856 = 1.39e7; CPU seconds 218,823,577 /
586.81 = 3.7e5 (a C3000 second against an M2 Pro second, summed over 8 workers, P and E cores mixed). The repo's own
statement is for the Nov 4 run: "about 120,000 times less CPU" (2.2e8 s against 1,838 s). Its decomposition of an
earlier ratio ("~9,000x ≈ 20 (hardware) x 3 (QPB search) x 150 (DNN)") is marked *(est.)*
(`experiments/nug30_solve/SUMMARY.md`). Level by level (2000 against the Oct 29 run `v4_final.state`): level 4
157,947 nodes (1.7% fathomed) against 2,679 (99%); level 7 286,494,566 (61%) against 96 (100%) (SUMMARY.md, "Table 6").

A like-for-like caveat the paper must carry: the 2000 run started from 6,126 and found 6,124 (per the repo's docs);
every 2026 nug30, tho30 and kra run starts from the optimum.

---

## 4. How each result was verified

What exists, by kind of check:

1. **The optimum found by the search, not given** (open instances and tai35b/40b): every run starts from best known
   + 2 (even-valued: tho40, sko42, wil50) or + 1 (tai*b), so a node on the path to an optimal solution cannot be
   fathomed (cutoff = incumbent - 1.95, e.g. 240,516.05) and the search must reach a leaf. Rule in `CLAUDE.md` /
   `infra/phase1/objstep.py`; incumbents in each `recipe.sh` (`UB=`).
2. **The permutation evaluates to the value**: `coord/common.py verify_incumbent` recomputes the exact integer
   objective in Python from the data file and the reported permutation before the coordinator accepts an incumbent
   (`coord/coordinator.py:298`); each run's coordinator log has the line "New objective value: V (unit …, verified,
   version 1)" (wil50 18:15:48, tho40 03:00:14, tai60b 12:41:48, tai50b-261116 04:35:07, sko42-261124 12:41:27, …,
   all UTC, in `runs/RUN/hosts/*/out/coordinator.log`). The QAPSOLN files for tho40, sko42, wil50 were "each checked
   to evaluate to its stated value" (`docs/sources/README.md`); tai35b/40b's likewise (tai_solves README, Setup).
3. **The collect's acceptance check**: `infra/phase1/compare.py` on `results.txt`: "PASS: the optimum" (best
   objective equals `OPT` from QAPSOLN). With a fixed incumbent and a `bench/parallel.py` reference it also requires
   equal node, fathom, FW and DNN counts: done for nug30 (`nug30-a`, `nug30-local-a`: "PASS: totals equal to
   parallel.py and the optimum").
4. **Path check before launch** (`experiments/tho40b_analysis/path_check/dive.py` and README): the run's settings
   followed node by node toward the best known solution, warm (as the run) and, for tho40, also cold; every node
   must branch, keep the path child, and no bound may pass the optimum. PASS for tho40-b's settings (Nov 15, after
   its launch), tho40c (Nov 16; highest bound on the path 240,516.0000), sko42 (Nov 17; 15,812.0000), wil50 with
   `wil50_d2r10_g150xl2.par` (Nov 24; 48,816.0000), sko49's four recipes (Dec 4), ste36a/b/c (Nov 26). **Gaps:**
   tho40-261122 ran `tho40c_sb.par` and wil50-261126 ran `…_sb.par`; the checks were made on the files without the
   `sb.*` lines ("strong branching chooses lines and never bounds a node" is the stated reason for sko49; for tho40
   and wil50 the check predates the `_sb` file and the README does not say it was repeated). tai50b and tai60b: "Not
   done: the guided path dive (`dive.py` needs a no-symmetry mode…)" (`docs/next_runs.md`); instead the rehearsal
   "checks every node it bounds on the best known's path (0 violations through depth 4)". The check "covers two
   paths, not every path to every optimal solution".
5. **Independent reruns**
   - tai50b: six complete solves on two architectures and two BLAS libraries, three branching recipes, all ending
     at 458,821,517; laptop and c7a "agree node for node through depth 5 (1 / 50 / 490 / 576 / 282 / 782)";
     tai50b-r9 and tai50b-261202-r9, two commits two weeks apart, give "exactly Nov 18's tree (6,629 nodes, the
     same levels)".
   - sko42: four complete solves under three recipes (128,431; 68,312; 67,641; 57,451 nodes), all 15,812.
   - tai35b, tai40b: "solved a second time by a different route (another region family, another root, so different
     cuts and pools at every node)"; also twice through the coordinator's local mode (981 nodes each).
   - nug30: the same 3,688-node tree on c7a, c7g (Graviton), c7i and through `parallel.py`.
   - **tho40, wil50, tai60b: one complete solve each.** For tai50b the docs still list "a second route (another
     region family…)" as open; the reruns above all use `tai50b.regions`.
6. **Different region families** (the cut phase's regions are the only instance-specific cut input): done for
   tai35b and tai40b only (`comb` against `combh`). The region file is hashed into the run record
   (`cut.regions.hash`, 1e75fe3).
7. **Tree completeness**: each run finishes with queue 0 and all units merged (`status.json`: wil50 157,418,
   tho40 60,793, tai60b 41,784 merged, `queue` 0/0). The published tree's `index` carries `orphans`, `duplicates`,
   `missingUnits` (`coord/tree.py:339-363`). Recorded: wil50-261126 "3,269,588 nodes, 30,117.2 CPU h, deepest 47,
   0 orphans" (`experiments/estimator_replay/out/wil50_261126_law.md`) and "final, no orphans or missing units:
   12,941 shards" (`docs/next_runs.md`). Exports: `export_manifest.json` for tai50b-261116 (`units_not_merged` 0,
   `dnn_missing` 0, `units_missing_nodes` []) and for the stopped tho40-b. **No such manifest or orphan count is in
   git for tho40-261122, tai60b-261117 or the sko42 runs**; for tai60b the postmortem states the collected trace
   "has the same 331,149 nodes and 3,597 CPU h" as the run.
8. **Certified bounds**: every DNN value is a certificate from a dual point with floating-point margins
   (`experiments/nug30_solve/SUMMARY.md`, finding 1: reviews, 2,592 bounds under sanitizers, two cancellation
   counterexamples found by an external reviewer and fixed in 0a179fc); cut validity: on tai35b/40b "32 and 37 nodes
   were bounded and none fathomed; the largest certified bounds there are 283,315,444.9994 and 637,250,947.9995".
9. **Gates on every instance of every run**: `steps.txt` records "gates: bruteforce pass … resume pass … parallel
   pass … regression pass … dnncheck pass … coord pass" before a machine does any work (e.g. wil50's three
   coordinators), and the build's commit and BLAS.
10. **Settings held fixed**: a unit's state file carries the policy hash and is refused under other settings
    (`docs/next_runs.md`, "`--allow-settings-change`"), so a resumed run cannot silently change recipe.

---

## 5. Anomalies and caveats a paper must disclose

**wil50-261126**
1. **Three coordinators, three commits.** Launched at 28177ac8; the coordinator "exited (1)" five times in 22
   minutes on Nov 29 01:04-01:25 UTC and the run ended ("end (the coordinator failed 5 times)", worker group set to
   0); cause: a unit's uid grew past NAME_MAX after "126 generations, about 42 hours of 20-minute units … every
   attempt failed at once, the unit was marked dead and the coordinator stopped the run" (`coord/backend.py:49`
   comment; `qapctl revive`). Resumed at 125ff0f7 on Nov 29 05:22 UTC: **3 h 56 min with no workers** [01:25:56 to
   05:22:09, `hosts/*/out/steps.txt`]. Second relaunch at 2b81342a, Dec 1 06:00 UTC (below). The two later commits
   are on `deploy/wil50-261126` (`README.md`). Whether `latest/` (the solver) differs between the three commits
   could not be checked in this shallow clone; the docs describe the changes as `coord/` fixes.
2. **The night of Nov 30** (`docs/coordinator_throughput.md`): merges fell behind the 263 slots all day (4.7 s a
   merge; "Merged CPU fell from about 263 CPU h an hour to about 217"), the coordinator crashed at 7:59 pm Pacific on
   a DynamoDB `InternalServerError`, restarted itself on the same code, and was found by hand at 9:33 pm after "4.8
   hours without a status"; fixed coordinator resumed 10:00 pm, first status 11:28 pm. The doc gives no figure for
   CPU lost; the workers kept running through it.
3. **Depth-1 strong-branching firings restarted repeatedly**: SQS's 12-hour visibility cap let "another worker
   [take] the unit over from its start, so a node longer than that … never finished" (Nov 27, `coord/worker.py:158`);
   "21:12's 13.5-hour firing started from nothing nine times" (Nov 28, `coord/worker.py:286`); Availability-Zone
   rebalancing terminated workers without notice "every 32 minutes" until suspended Nov 27 (`infra/phase1/launch.sh`).
   The repeated firings' CPU is not separated in the totals; depth 1 took 387,557.81 s (level table) of which
   365,728.87 s is strong branching, and the Nov 29 note says depth 1 had cost "103 CPU h … (the firings; not in
   the estimate's recipe)". Whether CPU of abandoned attempts is in or out of "Total Time" is not stated.
4. **Spot interruptions**: 23 worker hosts in the record carry a "Spot interruption notice" (38 host directories
   for a 4-worker group plus 3 coordinators; counted from `hosts/*/out/steps.txt`).
5. **The estimate missed by about 3x**: `wil50-est-261124` said 10,145 CPU h (5-95%: 7,013-14,443) and 1,023,113
   nodes (774,324-1,309,296); the run took 30,117.7 CPU h and 3,269,588 nodes: 2.97x and 3.20x [arithmetic], "above
   its 95% bound on both" (`experiments/estimates/README.md`, written when the run was at 1.74x and unfinished;
   `docs/next_runs.md`: "7,500-13,200 against wil50-261126's 30,118"). The recipe differed from the estimate's by
   strong branching at depth 1, "a hunch, not measured" (`recipes/defaults.txt`).
6. **Wall includes the downtime**: 450,812.74 s is creation to finish (15:12 UTC Nov 26 to 20:26 UTC Dec 1).
7. **Node-count discrepancy**: `docs/next_runs.md` says the published tree has "3,269,975" nodes; the replay of
   the same shards and the coordinator say 3,269,588. (The sko42 A/B notes the same kind of gap: "The node counts
   are the trace's (67,748 and 57,618 lines), a little over the coordinator's"; tai50b-261116's export has 8,225
   node lines for 8,216 nodes.) The two counts need reconciling before a per-level table is printed from a trace.
8. The optimum was found 2 h 10 min before the end, so all but the last 2% of the wall ran with cutoff 48,816.05.

**tho40**
9. **tho40-b (the first attempt) was abandoned** after 51 h and 134.7 c7a CPU-days without finding 240,516; its
   settings (no cut phase) were estimated at 1,036-1,308 CPU-days for the whole tree. Its 3.3 million nodes are not
   part of the proof. tho40-a before it filled its disk in 30 minutes.
10. **tho40-261122 against its estimates**: 0.99 of est3's CPU (6,844 h) and 0.74 of its nodes (3.7 million); "No
    tree under r26 with these settings was run, so what strong branching at the root and depth 1 did is not
    measured". The earlier bound-lab dives had said 110-215 CPU-days; the run took 283.
11. 7 worker hosts with Spot interruption notices (12 host directories). The run page read "stalled" 27 minutes
    before the end. No relaunch, one commit.
12. Strong-branching runs write state-file version 10; the root's line (row 2) differs from production's r26.

**tai60b-261117**
13. **11 times its estimate**: "the dives said 29,357 nodes (21,502-38,340) and 279 cloud-box core-hours (about 400
    on m7a)"; actual 331,149 nodes, 3,597 h. The estimate was of another tree (other lines, the bound lab's build,
    `kidW.par`) (`experiments/tai60b_postmortem/README.md`).
14. **Interrupted once, and relaunched on a different commit**: the Spot instance running the coordinator was
    reclaimed at 13:57 UTC Nov 17; "relaunched on demand at 14:31" at 8df95737 (launched at 316361fc;
    `launches.tsv`). 34 minutes [arithmetic] are inside the 30.35 h wall. What changed between the two commits is not
    recorded in the run folder.
15. Coordinator and workers shared the two m7a.16xlarge (no separate coordinator instance; pre-worker-group design).
16. Collect trouble: the first collect came back without traces; the second's `qapctl nodes` hit an S3 timeout
    after 74 minutes; the committed `nodes.txt.gz` was taken from the export by hand (2984bb36)
    (`docs/review_nov18_runs.md`, item 4).
17. Rule 2 at the bottom block: one branching (c54 at depth 7, "the U-sum tie-break's location 54") leaves subtrees
    with 35% of the nodes; tai50b's later runs replaced rule 2 by rule 9 at the bottom, tai60b was not rerun.

**tai50b**
18. `tai50b-261116`'s `launches.tsv` commit is 749b36b2; the docs name "cognac 1e75fe3's recipe". Coordinator and
    64 worker slots on one Spot instance; 46.9% of slots busy.
19. Six solves give five different node counts (8,206 / 8,216 / 6,629 twice / 5,085 / 7,135); laptop and c7a differ "by
    a few per cent below [depth 5], where the two BLAS libraries round apart". CPU seconds are not comparable
    across machines ("the root alone is 4,297 s there [c7a], 1,043 s here [M2 Pro]").
20. The same tree cost 10.8% less CPU on Dec 2 than on Nov 18 (374,220 against 419,520 s): code changes and a
    different machine layout, not separated.
21. No guided path check; no second region family (both listed as open in `docs/next_runs.md`).

**sko42**
22. **`sko42-261120` failed and was stopped** (1,631.6 CPU h, 756,482 nodes): one failed pooled DNN solve grew a
    236,000-node subtree; fixed by `dnn.retry = 1`. The same fault appeared on tai35b ("a certified value of -3e11,
    or none … tai35b's tree blew up at depth 8") and on nug30 under rule 11 (a first solve certifying -9,023.44 on
    the laptop and 6,122.48 on the container). The bound stays valid; the tree does not stay small. Runs without
    `dnn.retry`: tho40-b, sko42-261120, nug30's `g5e`.
23. The Nov 18 zone A/B arms were reclaimed by Spot 30 minutes in and differed in tracing as well as `cut.zone`
    (`docs/review_nov18_runs.md`); the Nov 19 zone runs are partial.
24. The three improvements in sko42-261124 "are not separated"; "One run each" for the Dec 2 A/B; the same nodes
    timed 0.8% apart on two machines of one type; the incumbent's timing differed (base found 15,812 with 5,733 nodes
    left, r12 with 304).
25. sko42 estimates were low: "506-549 against about 960-1,000 under the same settings, low by 1.8-1.9x"; k1.5 read
    "0.60 of the truth, 324 CPU h against 539".
26. Idle start: for about 2.8 h of sko42-261124 "at most 12 of the 135 slots had work" (the depth-1 firings).

**nug30, tho30, kra**
27. Optimum given, not found (all runs). Records are single runs on a laptop in use ("Santa (the security agent)
    used about 60% of a core"; a first round was discarded because solvers left from stopped runs were still
    running, load 23-25). Run-to-run noise about 1% of wall, 2% of CPU.
28. The Nov 23 record's commit: README says 272c9451, `runs/g5e_r11x2_gu83_rt-2/env.txt` says 4363eb82, and
    every `env.txt` says "latest/ uncommitted files: 102" (not explained in the README).
29. The 8 workers run on 6 performance + 4 efficiency cores; "CPU is summed over 8 workers, so compare wall".
30. Trees differ across machines with warm starts (laptop 3,844 against cloud 3,820 nodes on Nov 4-5); "Laptop node
    counts from before Nov 5 (the nug30 record's 3,844, for one) came from the old build and will not reproduce
    exactly" (`RUNNING.md`, Correctness checks). tho30's cut-phase run logged 17,786 nodes and reran at 17,470 "every
    time".
31. The first nug30 solve "mix[es] two machines and two settings"; minutes after the last checkpoint were lost to
    container restarts and "not counted" (6 and 8 minutes).
32. kra30a/kra30b/kra32 are run on scaled, swapped data files (objective / 5); the unscaled files have no symmetry
    file and take 4.4x to 8.2x the nodes. tho30's 2000-era comparison figure is unverified.
33. Rule 11 without `dnn.retry` blew up on the laptop (10,635 and 15,299 nodes "when stopped") while giving 909
    nodes on the cloud container: a machine-dependent failure the retry now covers.

**General**
34. CPU seconds are from three machine classes (EPYC 9R14 "c7a core", Apple M2 Pro, cloud Xeons 2.1-2.8 GHz) and
    are never normalized to one machine, as the 2000 paper did with its benchmark task. The one cross-machine
    factor recorded: "A node costs about 3.9 CPU s on c7a against 1.39 s on the M2 Pro: 2.8x" (tho40-b's settings,
    `docs/tho40b_results_plan.md`); "68.8 M2 Pro core-hours is about 125 on the cloud box and 170 on c7a" (tai50b).
35. "Total Time" is solver CPU summed over units; the coordinator's own work, builds, gates, idle slots and Spot
    reclaim losses are outside it. Busy fractions range from 35% to 94%.
36. The open-status claims rest on a literature sweep that could not reach QAPLIB's current site (1.0).
37. The run folders hold EC2 instance ids and, in places, bucket names with the account number; nothing from them
    should be published as is.

---

## 6. What is missing from the record that a paper would need

1. **A second complete solve of tho40, wil50 and tai60b** (each has one), ideally with another root line or
   recipe; and for tai50b/tai60b a second region family (done only for tai35b/40b).
2. **A clean timing run** for wil50 (three coordinators, 3 h 56 min dead, a degraded day, restarted firings) and
   tai60b (relaunch on another commit): uninterrupted, one commit, on-demand or with interruptions reported.
3. **Dollar cost per run**: nothing recorded beyond three hourly Spot prices; needs the AWS bill by run tag
   (`qap-phase1=RUN`) or instance-hours x price from the group's activity history.
4. **Worker counts over time** (the 2000 paper's Figure 5.5 and "average / maximum workers"): only slots and the
   busy fraction are recorded; instance-hours per run are not.
5. **CPU normalized to one machine**, with a stated benchmark, across c7a/m7a/r7a, M2 Pro and the cloud Xeons;
   and CPU lost to reclaimed or abandoned attempts.
6. **Per-level tables in paper form**: branched nodes per level and a fathom fraction that cannot exceed 1 (the
   `popped` nodes); whether `popped` nodes are counted among a level's "nodes".
   The traces for tho40-261122, wil50-261126 and tho40-b are not in git (S3 export only). (That the header's
   "DNN fathomed" is the first solve's and the cut phase's fathoms are in addition is confirmed by the sums in 2.)
7. **The optimal permutations found** by each run (the store's incumbent) are not in the repository; nor is
   wil50's second permutation of value 48,816, nor whether the run's solution is `wil50.sln`, its exchange, or an
   image under the grid's symmetry. A count of optimal solutions is not available from an incumbent + 2 search.
8. **A write-up of wil50's solve** (the tho40, tai50b, tai60b sections of `docs/next_runs.md` have no wil50
   counterpart).
9. **Path checks with the exact run recipes** `tho40c_sb.par` and `wil50_d2r10_g150xl2_sb.par`, and any guided
   path check for tai50b and tai60b (needs `dive.py`'s no-symmetry mode).
10. **Tree-completeness records** (orphans / duplicates / missing units, export manifests) committed for
    tho40-261122, tai60b-261117 and the sko42 runs; the 3,269,975 against 3,269,588 node count for wil50 explained.
11. **nug30, tho30, kra30b, kra32 from optimum + 2** (as the 2000 run), through the coordinator, on the c7a
    reference core, with the current default recipe; nug27 and nug28 on the current recipe.
12. **The 2002 paper's figures** for tho30 and kra32 (and nug30's incumbent of 6,126): the paper is not in the
    repository and the repo's tho30 figure is marked unverified. The thesis's two nug30 CPU totals (218,823,577 in
    Table 5.7, 218,366,867 in Table 5.2) need a choice.
13. **The solver's diff between a run's launch commit and its relaunch commits** (wil50: 28177ac8 / 125ff0f7 /
    2b81342a; tai60b: 316361fc / 8df95737), to state that the bound code was unchanged.
14. **sko49**: the estimate run's result (launched Dec 3 Pacific) and the solve itself.
15. **QAPLIB's current status page** read directly, for the "previously open" claims.
16. Strong branching's contribution on tho40 and wil50 (never run without it on the same recipe), if the paper
    attributes any speed-up to it.

---

## Appendix A. Per-level tables from the run records

Copied by script from `infra/phase1/runs/RUN/results.txt`, columns unchanged: the "level nodes %fathom %c.elim time"
table (thesis Table 5.12's layout), then "DNN bound by level" (nodes, %fathom, %gaveup, time), "Cut phase by level"
(nodes, %fathom, time) and "Fathoms by cause" (qpb, dnn, cuts, popped). Times are CPU seconds of the run's
machine. "-" = the section has no row for that level.


### A.1 wil50-261126 (EPYC 9R14 cores)

Source: `infra/phase1/runs/wil50-261126/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 1.57 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 15 | 0.0000 | 0.0000 | 387557.81 | 15 | 0.0000 | 1.0000 | 2549.69 | 15 | 0.0000 | 19277.26 | 0 | 0 | 0 | 0 |
| 2 | 635 | 0.6520 | 0.0000 | 232065.06 | 635 | 0.4000 | 0.6000 | 60617.12 | 381 | 0.4199 | 170027.55 | 0 | 254 | 160 | 0 |
| 3 | 10448 | 0.7355 | 0.0000 | 2241239.45 | 10448 | 0.6147 | 0.3853 | 587729.42 | 4026 | 0.3135 | 1649602.03 | 0 | 6422 | 1262 | 0 |
| 4 | 129528 | 0.9172 | 0.0000 | 10119967.30 | 129528 | 0.8399 | 0.1601 | 3956943.74 | 20731 | 0.4827 | 6129117.20 | 0 | 108797 | 10006 | 0 |
| 5 | 493230 | 0.9639 | 0.0000 | 22255022.45 | 493230 | 0.9037 | 0.0963 | 11214843.98 | 47495 | 0.6252 | 10946181.66 | 0 | 445735 | 29694 | 0 |
| 6 | 801045 | 0.9756 | 0.0000 | 27333647.88 | 801045 | 0.9188 | 0.0812 | 14982114.87 | 65084 | 0.6996 | 12213984.42 | 0 | 735961 | 45532 | 0 |
| 7 | 860244 | 0.9838 | 0.0000 | 24479449.40 | 860244 | 0.9260 | 0.0740 | 14409728.18 | 63665 | 0.7805 | 9937739.58 | 0 | 796579 | 49688 | 44 |
| 8 | 600899 | 0.9898 | 0.0000 | 14054359.80 | 600899 | 0.9319 | 0.0681 | 8753870.95 | 40932 | 0.8477 | 5214321.83 | 0 | 559967 | 34698 | 112 |
| 9 | 261786 | 0.9926 | 0.0000 | 5360243.94 | 261786 | 0.9291 | 0.0709 | 3344381.55 | 18570 | 0.8929 | 1982006.23 | 0 | 243216 | 16582 | 42 |
| 10 | 81472 | 0.9935 | 0.0000 | 1476674.65 | 81472 | 0.9243 | 0.0757 | 893818.78 | 6168 | 0.9077 | 573156.37 | 0 | 75304 | 5599 | 36 |
| 11 | 22693 | 0.9970 | 0.0000 | 379244.52 | 22693 | 0.9168 | 0.0832 | 222948.00 | 1889 | 0.9285 | 153997.30 | 0 | 20804 | 1754 | 67 |
| 12 | 5265 | 0.9947 | 0.0000 | 77209.97 | 5265 | 0.9214 | 0.0786 | 45821.09 | 414 | 0.9324 | 30902.77 | 0 | 4851 | 386 | 0 |
| 13 | 1064 | 0.9850 | 0.0000 | 14711.39 | 1064 | 0.9117 | 0.0883 | 8062.85 | 94 | 0.8298 | 6561.92 | 0 | 970 | 78 | 0 |
| 14 | 592 | 0.9882 | 0.0000 | 6649.46 | 592 | 0.9122 | 0.0878 | 3464.83 | 52 | 0.8654 | 3139.42 | 0 | 540 | 45 | 0 |
| 15 | 252 | 0.9921 | 0.0000 | 2498.77 | 252 | 0.9127 | 0.0873 | 1319.22 | 22 | 0.9091 | 1163.03 | 0 | 230 | 20 | 0 |
| 16 | 70 | 0.9857 | 0.0000 | 462.47 | 70 | 0.9286 | 0.0714 | 302.70 | 5 | 0.8000 | 155.40 | 0 | 65 | 4 | 0 |
| 17 | 34 | 0.9706 | 0.0000 | 254.80 | 34 | 0.9412 | 0.0588 | 149.61 | 2 | 0.5000 | 102.97 | 0 | 32 | 1 | 0 |
| 18 | 33 | 0.9697 | 0.0000 | 164.82 | 33 | 0.9091 | 0.0909 | 108.12 | 3 | 0.6667 | 54.53 | 0 | 30 | 2 | 0 |
| 19 | 32 | 0.9688 | 0.0000 | 140.28 | 32 | 0.9688 | 0.0312 | 85.19 | 1 | 0.0000 | 53.56 | 0 | 31 | 0 | 0 |
| 20 | 31 | 0.9677 | 0.0000 | 129.78 | 31 | 0.9677 | 0.0323 | 80.31 | 1 | 0.0000 | 48.30 | 0 | 30 | 0 | 0 |
| 21 | 30 | 0.9667 | 0.0000 | 106.02 | 30 | 0.9667 | 0.0333 | 74.77 | 1 | 0.0000 | 30.23 | 0 | 29 | 0 | 0 |
| 22 | 29 | 0.9655 | 0.0357 | 75.76 | 29 | 0.9655 | 0.0345 | 53.78 | 1 | 0.0000 | 21.07 | 0 | 28 | 0 | 0 |
| 23 | 27 | 0.9630 | 0.0000 | 71.29 | 27 | 0.9630 | 0.0370 | 53.07 | 1 | 0.0000 | 17.69 | 0 | 26 | 0 | 0 |
| 24 | 27 | 0.9630 | 0.0000 | 92.80 | 27 | 0.9630 | 0.0370 | 50.54 | 1 | 0.0000 | 41.73 | 0 | 26 | 0 | 0 |
| 25 | 10 | 2.5000 | 0.0000 | 51.72 | 10 | 0.9000 | 0.1000 | 24.75 | 1 | 0.0000 | 26.78 | 0 | 9 | 0 | 16 |
| 26 | 1 | 24.0000 | 0.0000 | 27.83 | 1 | 0.0000 | 1.0000 | 4.80 | 1 | 0.0000 | 22.97 | 0 | 0 | 0 | 24 |
| 27 | 18 | 1.2778 | 0.1304 | 32.45 | 17 | 0.9412 | 0.0588 | 16.78 | 1 | 0.0000 | 15.41 | 1 | 16 | 0 | 6 |
| 28 | 10 | 1.9000 | 0.2273 | 21.36 | 10 | 0.9000 | 0.1000 | 9.88 | 1 | 0.0000 | 11.36 | 0 | 9 | 0 | 10 |
| 29 | 8 | 2.0000 | 0.1905 | 14.98 | 7 | 0.8571 | 0.1429 | 5.96 | 1 | 0.0000 | 8.92 | 1 | 6 | 0 | 9 |
| 30 | 17 | 0.9412 | 0.3500 | 15.06 | 14 | 0.9286 | 0.0714 | 6.57 | 1 | 0.0000 | 8.35 | 3 | 13 | 0 | 0 |
| 31 | 10 | 1.2000 | 0.4737 | 11.17 | 10 | 0.9000 | 0.1000 | 4.76 | 1 | 0.0000 | 6.29 | 0 | 9 | 0 | 3 |
| 32 | 1 | 9.0000 | 0.5000 | 6.88 | 1 | 0.0000 | 1.0000 | 1.79 | 1 | 0.0000 | 5.07 | 0 | 0 | 0 | 9 |
| 33 | 7 | 1.1429 | 0.5882 | 5.64 | 7 | 0.8571 | 0.1429 | 2.07 | 1 | 0.0000 | 3.49 | 0 | 6 | 0 | 2 |
| 34 | 5 | 1.2000 | 0.6875 | 4.58 | 5 | 0.8000 | 0.2000 | 1.73 | 1 | 0.0000 | 2.80 | 0 | 4 | 0 | 2 |
| 35 | 4 | 1.0000 | 0.8667 | 3.16 | 4 | 0.7500 | 0.2500 | 0.92 | 1 | 0.0000 | 2.21 | 0 | 3 | 0 | 1 |
| 36 | 1 | 1.0000 | 0.7143 | 1.97 | 1 | 0.0000 | 1.0000 | 0.53 | 1 | 0.0000 | 1.43 | 0 | 0 | 0 | 1 |
| 37 | 3 | 1.0000 | 0.8462 | 1.40 | 2 | 0.5000 | 0.5000 | 0.39 | 1 | 0.0000 | 1.00 | 1 | 1 | 0 | 1 |
| 38 | 2 | 0.5000 | 0.7500 | 0.89 | 1 | 0.0000 | 1.0000 | 0.25 | 1 | 0.0000 | 0.63 | 1 | 0 | 0 | 0 |
| 39 | 1 | 2.0000 | 0.9091 | 0.63 | 1 | 0.0000 | 1.0000 | 0.18 | 1 | 0.0000 | 0.44 | 0 | 0 | 0 | 2 |
| 40 | 1 | 0.0000 | 0.9000 | 0.42 | 1 | 0.0000 | 1.0000 | 0.11 | 1 | 0.0000 | 0.30 | 0 | 0 | 0 | 0 |
| 41 | 1 | 0.0000 | 0.8889 | 0.31 | 1 | 0.0000 | 1.0000 | 0.10 | 1 | 0.0000 | 0.20 | 0 | 0 | 0 | 0 |
| 42 | 1 | 0.0000 | 0.8750 | 0.19 | 1 | 0.0000 | 1.0000 | 0.06 | 1 | 0.0000 | 0.13 | 0 | 0 | 0 | 0 |
| 43 | 1 | 0.0000 | 0.8571 | 0.18 | 1 | 0.0000 | 1.0000 | 0.03 | 1 | 0.0000 | 0.15 | 0 | 0 | 0 | 0 |
| 44 | 1 | 0.0000 | 0.8333 | 0.08 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.05 | 0 | 0 | 0 | 0 |
| 45 | 1 | 0.0000 | 0.8000 | 0.05 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.03 | 0 | 0 | 0 | 0 |
| 46 | 1 | 0.0000 | 0.7500 | 0.03 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.02 | 0 | 0 | 0 | 0 |
| 47 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Strong branching by level (level, nodes, solves, iterations, time s): 1 15 4080 548621 365728.87

Column sums of "Fathoms by cause" [arithmetic]: qpb 7, dnn 3,000,003, cuts 195,511, popped 387; sum 3,195,908. Sum of the nodes column: 3,269,588.

### A.2 tho40-261122 (EPYC 9R14 cores)

Source: `infra/phase1/runs/tho40-261122/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 12309.74 | 1 | 0.0000 | 1.0000 | 42.97 | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 12 | 0.0000 | 0.0000 | 66001.30 | 12 | 0.0000 | 1.0000 | 244.79 | 12 | 0.0000 | 7600.69 | 0 | 0 | 0 | 0 |
| 2 | 404 | 0.1931 | 0.0000 | 82640.95 | 404 | 0.0594 | 0.9406 | 8507.34 | 380 | 0.1421 | 74061.66 | 0 | 24 | 54 | 0 |
| 3 | 12004 | 0.7273 | 0.0000 | 751051.73 | 12004 | 0.5426 | 0.4574 | 173588.10 | 5491 | 0.4038 | 576258.60 | 0 | 6513 | 2217 | 0 |
| 4 | 120306 | 0.9000 | 0.0000 | 3088452.98 | 120306 | 0.7775 | 0.2225 | 1148001.02 | 26774 | 0.5506 | 1931727.36 | 0 | 93532 | 14742 | 0 |
| 5 | 432512 | 0.9515 | 0.0000 | 6121071.18 | 432512 | 0.8727 | 0.1273 | 3027873.67 | 55065 | 0.6194 | 3067636.10 | 0 | 377447 | 34107 | 0 |
| 6 | 733386 | 0.9707 | 0.0000 | 6829961.13 | 733386 | 0.9128 | 0.0872 | 3958111.32 | 63936 | 0.6642 | 2836760.41 | 0 | 669450 | 42469 | 0 |
| 7 | 729878 | 0.9825 | 0.0000 | 4699645.97 | 729878 | 0.9407 | 0.0593 | 3121777.08 | 43280 | 0.7048 | 1550873.70 | 0 | 686598 | 30503 | 0 |
| 8 | 421641 | 0.9867 | 0.0000 | 1953482.44 | 421641 | 0.9523 | 0.0477 | 1376790.58 | 20132 | 0.7205 | 562236.55 | 0 | 401509 | 14505 | 0 |
| 9 | 180064 | 0.9889 | 0.0000 | 643289.38 | 180064 | 0.9587 | 0.0413 | 474082.72 | 7443 | 0.7306 | 164769.21 | 0 | 172621 | 5438 | 0 |
| 10 | 62155 | 0.9894 | 0.0000 | 163045.09 | 62155 | 0.9643 | 0.0357 | 124351.94 | 2217 | 0.7041 | 37387.15 | 0 | 59938 | 1561 | 0 |
| 11 | 19680 | 0.9893 | 0.0000 | 38026.93 | 19680 | 0.9676 | 0.0324 | 29298.68 | 637 | 0.6703 | 8378.99 | 0 | 19043 | 427 | 0 |
| 12 | 6090 | 0.9900 | 0.0000 | 8546.15 | 6090 | 0.9726 | 0.0274 | 6806.78 | 167 | 0.6347 | 1644.43 | 0 | 5923 | 106 | 0 |
| 13 | 1708 | 0.9924 | 0.0000 | 2130.97 | 1708 | 0.9649 | 0.0351 | 1699.80 | 60 | 0.7833 | 406.36 | 0 | 1648 | 47 | 0 |
| 14 | 351 | 0.9829 | 0.0000 | 418.24 | 351 | 0.9544 | 0.0456 | 275.43 | 16 | 0.6250 | 138.09 | 0 | 335 | 10 | 0 |
| 15 | 149 | 1.0403 | 0.0000 | 148.57 | 149 | 0.9664 | 0.0336 | 93.09 | 5 | 0.8000 | 53.75 | 0 | 144 | 4 | 7 |
| 16 | 1 | 24.0000 | 0.0000 | 14.88 | 1 | 0.0000 | 1.0000 | 3.04 | 1 | 0.0000 | 11.77 | 0 | 0 | 0 | 24 |
| 17 | 23 | 1.0000 | 0.0000 | 29.79 | 23 | 0.9565 | 0.0435 | 16.20 | 1 | 0.0000 | 13.06 | 0 | 22 | 0 | 1 |
| 18 | 7 | 3.1429 | 0.1364 | 16.10 | 7 | 0.8571 | 0.1429 | 5.57 | 1 | 0.0000 | 10.38 | 0 | 6 | 0 | 16 |
| 19 | 1 | 18.0000 | 0.0476 | 11.21 | 1 | 0.0000 | 1.0000 | 2.89 | 1 | 0.0000 | 8.27 | 0 | 0 | 0 | 18 |
| 20 | 2 | 9.5000 | 0.1000 | 8.66 | 2 | 0.5000 | 0.5000 | 2.26 | 1 | 0.0000 | 6.35 | 0 | 1 | 0 | 18 |
| 21 | 15 | 1.1333 | 0.3158 | 10.14 | 14 | 0.9286 | 0.0714 | 5.09 | 1 | 0.0000 | 4.88 | 1 | 13 | 0 | 3 |
| 22 | 3 | 4.0000 | 0.5000 | 5.45 | 2 | 0.5000 | 0.5000 | 1.70 | 1 | 0.0000 | 3.71 | 1 | 1 | 0 | 10 |
| 23 | 6 | 1.3333 | 0.6471 | 4.68 | 6 | 0.8333 | 0.1667 | 1.75 | 1 | 0.0000 | 2.88 | 0 | 5 | 0 | 3 |
| 24 | 5 | 1.0000 | 0.9375 | 3.48 | 4 | 0.7500 | 0.2500 | 1.24 | 1 | 0.0000 | 2.21 | 1 | 3 | 0 | 1 |
| 25 | 1 | 0.0000 | 0.7333 | 2.36 | 1 | 0.0000 | 1.0000 | 0.71 | 1 | 0.0000 | 1.64 | 0 | 0 | 0 | 0 |
| 26 | 4 | 0.7500 | 0.8571 | 1.81 | 4 | 0.7500 | 0.2500 | 0.64 | 1 | 0.0000 | 1.15 | 0 | 3 | 0 | 0 |
| 27 | 2 | 0.5000 | 0.6923 | 1.20 | 1 | 0.0000 | 1.0000 | 0.39 | 1 | 0.0000 | 0.80 | 1 | 0 | 0 | 0 |
| 28 | 4 | 0.7500 | 0.9167 | 0.83 | 2 | 0.5000 | 0.5000 | 0.28 | 1 | 0.0000 | 0.54 | 2 | 1 | 0 | 0 |
| 29 | 1 | 0.0000 | 0.9091 | 0.58 | 1 | 0.0000 | 1.0000 | 0.19 | 1 | 0.0000 | 0.39 | 0 | 0 | 0 | 0 |
| 30 | 1 | 0.0000 | 0.9000 | 0.38 | 1 | 0.0000 | 1.0000 | 0.12 | 1 | 0.0000 | 0.26 | 0 | 0 | 0 | 0 |
| 31 | 1 | 0.0000 | 0.8889 | 0.25 | 1 | 0.0000 | 1.0000 | 0.08 | 1 | 0.0000 | 0.17 | 0 | 0 | 0 | 0 |
| 32 | 1 | 0.0000 | 0.8750 | 0.16 | 1 | 0.0000 | 1.0000 | 0.05 | 1 | 0.0000 | 0.11 | 0 | 0 | 0 | 0 |
| 33 | 1 | 0.0000 | 0.8571 | 0.11 | 1 | 0.0000 | 1.0000 | 0.04 | 1 | 0.0000 | 0.07 | 0 | 0 | 0 | 0 |
| 34 | 1 | 0.0000 | 0.8333 | 0.07 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.04 | 0 | 0 | 0 | 0 |
| 35 | 1 | 0.0000 | 0.8000 | 0.04 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.03 | 0 | 0 | 0 | 0 |
| 36 | 1 | 0.0000 | 0.7500 | 0.03 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.02 | 0 | 0 | 0 | 0 |
| 37 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Strong branching by level (level, nodes, solves, iterations, time s): 0 1 480 72000 12266.10; 1 12 2736 406570 58155.29

Column sums of "Fathoms by cause" [arithmetic]: qpb 6, dnn 2,494,780, cuts 146,190, popped 101; sum 2,641,077. Sum of the nodes column: 2,720,424.

### A.3 tai60b-261117 (m7a.16xlarge)

Source: `infra/phase1/runs/tai60b-261117/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 5344.15 | 1 | 0.0000 | 1.0000 | 659.73 | 1 | 0.0000 | 4676.19 | 0 | 0 | 0 | 0 |
| 1 | 60 | 0.9167 | 0.0000 | 11452.92 | 60 | 0.8500 | 0.1500 | 4182.30 | 9 | 0.4444 | 7225.54 | 0 | 51 | 4 | 0 |
| 2 | 295 | 0.9864 | 0.0000 | 17146.41 | 295 | 0.9729 | 0.0271 | 10956.35 | 8 | 0.5000 | 5994.80 | 0 | 287 | 4 | 0 |
| 3 | 232 | 0.9483 | 0.0000 | 30193.16 | 232 | 0.8707 | 0.1293 | 14019.15 | 30 | 0.6000 | 16008.46 | 0 | 202 | 18 | 0 |
| 4 | 684 | 0.9415 | 0.0000 | 125349.35 | 684 | 0.8538 | 0.1462 | 48706.65 | 100 | 0.6000 | 75906.55 | 0 | 584 | 60 | 0 |
| 5 | 2240 | 0.9638 | 0.0000 | 316909.42 | 2240 | 0.9009 | 0.0991 | 125456.24 | 222 | 0.6351 | 188960.38 | 0 | 2018 | 141 | 0 |
| 6 | 4455 | 0.9814 | 0.0000 | 387456.46 | 4455 | 0.9439 | 0.0561 | 188024.31 | 250 | 0.6680 | 194433.84 | 0 | 4205 | 167 | 0 |
| 7 | 4482 | 0.9784 | 0.0000 | 350423.94 | 4482 | 0.9514 | 0.0486 | 176856.22 | 218 | 0.5550 | 168711.48 | 0 | 4264 | 121 | 0 |
| 8 | 5141 | 0.9350 | 0.0000 | 655509.00 | 5141 | 0.8889 | 0.1111 | 193192.88 | 571 | 0.4151 | 457051.50 | 0 | 4570 | 237 | 0 |
| 9 | 17368 | 0.9657 | 0.0000 | 1677381.67 | 17368 | 0.9040 | 0.0960 | 637241.86 | 1667 | 0.6431 | 1023326.08 | 0 | 15701 | 1072 | 0 |
| 10 | 30345 | 0.9719 | 0.0000 | 2301727.72 | 30345 | 0.9178 | 0.0822 | 901114.77 | 2495 | 0.6577 | 1373608.98 | 0 | 27850 | 1641 | 0 |
| 11 | 42700 | 0.9881 | 0.0000 | 2130919.59 | 42700 | 0.9496 | 0.0504 | 1092255.98 | 2151 | 0.7634 | 1002384.91 | 0 | 40549 | 1642 | 0 |
| 12 | 24941 | 0.9814 | 0.0000 | 1019170.79 | 24941 | 0.9487 | 0.0513 | 428035.43 | 1280 | 0.6383 | 570228.83 | 0 | 23661 | 817 | 0 |
| 13 | 22224 | 0.9821 | 0.0000 | 744415.18 | 22224 | 0.9535 | 0.0465 | 328923.50 | 1034 | 0.6161 | 399480.35 | 0 | 21190 | 637 | 0 |
| 14 | 18659 | 0.9782 | 0.0000 | 499253.15 | 18659 | 0.9649 | 0.0351 | 215852.87 | 655 | 0.3802 | 271134.39 | 0 | 18004 | 249 | 0 |
| 15 | 18676 | 0.9898 | 0.0000 | 323403.91 | 18676 | 0.9768 | 0.0232 | 174935.91 | 433 | 0.5612 | 137836.78 | 0 | 18243 | 243 | 0 |
| 16 | 8550 | 0.9757 | 0.0000 | 171432.17 | 8549 | 0.9639 | 0.0361 | 65100.05 | 309 | 0.3269 | 102156.19 | 1 | 8240 | 101 | 0 |
| 17 | 9152 | 0.9733 | 0.0000 | 161248.96 | 8740 | 0.9589 | 0.0411 | 49096.28 | 359 | 0.3203 | 108167.06 | 412 | 8381 | 115 | 0 |
| 18 | 10492 | 0.9908 | 0.0000 | 79405.04 | 7481 | 0.9755 | 0.0245 | 32247.76 | 183 | 0.4699 | 43933.25 | 3011 | 7298 | 86 | 0 |
| 19 | 4074 | 0.9310 | 0.0000 | 146939.36 | 4074 | 0.9011 | 0.0989 | 49377.60 | 403 | 0.3027 | 96054.46 | 0 | 3671 | 122 | 0 |
| 20 | 11521 | 0.9445 | 0.0000 | 359147.29 | 11521 | 0.8930 | 0.1070 | 107705.22 | 1233 | 0.4818 | 247714.34 | 0 | 10288 | 594 | 0 |
| 21 | 25560 | 0.9624 | 0.0000 | 599723.40 | 25560 | 0.9012 | 0.0988 | 187571.56 | 2526 | 0.6192 | 404322.60 | 0 | 23034 | 1564 | 0 |
| 22 | 37518 | 0.9885 | 0.0000 | 565794.89 | 37518 | 0.9308 | 0.0692 | 268446.62 | 2595 | 0.8343 | 287279.63 | 0 | 34923 | 2165 | 0 |
| 23 | 16340 | 0.9939 | 0.0000 | 160977.97 | 16340 | 0.9532 | 0.0468 | 89888.78 | 765 | 0.8693 | 67194.76 | 0 | 15575 | 665 | 0 |
| 24 | 3700 | 0.9897 | 0.0000 | 36643.47 | 3700 | 0.9281 | 0.0719 | 18463.11 | 266 | 0.8571 | 17372.00 | 0 | 3434 | 228 | 0 |
| 25 | 1368 | 0.9715 | 0.0000 | 15172.34 | 1368 | 0.9203 | 0.0797 | 5686.15 | 109 | 0.6422 | 9262.93 | 0 | 1259 | 70 | 0 |
| 26 | 1365 | 0.9758 | 0.0000 | 12703.45 | 1365 | 0.9333 | 0.0667 | 4703.00 | 91 | 0.6374 | 7815.36 | 0 | 1274 | 58 | 0 |
| 27 | 1122 | 0.9679 | 0.0000 | 13057.21 | 1122 | 0.9002 | 0.0998 | 3691.31 | 112 | 0.6786 | 9247.62 | 0 | 1010 | 76 | 0 |
| 28 | 1188 | 0.9832 | 0.0000 | 7982.46 | 1188 | 0.9537 | 0.0463 | 3111.73 | 55 | 0.6364 | 4771.24 | 0 | 1133 | 35 | 0 |
| 29 | 640 | 0.9781 | 0.0000 | 3364.88 | 640 | 0.9516 | 0.0484 | 1376.68 | 31 | 0.5484 | 1947.44 | 0 | 609 | 17 | 0 |
| 30 | 434 | 0.9700 | 0.0000 | 2426.78 | 434 | 0.9424 | 0.0576 | 752.97 | 25 | 0.4800 | 1651.56 | 0 | 409 | 12 | 0 |
| 31 | 390 | 0.9641 | 0.0000 | 2639.26 | 390 | 0.9487 | 0.0513 | 683.45 | 20 | 0.3000 | 1938.24 | 0 | 370 | 6 | 0 |
| 32 | 406 | 0.9507 | 0.0000 | 3387.42 | 406 | 0.9286 | 0.0714 | 728.53 | 29 | 0.3103 | 2640.26 | 0 | 377 | 9 | 0 |
| 33 | 560 | 0.9679 | 0.0000 | 2334.22 | 560 | 0.9500 | 0.0500 | 651.59 | 28 | 0.3571 | 1662.23 | 0 | 532 | 10 | 0 |
| 34 | 486 | 0.9753 | 0.0000 | 1535.36 | 486 | 0.9588 | 0.0412 | 494.40 | 20 | 0.4000 | 1026.87 | 0 | 466 | 8 | 0 |
| 35 | 312 | 0.9647 | 0.0000 | 824.28 | 312 | 0.9615 | 0.0385 | 214.84 | 12 | 0.0833 | 602.00 | 0 | 300 | 1 | 0 |
| 36 | 275 | 0.9600 | 0.0000 | 598.56 | 275 | 0.9600 | 0.0400 | 157.49 | 11 | 0.0000 | 435.10 | 0 | 264 | 0 | 0 |
| 37 | 264 | 0.8523 | 0.0000 | 1723.67 | 154 | 0.5260 | 0.4740 | 177.99 | 73 | 0.4658 | 1541.45 | 110 | 81 | 34 | 0 |
| 38 | 897 | 0.9677 | 0.0000 | 1792.25 | 368 | 0.6277 | 0.3723 | 360.51 | 137 | 0.7883 | 1424.84 | 529 | 231 | 108 | 0 |
| 39 | 638 | 0.9828 | 0.0000 | 445.23 | 202 | 0.8416 | 0.1584 | 142.19 | 32 | 0.6562 | 300.05 | 436 | 170 | 21 | 0 |
| 40 | 231 | 0.9567 | 0.0000 | 215.98 | 176 | 0.9375 | 0.0625 | 57.60 | 11 | 0.0909 | 156.28 | 55 | 165 | 1 | 0 |
| 41 | 200 | 0.9550 | 0.0000 | 171.06 | 50 | 0.7400 | 0.2600 | 26.73 | 13 | 0.3077 | 143.75 | 150 | 37 | 4 | 0 |
| 42 | 171 | 0.9532 | 0.0000 | 102.21 | 142 | 0.9437 | 0.0563 | 20.34 | 8 | 0.0000 | 80.55 | 29 | 134 | 0 | 0 |
| 43 | 144 | 0.9444 | 0.0000 | 70.38 | 76 | 0.8947 | 0.1053 | 8.78 | 8 | 0.0000 | 60.96 | 68 | 68 | 0 | 0 |
| 44 | 136 | 0.9412 | 0.0000 | 52.73 | 90 | 0.9111 | 0.0889 | 7.55 | 8 | 0.0000 | 44.48 | 46 | 82 | 0 | 0 |
| 45 | 128 | 0.9375 | 0.2667 | 37.00 | 64 | 0.8750 | 0.1250 | 3.82 | 8 | 0.0000 | 32.78 | 64 | 56 | 0 | 0 |
| 46 | 88 | 0.8977 | 0.7143 | 43.48 | 80 | 0.8000 | 0.2000 | 5.36 | 16 | 0.4375 | 37.71 | 8 | 64 | 7 | 0 |
| 47 | 36 | 0.6111 | 0.3736 | 35.73 | 36 | 0.5833 | 0.4167 | 4.82 | 15 | 0.0667 | 30.73 | 0 | 21 | 1 | 0 |
| 48 | 114 | 0.9035 | 0.4545 | 24.29 | 36 | 0.6389 | 0.3611 | 2.56 | 13 | 0.1538 | 21.58 | 78 | 23 | 2 | 0 |
| 49 | 72 | 0.8889 | 0.4545 | 12.00 | 26 | 0.6923 | 0.3077 | 1.52 | 8 | 0.0000 | 10.40 | 46 | 18 | 0 | 0 |
| 50 | 48 | 0.8542 | 0.8000 | 6.81 | 16 | 0.5000 | 0.5000 | 0.53 | 8 | 0.1250 | 6.25 | 32 | 8 | 1 | 0 |
| 51 | 14 | 0.9286 | 0.4444 | 0.79 | 7 | 0.0000 | 1.0000 | 0.13 | 7 | 0.8571 | 0.65 | 7 | 0 | 6 | 0 |
| 52 | 5 | 0.8000 | 0.3750 | 0.41 | 1 | 0.0000 | 1.0000 | 0.04 | 1 | 0.0000 | 0.38 | 4 | 0 | 0 | 0 |
| 53 | 3 | 1.3333 | 0.5714 | 0.27 | 1 | 0.0000 | 1.0000 | 0.03 | 1 | 0.0000 | 0.24 | 2 | 0 | 0 | 2 |
| 54 | 1 | 2.0000 | 0.8333 | 0.16 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.15 | 0 | 0 | 0 | 2 |
| 55 | 1 | 0.0000 | 0.6000 | 0.10 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.09 | 0 | 0 | 0 | 0 |
| 56 | 1 | 1.0000 | 0.7500 | 0.08 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.06 | 0 | 0 | 0 | 1 |
| 57 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Column sums of "Fathoms by cause" [arithmetic]: qpb 5,088, dnn 305,384, cuts 13,180, popped 5; sum 323,657. Sum of the nodes column: 331,149.

### A.4 tai50b-261116 (c7a.16xlarge; rule 2 at the bottom)

Source: `infra/phase1/runs/tai50b-261116/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 4286.17 | 1 | 0.0000 | 1.0000 | 272.94 | 1 | 0.0000 | 4006.33 | 0 | 0 | 0 | 0 |
| 1 | 50 | 0.8000 | 0.0000 | 27414.87 | 50 | 0.3200 | 0.6800 | 4469.63 | 34 | 0.7059 | 22916.41 | 0 | 16 | 24 | 0 |
| 2 | 490 | 0.9755 | 0.0000 | 72105.43 | 490 | 0.8735 | 0.1265 | 32216.24 | 62 | 0.8065 | 39679.87 | 0 | 428 | 50 | 0 |
| 3 | 576 | 0.9896 | 0.0000 | 30513.39 | 576 | 0.9722 | 0.0278 | 21518.12 | 16 | 0.6250 | 8765.96 | 0 | 560 | 10 | 0 |
| 4 | 282 | 0.9397 | 0.0000 | 71518.55 | 282 | 0.7092 | 0.2908 | 22877.50 | 82 | 0.7927 | 48520.20 | 0 | 200 | 65 | 0 |
| 5 | 782 | 0.9821 | 0.0000 | 64429.83 | 782 | 0.9373 | 0.0627 | 30824.10 | 49 | 0.7143 | 33269.05 | 0 | 733 | 35 | 0 |
| 6 | 630 | 0.9825 | 0.0000 | 40206.86 | 630 | 0.9381 | 0.0619 | 18597.26 | 39 | 0.7179 | 21347.67 | 0 | 591 | 28 | 0 |
| 7 | 484 | 0.9793 | 0.0000 | 25054.76 | 484 | 0.9421 | 0.0579 | 11442.10 | 28 | 0.6429 | 13425.23 | 0 | 456 | 18 | 0 |
| 8 | 430 | 0.9721 | 0.0000 | 19445.10 | 430 | 0.9326 | 0.0674 | 6791.44 | 29 | 0.5862 | 12505.36 | 0 | 401 | 17 | 0 |
| 9 | 504 | 0.9722 | 0.0000 | 21351.48 | 504 | 0.9405 | 0.0595 | 8485.98 | 30 | 0.5333 | 12686.93 | 0 | 474 | 16 | 0 |
| 10 | 574 | 0.9443 | 0.0000 | 37891.35 | 574 | 0.8955 | 0.1045 | 11399.66 | 60 | 0.4667 | 26263.69 | 0 | 514 | 28 | 0 |
| 11 | 1280 | 0.9875 | 0.0000 | 32308.38 | 1280 | 0.9609 | 0.0391 | 14986.60 | 50 | 0.6800 | 16863.07 | 0 | 1230 | 34 | 0 |
| 12 | 624 | 0.9872 | 0.0000 | 7855.35 | 624 | 0.9792 | 0.0208 | 3629.08 | 13 | 0.3846 | 4048.63 | 0 | 611 | 5 | 0 |
| 13 | 304 | 0.9770 | 0.0000 | 7225.33 | 304 | 0.9539 | 0.0461 | 2875.78 | 14 | 0.5000 | 4290.95 | 0 | 290 | 7 | 0 |
| 14 | 259 | 0.9807 | 0.0000 | 4656.53 | 259 | 0.9498 | 0.0502 | 1941.10 | 13 | 0.6154 | 2681.42 | 0 | 246 | 8 | 0 |
| 15 | 180 | 0.9722 | 0.0000 | 3113.98 | 180 | 0.9611 | 0.0389 | 1083.89 | 7 | 0.2857 | 2011.83 | 0 | 173 | 2 | 0 |
| 16 | 175 | 0.9886 | 0.0000 | 2866.18 | 175 | 0.9600 | 0.0400 | 959.63 | 7 | 0.7143 | 1888.52 | 0 | 168 | 5 | 0 |
| 17 | 68 | 0.9853 | 0.0000 | 1079.91 | 68 | 0.9559 | 0.0441 | 247.16 | 3 | 0.6667 | 827.32 | 0 | 65 | 2 | 0 |
| 18 | 33 | 0.9394 | 0.0000 | 969.87 | 33 | 0.9394 | 0.0606 | 100.03 | 2 | 0.0000 | 867.40 | 0 | 31 | 0 | 0 |
| 19 | 64 | 0.9688 | 0.0000 | 963.13 | 64 | 0.9688 | 0.0312 | 174.47 | 2 | 0.0000 | 784.92 | 0 | 62 | 0 | 0 |
| 20 | 62 | 0.9839 | 0.0000 | 766.17 | 62 | 0.9677 | 0.0323 | 153.56 | 2 | 0.5000 | 609.51 | 0 | 60 | 1 | 0 |
| 21 | 30 | 0.9667 | 0.0000 | 297.22 | 30 | 0.9667 | 0.0333 | 58.29 | 1 | 0.0000 | 237.65 | 0 | 29 | 0 | 0 |
| 22 | 29 | 0.9655 | 0.0000 | 260.89 | 26 | 0.9615 | 0.0385 | 34.74 | 1 | 0.0000 | 225.05 | 3 | 25 | 0 | 0 |
| 23 | 28 | 0.9643 | 0.0000 | 221.15 | 25 | 0.9600 | 0.0400 | 25.58 | 1 | 0.0000 | 194.61 | 3 | 24 | 0 | 0 |
| 24 | 27 | 0.9630 | 0.0000 | 143.42 | 24 | 0.9583 | 0.0417 | 20.55 | 1 | 0.0000 | 122.06 | 3 | 23 | 0 | 0 |
| 25 | 26 | 0.9615 | 0.0000 | 133.55 | 19 | 0.9474 | 0.0526 | 12.41 | 1 | 0.0000 | 120.53 | 7 | 18 | 0 | 0 |
| 26 | 25 | 0.9600 | 0.0000 | 69.88 | 18 | 0.9444 | 0.0556 | 9.21 | 1 | 0.0000 | 60.21 | 7 | 17 | 0 | 0 |
| 27 | 24 | 0.9583 | 0.0000 | 88.01 | 24 | 0.9583 | 0.0417 | 11.53 | 1 | 0.0000 | 76.08 | 0 | 23 | 0 | 0 |
| 28 | 23 | 0.9565 | 0.0000 | 67.18 | 23 | 0.9565 | 0.0435 | 8.03 | 1 | 0.0000 | 58.77 | 0 | 22 | 0 | 0 |
| 29 | 22 | 0.9545 | 0.0000 | 57.87 | 22 | 0.9091 | 0.0909 | 6.83 | 2 | 0.5000 | 50.73 | 0 | 20 | 1 | 0 |
| 30 | 21 | 0.9524 | 0.0000 | 49.36 | 21 | 0.9524 | 0.0476 | 4.20 | 1 | 0.0000 | 44.88 | 0 | 20 | 0 | 0 |
| 31 | 20 | 0.9500 | 0.0000 | 34.90 | 20 | 0.9500 | 0.0500 | 3.47 | 1 | 0.0000 | 31.18 | 0 | 19 | 0 | 0 |
| 32 | 19 | 0.9474 | 0.2222 | 31.01 | 19 | 0.9474 | 0.0526 | 2.55 | 1 | 0.0000 | 28.28 | 0 | 18 | 0 | 0 |
| 33 | 14 | 0.9286 | 0.4706 | 22.75 | 10 | 0.9000 | 0.1000 | 1.48 | 1 | 0.0000 | 21.20 | 4 | 9 | 0 | 0 |
| 34 | 9 | 0.8889 | 0.5000 | 17.23 | 9 | 0.8889 | 0.1111 | 1.27 | 1 | 0.0000 | 15.90 | 0 | 8 | 0 | 0 |
| 35 | 8 | 0.8750 | 0.0000 | 13.53 | 8 | 0.8750 | 0.1250 | 1.02 | 1 | 0.0000 | 12.46 | 0 | 7 | 0 | 0 |
| 36 | 15 | 0.9333 | 0.5714 | 9.95 | 5 | 0.8000 | 0.2000 | 0.76 | 1 | 0.0000 | 9.16 | 10 | 4 | 0 | 0 |
| 37 | 6 | 0.8333 | 0.2308 | 7.34 | 4 | 0.7500 | 0.2500 | 0.66 | 1 | 0.0000 | 6.66 | 2 | 3 | 0 | 0 |
| 38 | 7 | 1.2857 | 0.6667 | 5.10 | 5 | 0.8000 | 0.2000 | 0.37 | 1 | 0.0000 | 4.71 | 2 | 4 | 0 | 3 |
| 39 | 2 | 1.5000 | 0.7273 | 3.78 | 2 | 0.5000 | 0.5000 | 0.45 | 1 | 0.0000 | 3.33 | 0 | 1 | 0 | 2 |
| 40 | 2 | 1.0000 | 0.8000 | 2.40 | 1 | 0.0000 | 1.0000 | 0.20 | 1 | 0.0000 | 2.19 | 1 | 0 | 0 | 1 |
| 41 | 1 | 1.0000 | 0.8889 | 1.49 | 1 | 0.0000 | 1.0000 | 0.09 | 1 | 0.0000 | 1.41 | 0 | 0 | 0 | 1 |
| 42 | 1 | 0.0000 | 0.8750 | 1.00 | 1 | 0.0000 | 1.0000 | 0.07 | 1 | 0.0000 | 0.93 | 0 | 0 | 0 | 0 |
| 43 | 1 | 0.0000 | 0.8571 | 0.63 | 1 | 0.0000 | 1.0000 | 0.04 | 1 | 0.0000 | 0.59 | 0 | 0 | 0 | 0 |
| 44 | 1 | 0.0000 | 0.6667 | 0.38 | 1 | 0.0000 | 1.0000 | 0.03 | 1 | 0.0000 | 0.35 | 0 | 0 | 0 | 0 |
| 45 | 1 | 1.0000 | 0.8000 | 0.24 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.22 | 0 | 0 | 0 | 1 |
| 46 | 1 | 0.0000 | 0.5000 | 0.16 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.15 | 0 | 0 | 0 | 0 |
| 47 | 1 | 1.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 1 |

Column sums of "Fathoms by cause" [arithmetic]: qpb 42, dnn 7,603, cuts 356, popped 9; sum 8,010. Sum of the nodes column: 8,216.

### A.5 tai50b-261202-r9 (best tai50b CPU on EC2)

Source: `infra/phase1/runs/tai50b-261202-r9/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 4273.68 | 1 | 0.0000 | 1.0000 | 272.70 | 1 | 0.0000 | 3999.20 | 0 | 0 | 0 | 0 |
| 1 | 50 | 0.8000 | 0.0000 | 26510.93 | 50 | 0.3200 | 0.6800 | 3896.82 | 34 | 0.7059 | 22588.98 | 0 | 16 | 24 | 0 |
| 2 | 490 | 0.9755 | 0.0000 | 67809.95 | 490 | 0.8735 | 0.1265 | 29980.87 | 62 | 0.8065 | 37652.31 | 0 | 428 | 50 | 0 |
| 3 | 576 | 0.9896 | 0.0000 | 28620.63 | 576 | 0.9722 | 0.0278 | 19938.50 | 16 | 0.6250 | 8493.40 | 0 | 560 | 10 | 0 |
| 4 | 282 | 0.9397 | 0.0000 | 66071.59 | 282 | 0.7092 | 0.2908 | 21332.62 | 82 | 0.7927 | 44629.92 | 0 | 200 | 65 | 0 |
| 5 | 782 | 0.9821 | 0.0000 | 58699.14 | 782 | 0.9373 | 0.0627 | 29076.99 | 49 | 0.7143 | 29311.70 | 0 | 733 | 35 | 0 |
| 6 | 630 | 0.9825 | 0.0000 | 34415.61 | 630 | 0.9381 | 0.0619 | 16310.86 | 39 | 0.7179 | 17886.32 | 0 | 591 | 28 | 0 |
| 7 | 484 | 0.9793 | 0.0000 | 22762.67 | 484 | 0.9421 | 0.0579 | 10139.63 | 28 | 0.6429 | 12460.33 | 0 | 456 | 18 | 0 |
| 8 | 430 | 0.9791 | 0.0000 | 17230.51 | 430 | 0.9465 | 0.0535 | 7909.68 | 23 | 0.6087 | 9170.00 | 0 | 407 | 14 | 0 |
| 9 | 378 | 0.9788 | 0.0000 | 10429.06 | 378 | 0.9524 | 0.0476 | 4510.95 | 18 | 0.5556 | 5798.99 | 0 | 360 | 10 | 0 |
| 10 | 328 | 0.9848 | 0.0000 | 7937.59 | 328 | 0.9482 | 0.0518 | 3171.12 | 17 | 0.7059 | 4691.53 | 0 | 311 | 12 | 0 |
| 11 | 200 | 0.9800 | 0.0000 | 5205.61 | 200 | 0.9600 | 0.0400 | 1544.18 | 8 | 0.5000 | 3624.48 | 0 | 192 | 4 | 0 |
| 12 | 156 | 0.9744 | 0.0000 | 3331.91 | 156 | 0.9679 | 0.0321 | 1105.65 | 5 | 0.2000 | 2201.99 | 0 | 151 | 1 | 0 |
| 13 | 152 | 0.9671 | 0.0000 | 2825.48 | 152 | 0.9671 | 0.0329 | 722.84 | 5 | 0.0000 | 2082.89 | 0 | 147 | 0 | 0 |
| 14 | 185 | 0.9730 | 0.0000 | 2675.34 | 185 | 0.9730 | 0.0270 | 885.94 | 5 | 0.0000 | 1768.87 | 0 | 180 | 0 | 0 |
| 15 | 180 | 0.9722 | 0.0057 | 3233.80 | 179 | 0.9497 | 0.0503 | 932.66 | 9 | 0.4444 | 2283.93 | 1 | 170 | 4 | 0 |
| 16 | 174 | 0.9713 | 0.0235 | 2974.04 | 173 | 0.9480 | 0.0520 | 823.35 | 9 | 0.4444 | 2134.18 | 1 | 164 | 4 | 0 |
| 17 | 166 | 0.9639 | 0.0909 | 2574.05 | 166 | 0.9578 | 0.0422 | 685.73 | 7 | 0.1429 | 1874.27 | 0 | 159 | 1 | 0 |
| 18 | 180 | 0.9778 | 0.2188 | 2205.72 | 178 | 0.9438 | 0.0562 | 695.49 | 10 | 0.6000 | 1498.05 | 2 | 168 | 6 | 0 |
| 19 | 100 | 0.9500 | 0.0903 | 1262.74 | 100 | 0.9300 | 0.0700 | 284.83 | 7 | 0.2857 | 971.93 | 0 | 93 | 2 | 0 |
| 20 | 141 | 0.9787 | 0.0889 | 823.76 | 127 | 0.9606 | 0.0394 | 230.01 | 5 | 0.4000 | 587.71 | 14 | 122 | 2 | 0 |
| 21 | 82 | 0.9634 | 0.1609 | 467.41 | 77 | 0.9610 | 0.0390 | 102.17 | 3 | 0.0000 | 361.80 | 5 | 74 | 0 | 0 |
| 22 | 73 | 0.9589 | 0.0000 | 384.83 | 67 | 0.9552 | 0.0448 | 97.20 | 3 | 0.0000 | 284.80 | 6 | 64 | 0 | 0 |
| 23 | 84 | 0.9762 | 0.1481 | 372.40 | 84 | 0.9643 | 0.0357 | 103.84 | 3 | 0.3333 | 265.77 | 0 | 81 | 1 | 0 |
| 24 | 46 | 0.9565 | 0.1538 | 290.78 | 46 | 0.9130 | 0.0870 | 58.72 | 4 | 0.5000 | 230.44 | 0 | 42 | 2 | 0 |
| 25 | 44 | 0.9545 | 0.5600 | 192.40 | 44 | 0.9545 | 0.0455 | 35.48 | 2 | 0.0000 | 155.91 | 0 | 42 | 0 | 0 |
| 26 | 22 | 0.9091 | 0.6250 | 174.87 | 16 | 0.8750 | 0.1250 | 19.75 | 2 | 0.0000 | 154.57 | 6 | 14 | 0 | 0 |
| 27 | 18 | 0.8889 | 0.9130 | 103.39 | 12 | 0.8333 | 0.1667 | 12.17 | 2 | 0.0000 | 90.93 | 6 | 10 | 0 | 0 |
| 28 | 4 | 0.5000 | 0.9545 | 111.69 | 4 | 0.5000 | 0.5000 | 5.83 | 2 | 0.0000 | 105.76 | 0 | 2 | 0 | 0 |
| 29 | 2 | 0.0000 | 0.0476 | 41.60 | 2 | 0.0000 | 1.0000 | 3.88 | 2 | 0.0000 | 37.64 | 0 | 0 | 0 | 0 |
| 30 | 40 | 0.9500 | 0.0250 | 53.84 | 40 | 0.9500 | 0.0500 | 7.16 | 2 | 0.0000 | 46.29 | 0 | 38 | 0 | 0 |
| 31 | 39 | 0.9487 | 0.1316 | 51.06 | 38 | 0.9474 | 0.0526 | 6.63 | 2 | 0.0000 | 44.16 | 1 | 36 | 0 | 0 |
| 32 | 33 | 0.9697 | 0.5556 | 28.11 | 23 | 0.9130 | 0.0870 | 3.60 | 2 | 0.5000 | 24.32 | 10 | 21 | 1 | 0 |
| 33 | 8 | 0.8750 | 0.2353 | 15.63 | 8 | 0.8750 | 0.1250 | 1.40 | 1 | 0.0000 | 14.17 | 0 | 7 | 0 | 0 |
| 34 | 13 | 0.9231 | 0.4375 | 12.78 | 11 | 0.9091 | 0.0909 | 1.27 | 1 | 0.0000 | 11.46 | 2 | 10 | 0 | 0 |
| 35 | 9 | 0.8889 | 0.4667 | 9.74 | 9 | 0.8889 | 0.1111 | 0.84 | 1 | 0.0000 | 8.87 | 0 | 8 | 0 | 0 |
| 36 | 8 | 0.8750 | 0.5000 | 7.23 | 8 | 0.8750 | 0.1250 | 0.48 | 1 | 0.0000 | 6.71 | 0 | 7 | 0 | 0 |
| 37 | 7 | 0.8571 | 0.5385 | 5.24 | 7 | 0.8571 | 0.1429 | 0.35 | 1 | 0.0000 | 4.86 | 0 | 6 | 0 | 0 |
| 38 | 6 | 0.8333 | 0.6667 | 3.71 | 5 | 0.8000 | 0.2000 | 0.27 | 1 | 0.0000 | 3.43 | 1 | 4 | 0 | 0 |
| 39 | 4 | 0.7500 | 0.6364 | 2.63 | 4 | 0.7500 | 0.2500 | 0.20 | 1 | 0.0000 | 2.41 | 0 | 3 | 0 | 0 |
| 40 | 4 | 0.7500 | 0.4000 | 1.77 | 1 | 0.0000 | 1.0000 | 0.12 | 1 | 0.0000 | 1.64 | 3 | 0 | 0 | 0 |
| 41 | 4 | 1.2500 | 0.3333 | 1.23 | 3 | 0.6667 | 0.3333 | 0.08 | 1 | 0.0000 | 1.14 | 1 | 2 | 0 | 2 |
| 42 | 5 | 1.0000 | 0.3750 | 0.94 | 3 | 0.6667 | 0.3333 | 0.07 | 1 | 0.0000 | 0.87 | 2 | 2 | 0 | 1 |
| 43 | 5 | 0.8000 | 0.7143 | 0.62 | 5 | 0.8000 | 0.2000 | 0.06 | 1 | 0.0000 | 0.55 | 0 | 4 | 0 | 0 |
| 44 | 1 | 1.0000 | 0.8333 | 0.41 | 1 | 0.0000 | 1.0000 | 0.03 | 1 | 0.0000 | 0.39 | 0 | 0 | 0 | 1 |
| 45 | 1 | 0.0000 | 0.6000 | 0.25 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.23 | 0 | 0 | 0 | 0 |
| 46 | 1 | 1.0000 | 0.7500 | 0.17 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.16 | 0 | 0 | 0 | 1 |
| 47 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Column sums of "Fathoms by cause" [arithmetic]: qpb 61, dnn 6,085, cuts 294, popped 5; sum 6,445. Sum of the nodes column: 6,629.

### A.6 sko42-261202-r12 (best sko42 CPU)

Source: `infra/phase1/runs/sko42-261202-r12/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 7385.91 | 1 | 0.0000 | 1.0000 | 71.09 | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 12 | 0.0000 | 0.0000 | 73619.24 | 12 | 0.0000 | 1.0000 | 323.02 | 12 | 0.0000 | 5330.49 | 0 | 0 | 0 | 0 |
| 2 | 438 | 0.4452 | 0.0000 | 67189.65 | 438 | 0.2260 | 0.7740 | 13388.10 | 339 | 0.2832 | 53215.08 | 0 | 99 | 96 | 0 |
| 3 | 9702 | 0.9458 | 0.0000 | 322882.65 | 9702 | 0.8409 | 0.1591 | 144886.34 | 1544 | 0.6593 | 177334.51 | 0 | 8158 | 1018 | 0 |
| 4 | 20514 | 0.9838 | 0.0000 | 281411.57 | 20514 | 0.9495 | 0.0505 | 180430.45 | 1036 | 0.6786 | 99873.81 | 0 | 19478 | 703 | 0 |
| 5 | 12654 | 0.9824 | 0.0000 | 148348.06 | 12654 | 0.9537 | 0.0463 | 92842.60 | 586 | 0.6195 | 54818.45 | 0 | 12068 | 363 | 0 |
| 6 | 8219 | 0.9922 | 0.0000 | 69154.25 | 8219 | 0.9631 | 0.0369 | 47585.30 | 303 | 0.6832 | 21160.58 | 0 | 7916 | 207 | 32 |
| 7 | 3456 | 0.9844 | 0.0000 | 23034.88 | 3456 | 0.9664 | 0.0336 | 15520.67 | 116 | 0.5345 | 7347.72 | 0 | 3340 | 62 | 0 |
| 8 | 1890 | 0.9958 | 0.0000 | 8695.74 | 1890 | 0.9815 | 0.0185 | 6956.03 | 35 | 0.7714 | 1658.65 | 0 | 1855 | 27 | 0 |
| 9 | 272 | 0.9926 | 0.0000 | 999.86 | 272 | 0.9743 | 0.0257 | 765.00 | 7 | 0.7143 | 224.51 | 0 | 265 | 5 | 0 |
| 10 | 66 | 0.9848 | 0.0000 | 182.58 | 66 | 0.9697 | 0.0303 | 123.24 | 2 | 0.5000 | 56.35 | 0 | 64 | 1 | 0 |
| 11 | 32 | 0.9688 | 0.0000 | 72.19 | 32 | 0.9688 | 0.0312 | 43.98 | 1 | 0.0000 | 27.36 | 0 | 31 | 0 | 0 |
| 12 | 31 | 0.9677 | 0.0000 | 58.23 | 31 | 0.9677 | 0.0323 | 34.08 | 1 | 0.0000 | 23.56 | 0 | 30 | 0 | 0 |
| 13 | 30 | 0.9667 | 0.0000 | 62.73 | 30 | 0.9667 | 0.0333 | 41.22 | 1 | 0.0000 | 20.92 | 0 | 29 | 0 | 0 |
| 14 | 29 | 0.9655 | 0.0000 | 39.00 | 29 | 0.9655 | 0.0345 | 24.26 | 1 | 0.0000 | 14.23 | 0 | 28 | 0 | 0 |
| 15 | 10 | 2.7000 | 0.0000 | 34.01 | 10 | 0.9000 | 0.1000 | 7.56 | 1 | 0.0000 | 26.31 | 0 | 9 | 0 | 18 |
| 16 | 11 | 2.3636 | 0.0000 | 28.76 | 11 | 0.9091 | 0.0909 | 9.05 | 1 | 0.0000 | 19.56 | 0 | 10 | 0 | 16 |
| 17 | 17 | 1.4706 | 0.0000 | 28.58 | 17 | 0.9412 | 0.0588 | 12.45 | 1 | 0.0000 | 15.93 | 0 | 16 | 0 | 9 |
| 18 | 3 | 8.0000 | 0.0417 | 22.60 | 3 | 0.6667 | 0.3333 | 4.27 | 1 | 0.0000 | 18.27 | 0 | 2 | 0 | 22 |
| 19 | 12 | 1.8333 | 0.0870 | 22.11 | 11 | 0.9091 | 0.0909 | 5.71 | 1 | 0.0000 | 16.27 | 1 | 10 | 0 | 11 |
| 20 | 14 | 1.4286 | 0.1364 | 13.42 | 13 | 0.9231 | 0.0769 | 6.45 | 1 | 0.0000 | 6.83 | 1 | 12 | 0 | 7 |
| 21 | 3 | 6.0000 | 0.0000 | 8.48 | 3 | 0.6667 | 0.3333 | 2.59 | 1 | 0.0000 | 5.85 | 0 | 2 | 0 | 16 |
| 22 | 2 | 10.0000 | 0.6500 | 6.36 | 2 | 0.5000 | 0.5000 | 2.19 | 1 | 0.0000 | 4.14 | 0 | 1 | 0 | 19 |
| 23 | 6 | 1.0000 | 0.6842 | 5.38 | 6 | 0.8333 | 0.1667 | 2.14 | 1 | 0.0000 | 3.20 | 0 | 5 | 0 | 1 |
| 24 | 3 | 1.6667 | 0.7222 | 3.66 | 3 | 0.6667 | 0.3333 | 1.23 | 1 | 0.0000 | 2.41 | 0 | 2 | 0 | 3 |
| 25 | 4 | 1.0000 | 0.5294 | 2.82 | 4 | 0.7500 | 0.2500 | 0.96 | 1 | 0.0000 | 1.84 | 0 | 3 | 0 | 1 |
| 26 | 3 | 2.3333 | 0.7500 | 2.04 | 2 | 0.5000 | 0.5000 | 0.66 | 1 | 0.0000 | 1.37 | 1 | 1 | 0 | 5 |
| 27 | 4 | 0.7500 | 0.8000 | 1.56 | 2 | 0.5000 | 0.5000 | 0.52 | 1 | 0.0000 | 1.03 | 2 | 1 | 0 | 0 |
| 28 | 2 | 1.0000 | 0.6429 | 1.09 | 2 | 0.5000 | 0.5000 | 0.33 | 1 | 0.0000 | 0.75 | 0 | 1 | 0 | 1 |
| 29 | 1 | 4.0000 | 0.7692 | 0.79 | 1 | 0.0000 | 1.0000 | 0.24 | 1 | 0.0000 | 0.54 | 0 | 0 | 0 | 4 |
| 30 | 1 | 2.0000 | 0.9167 | 0.55 | 1 | 0.0000 | 1.0000 | 0.17 | 1 | 0.0000 | 0.38 | 0 | 0 | 0 | 2 |
| 31 | 1 | 0.0000 | 0.9091 | 0.40 | 1 | 0.0000 | 1.0000 | 0.13 | 1 | 0.0000 | 0.27 | 0 | 0 | 0 | 0 |
| 32 | 1 | 0.0000 | 0.9000 | 0.27 | 1 | 0.0000 | 1.0000 | 0.09 | 1 | 0.0000 | 0.18 | 0 | 0 | 0 | 0 |
| 33 | 1 | 0.0000 | 0.8889 | 0.18 | 1 | 0.0000 | 1.0000 | 0.06 | 1 | 0.0000 | 0.12 | 0 | 0 | 0 | 0 |
| 34 | 1 | 0.0000 | 0.8750 | 0.12 | 1 | 0.0000 | 1.0000 | 0.04 | 1 | 0.0000 | 0.08 | 0 | 0 | 0 | 0 |
| 35 | 1 | 0.0000 | 0.8571 | 0.08 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.05 | 0 | 0 | 0 | 0 |
| 36 | 1 | 0.0000 | 0.8333 | 0.05 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.03 | 0 | 0 | 0 | 0 |
| 37 | 1 | 0.0000 | 0.8000 | 0.03 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.02 | 0 | 0 | 0 | 0 |
| 38 | 1 | 0.0000 | 0.7500 | 0.02 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.01 | 0 | 0 | 0 | 0 |
| 39 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Strong branching by level (level, nodes, solves, iterations, time s): 0 1 213 31950 7314.08; 1 12 2133 309263 67965.11

Column sums of "Fathoms by cause" [arithmetic]: qpb 5, dnn 53,436, cuts 2,482, popped 167; sum 56,090. Sum of the nodes column: 57,451.

### A.7 sko42-261124

Source: `infra/phase1/runs/sko42-261124/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 17523.39 | 1 | 0.0000 | 1.0000 | 70.16 | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 12 | 0.0000 | 0.0000 | 99100.73 | 12 | 0.0000 | 1.0000 | 322.07 | 12 | 0.0000 | 5339.26 | 0 | 0 | 0 | 0 |
| 2 | 438 | 0.4452 | 0.0000 | 64568.58 | 438 | 0.2260 | 0.7740 | 12380.50 | 339 | 0.2832 | 51581.06 | 0 | 99 | 96 | 0 |
| 3 | 9702 | 0.9458 | 0.0000 | 334628.11 | 9702 | 0.8409 | 0.1591 | 148510.40 | 1544 | 0.6593 | 185547.77 | 0 | 8158 | 1018 | 0 |
| 4 | 20514 | 0.9794 | 0.0000 | 316249.80 | 20514 | 0.9424 | 0.0576 | 188806.81 | 1182 | 0.6421 | 126367.24 | 0 | 19332 | 759 | 0 |
| 5 | 16074 | 0.9815 | 0.0000 | 188638.31 | 16074 | 0.9528 | 0.0472 | 120162.60 | 759 | 0.6074 | 67664.40 | 0 | 15315 | 461 | 0 |
| 6 | 11026 | 0.9843 | 0.0000 | 96273.55 | 11026 | 0.9593 | 0.0407 | 63704.42 | 449 | 0.6147 | 32049.34 | 0 | 10577 | 276 | 0 |
| 7 | 6228 | 0.9891 | 0.0000 | 40481.30 | 6228 | 0.9637 | 0.0363 | 27894.17 | 226 | 0.6991 | 12317.87 | 0 | 6002 | 158 | 0 |
| 8 | 2380 | 0.9874 | 0.0000 | 13434.74 | 2380 | 0.9647 | 0.0353 | 9272.76 | 84 | 0.6429 | 4067.49 | 0 | 2296 | 54 | 0 |
| 9 | 1020 | 0.9843 | 0.0000 | 4135.41 | 1020 | 0.9618 | 0.0382 | 2906.05 | 39 | 0.5897 | 1198.06 | 0 | 981 | 23 | 0 |
| 10 | 528 | 0.9943 | 0.0000 | 1242.73 | 528 | 0.9716 | 0.0284 | 928.97 | 15 | 0.8000 | 301.48 | 0 | 513 | 12 | 0 |
| 11 | 96 | 0.9792 | 0.0000 | 173.28 | 96 | 0.9688 | 0.0312 | 111.33 | 3 | 0.3333 | 60.26 | 0 | 93 | 1 | 0 |
| 12 | 62 | 0.9677 | 0.0000 | 97.96 | 62 | 0.9677 | 0.0323 | 63.97 | 2 | 0.0000 | 32.82 | 0 | 60 | 0 | 0 |
| 13 | 60 | 0.9833 | 0.0000 | 107.26 | 60 | 0.9667 | 0.0333 | 72.29 | 2 | 0.5000 | 34.15 | 0 | 58 | 1 | 0 |
| 14 | 29 | 0.9655 | 0.0000 | 39.36 | 29 | 0.9655 | 0.0345 | 23.88 | 1 | 0.0000 | 14.98 | 0 | 28 | 0 | 0 |
| 15 | 28 | 0.9643 | 0.0000 | 35.18 | 28 | 0.9643 | 0.0357 | 20.59 | 1 | 0.0000 | 14.10 | 0 | 27 | 0 | 0 |
| 16 | 18 | 1.4444 | 0.0000 | 28.64 | 18 | 0.9444 | 0.0556 | 11.14 | 1 | 0.0000 | 17.37 | 0 | 17 | 0 | 9 |
| 17 | 26 | 0.9615 | 0.0000 | 29.54 | 26 | 0.9615 | 0.0385 | 12.12 | 1 | 0.0000 | 17.26 | 0 | 25 | 0 | 0 |
| 18 | 25 | 0.9600 | 0.0417 | 31.61 | 25 | 0.9600 | 0.0400 | 11.38 | 1 | 0.0000 | 20.07 | 0 | 24 | 0 | 0 |
| 19 | 4 | 5.5000 | 0.0000 | 19.60 | 4 | 0.7500 | 0.2500 | 3.50 | 1 | 0.0000 | 16.06 | 0 | 3 | 0 | 19 |
| 20 | 1 | 22.0000 | 0.0000 | 14.54 | 1 | 0.0000 | 1.0000 | 1.86 | 1 | 0.0000 | 12.65 | 0 | 0 | 0 | 22 |
| 21 | 6 | 3.5000 | 0.3333 | 13.12 | 6 | 0.8333 | 0.1667 | 3.08 | 1 | 0.0000 | 10.00 | 0 | 5 | 0 | 16 |
| 22 | 1 | 13.0000 | 0.4500 | 8.68 | 1 | 0.0000 | 1.0000 | 1.15 | 1 | 0.0000 | 7.51 | 0 | 0 | 0 | 13 |
| 23 | 1 | 10.0000 | 0.3684 | 7.01 | 1 | 0.0000 | 1.0000 | 0.91 | 1 | 0.0000 | 6.08 | 0 | 0 | 0 | 10 |
| 24 | 8 | 1.3750 | 0.3889 | 6.22 | 7 | 0.8571 | 0.1429 | 1.47 | 1 | 0.0000 | 4.70 | 1 | 6 | 0 | 4 |
| 25 | 3 | 3.3333 | 0.4118 | 4.41 | 3 | 0.6667 | 0.3333 | 0.75 | 1 | 0.0000 | 3.64 | 0 | 2 | 0 | 8 |
| 26 | 1 | 9.0000 | 0.8125 | 3.30 | 1 | 0.0000 | 1.0000 | 0.50 | 1 | 0.0000 | 2.78 | 0 | 0 | 0 | 9 |
| 27 | 2 | 1.0000 | 0.2667 | 2.92 | 2 | 0.5000 | 0.5000 | 0.45 | 1 | 0.0000 | 2.45 | 0 | 1 | 0 | 1 |
| 28 | 2 | 5.0000 | 0.6429 | 1.20 | 2 | 0.5000 | 0.5000 | 0.36 | 1 | 0.0000 | 0.82 | 0 | 1 | 0 | 9 |
| 29 | 4 | 1.0000 | 0.8462 | 0.85 | 2 | 0.5000 | 0.5000 | 0.25 | 1 | 0.0000 | 0.58 | 2 | 1 | 0 | 1 |
| 30 | 2 | 0.5000 | 0.9167 | 0.61 | 2 | 0.5000 | 0.5000 | 0.19 | 1 | 0.0000 | 0.41 | 0 | 1 | 0 | 0 |
| 31 | 1 | 0.0000 | 0.8182 | 0.43 | 1 | 0.0000 | 1.0000 | 0.13 | 1 | 0.0000 | 0.30 | 0 | 0 | 0 | 0 |
| 32 | 2 | 0.5000 | 0.9000 | 0.29 | 1 | 0.0000 | 1.0000 | 0.09 | 1 | 0.0000 | 0.20 | 1 | 0 | 0 | 0 |
| 33 | 1 | 0.0000 | 0.8889 | 0.19 | 1 | 0.0000 | 1.0000 | 0.06 | 1 | 0.0000 | 0.13 | 0 | 0 | 0 | 0 |
| 34 | 1 | 0.0000 | 0.8750 | 0.12 | 1 | 0.0000 | 1.0000 | 0.04 | 1 | 0.0000 | 0.08 | 0 | 0 | 0 | 0 |
| 35 | 1 | 0.0000 | 0.8571 | 0.08 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.05 | 0 | 0 | 0 | 0 |
| 36 | 1 | 0.0000 | 0.8333 | 0.05 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.03 | 0 | 0 | 0 | 0 |
| 37 | 1 | 0.0000 | 0.8000 | 0.03 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.02 | 0 | 0 | 0 | 0 |
| 38 | 1 | 0.0000 | 0.7500 | 0.02 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.01 | 0 | 0 | 0 | 0 |
| 39 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Strong branching by level (level, nodes, solves, iterations, time s): 0 1 504 75600 17452.49; 1 12 3086 437164 93438.77

Column sums of "Fathoms by cause" [arithmetic]: qpb 4, dnn 63,625, cuts 2,859, popped 121; sum 66,609. Sum of the nodes column: 68,312.

### A.8 sko42-261120b

Source: `infra/phase1/runs/sko42-261120b/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 1.16 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 12 | 0.0000 | 0.0000 | 7508.28 | 12 | 0.0000 | 1.0000 | 765.31 | 12 | 0.0000 | 6738.45 | 0 | 0 | 0 | 0 |
| 2 | 438 | 0.3858 | 0.0000 | 75054.58 | 438 | 0.2283 | 0.7717 | 13187.28 | 338 | 0.2041 | 61786.90 | 0 | 100 | 69 | 0 |
| 3 | 10580 | 0.8963 | 0.0000 | 451133.65 | 10580 | 0.7895 | 0.2105 | 167789.02 | 2227 | 0.5074 | 282576.96 | 0 | 8353 | 1130 | 0 |
| 4 | 42783 | 0.9747 | 0.0000 | 715209.71 | 42783 | 0.9310 | 0.0690 | 415754.27 | 2953 | 0.6333 | 297011.37 | 0 | 39830 | 1870 | 0 |
| 5 | 41154 | 0.9852 | 0.0000 | 456470.78 | 41154 | 0.9587 | 0.0413 | 297132.75 | 1700 | 0.6424 | 157272.52 | 0 | 39454 | 1092 | 0 |
| 6 | 22496 | 0.9904 | 0.0000 | 179319.16 | 22496 | 0.9692 | 0.0308 | 125831.73 | 694 | 0.6888 | 52457.39 | 0 | 21802 | 478 | 0 |
| 7 | 7776 | 0.9928 | 0.0000 | 44625.71 | 7776 | 0.9758 | 0.0242 | 33830.55 | 188 | 0.7021 | 10485.56 | 0 | 7588 | 132 | 0 |
| 8 | 1960 | 0.9898 | 0.0000 | 9034.41 | 1960 | 0.9740 | 0.0260 | 6591.26 | 51 | 0.6078 | 2376.57 | 0 | 1909 | 31 | 0 |
| 9 | 680 | 0.9882 | 0.0000 | 2145.72 | 680 | 0.9779 | 0.0221 | 1674.83 | 15 | 0.4667 | 453.07 | 0 | 665 | 7 | 0 |
| 10 | 264 | 0.9962 | 0.0000 | 619.47 | 264 | 0.9735 | 0.0265 | 423.65 | 7 | 0.8571 | 189.77 | 0 | 257 | 6 | 0 |
| 11 | 32 | 0.9688 | 0.0000 | 60.05 | 32 | 0.9688 | 0.0312 | 39.40 | 1 | 0.0000 | 20.17 | 0 | 31 | 0 | 0 |
| 12 | 31 | 0.9677 | 0.0000 | 41.13 | 31 | 0.9677 | 0.0323 | 27.61 | 1 | 0.0000 | 13.10 | 0 | 30 | 0 | 0 |
| 13 | 30 | 0.9667 | 0.0000 | 49.00 | 30 | 0.9667 | 0.0333 | 27.84 | 1 | 0.0000 | 20.49 | 0 | 29 | 0 | 0 |
| 14 | 29 | 0.9655 | 0.0000 | 34.29 | 29 | 0.9655 | 0.0345 | 20.13 | 1 | 0.0000 | 13.66 | 0 | 28 | 0 | 0 |
| 15 | 28 | 0.9643 | 0.0000 | 29.68 | 28 | 0.9643 | 0.0357 | 18.02 | 1 | 0.0000 | 11.25 | 0 | 27 | 0 | 0 |
| 16 | 27 | 0.9630 | 0.0000 | 28.75 | 27 | 0.9630 | 0.0370 | 14.99 | 1 | 0.0000 | 13.47 | 0 | 26 | 0 | 0 |
| 17 | 26 | 0.9615 | 0.0000 | 33.15 | 26 | 0.9615 | 0.0385 | 12.70 | 1 | 0.0000 | 20.03 | 0 | 25 | 0 | 0 |
| 18 | 9 | 2.6667 | 0.1250 | 24.08 | 9 | 0.8889 | 0.1111 | 5.76 | 1 | 0.0000 | 18.19 | 0 | 8 | 0 | 16 |
| 19 | 21 | 0.9524 | 0.1304 | 22.82 | 21 | 0.9524 | 0.0476 | 9.76 | 1 | 0.0000 | 12.79 | 0 | 20 | 0 | 0 |
| 20 | 2 | 9.5000 | 0.0455 | 16.35 | 2 | 0.5000 | 0.5000 | 3.25 | 1 | 0.0000 | 13.07 | 0 | 1 | 0 | 18 |
| 21 | 1 | 20.0000 | 0.0952 | 11.80 | 1 | 0.0000 | 1.0000 | 1.57 | 1 | 0.0000 | 10.20 | 0 | 0 | 0 | 20 |
| 22 | 4 | 4.5000 | 0.3500 | 10.24 | 4 | 0.7500 | 0.2500 | 1.95 | 1 | 0.0000 | 8.22 | 0 | 3 | 0 | 15 |
| 23 | 4 | 3.0000 | 0.3158 | 8.15 | 3 | 0.6667 | 0.3333 | 1.68 | 1 | 0.0000 | 6.42 | 1 | 2 | 0 | 9 |
| 24 | 1 | 12.0000 | 0.2222 | 5.95 | 1 | 0.0000 | 1.0000 | 0.98 | 1 | 0.0000 | 4.95 | 0 | 0 | 0 | 12 |
| 25 | 13 | 1.0000 | 0.3529 | 5.45 | 10 | 0.9000 | 0.1000 | 1.57 | 1 | 0.0000 | 3.78 | 3 | 9 | 0 | 1 |
| 26 | 4 | 2.5000 | 0.4375 | 3.71 | 4 | 0.7500 | 0.2500 | 0.80 | 1 | 0.0000 | 2.87 | 0 | 3 | 0 | 7 |
| 27 | 2 | 4.0000 | 0.6000 | 2.71 | 1 | 0.0000 | 1.0000 | 0.49 | 1 | 0.0000 | 2.20 | 1 | 0 | 0 | 7 |
| 28 | 4 | 1.2500 | 0.5000 | 2.08 | 4 | 0.7500 | 0.2500 | 0.44 | 1 | 0.0000 | 1.61 | 0 | 3 | 0 | 2 |
| 29 | 7 | 0.8571 | 0.9231 | 1.51 | 7 | 0.8571 | 0.1429 | 0.33 | 1 | 0.0000 | 1.15 | 0 | 6 | 0 | 0 |
| 30 | 1 | 0.0000 | 0.9167 | 1.00 | 1 | 0.0000 | 1.0000 | 0.17 | 1 | 0.0000 | 0.82 | 0 | 0 | 0 | 0 |
| 31 | 1 | 0.0000 | 0.6364 | 0.54 | 1 | 0.0000 | 1.0000 | 0.10 | 1 | 0.0000 | 0.44 | 0 | 0 | 0 | 0 |
| 32 | 2 | 1.5000 | 0.8000 | 0.30 | 2 | 0.5000 | 0.5000 | 0.09 | 1 | 0.0000 | 0.20 | 0 | 1 | 0 | 2 |
| 33 | 2 | 0.5000 | 0.8889 | 0.20 | 2 | 0.5000 | 0.5000 | 0.07 | 1 | 0.0000 | 0.13 | 0 | 1 | 0 | 0 |
| 34 | 1 | 0.0000 | 0.8750 | 0.12 | 1 | 0.0000 | 1.0000 | 0.04 | 1 | 0.0000 | 0.08 | 0 | 0 | 0 | 0 |
| 35 | 1 | 0.0000 | 0.8571 | 0.08 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.05 | 0 | 0 | 0 | 0 |
| 36 | 1 | 0.0000 | 0.8333 | 0.05 | 1 | 0.0000 | 1.0000 | 0.02 | 1 | 0.0000 | 0.03 | 0 | 0 | 0 | 0 |
| 37 | 1 | 0.0000 | 0.8000 | 0.03 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.02 | 0 | 0 | 0 | 0 |
| 38 | 1 | 0.0000 | 0.7500 | 0.02 | 1 | 0.0000 | 1.0000 | 0.01 | 1 | 0.0000 | 0.01 | 0 | 0 | 0 | 0 |
| 39 | 1 | 0.0000 | N/A | 0.00 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |

Column sums of "Fathoms by cause" [arithmetic]: qpb 5, dnn 120,211, cuts 4,815, popped 109; sum 125,140. Sum of the nodes column: 128,431.

### A.9 nug30-c7a (c7a.4xlarge, 16 slots, optimum given)

Source: `infra/phase1/runs/nug30-c7a/results.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 1.65 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 9 | 0.0000 | 0.0000 | 52.05 | 9 | 0.0000 | 1.0000 | 51.12 | - | - | - | 0 | 0 | 0 | 0 |
| 2 | 225 | 0.7289 | 0.0000 | 674.63 | 225 | 0.7289 | 0.2711 | 671.62 | - | - | - | 0 | 164 | 0 | 0 |
| 3 | 1624 | 0.9698 | 0.0000 | 1054.63 | 1624 | 0.9698 | 0.0302 | 1046.34 | - | - | - | 0 | 1575 | 0 | 0 |
| 4 | 1287 | 0.9868 | 0.0000 | 580.07 | 1287 | 0.9868 | 0.0132 | 574.83 | - | - | - | 0 | 1270 | 0 | 0 |
| 5 | 442 | 0.9910 | 0.0000 | 156.06 | 442 | 0.9910 | 0.0090 | 154.53 | - | - | - | 0 | 438 | 0 | 0 |
| 6 | 100 | 1.0000 | N/A | 24.46 | 100 | 1.0000 | 0.0000 | 24.23 | - | - | - | 0 | 100 | 0 | 0 |

Column sums of "Fathoms by cause" [arithmetic]: qpb 0, dnn 3,547, cuts 0, popped 0; sum 3,547. Sum of the nodes column: 3,688.

### A.10 nug30 laptop record, Nov 23 (M2 Pro, 8 workers, optimum given)

Source: `experiments/nug30_record/runs/g5e_r11x2_gu83_rt-2/log.txt`

| level | nodes | %fathom | %c.elim | time s | DNN nodes | DNN %fathom | DNN %gaveup | DNN time s | cut-phase nodes | cut %fathom | cut time s | fathoms: qpb | dnn | cuts | popped |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 0.13 | - | - | - | - | - | - | - | 0 | 0 | 0 | 0 |
| 1 | 9 | 0.1111 | 0.0000 | 166.84 | 9 | 0.0000 | 1.0000 | 25.55 | 9 | 0.1111 | 140.45 | 0 | 0 | 1 | 0 |
| 2 | 208 | 0.9135 | 0.0000 | 210.61 | 208 | 0.8654 | 0.1346 | 163.43 | 28 | 0.3571 | 45.19 | 0 | 180 | 10 | 0 |
| 3 | 504 | 0.9921 | 0.0000 | 159.23 | 504 | 0.9861 | 0.0139 | 142.86 | 7 | 0.4286 | 13.87 | 0 | 497 | 3 | 0 |
| 4 | 108 | 0.9907 | 0.0000 | 42.28 | 108 | 0.9537 | 0.0463 | 25.47 | 5 | 0.8000 | 16.26 | 0 | 103 | 4 | 0 |
| 5 | 26 | 1.0000 | N/A | 7.43 | 26 | 0.9615 | 0.0385 | 5.04 | 1 | 1.0000 | 2.28 | 0 | 25 | 1 | 0 |

Column sums of "Fathoms by cause" [arithmetic]: qpb 0, dnn 805, cuts 19, popped 0; sum 824. Sum of the nodes column: 856.

### A.11 nug30, 2000 (thesis Table 5.12, p. 162)

Source: `experiments/nug30_solve/nug30_2000_levels.txt` (level, nodes, fathom, elim, time in normalized HP-C3000 seconds).

| level | nodes | fathom | elim | time s |
|---|---|---|---|---|
| 0 | 1 | 0.0000 | 0.0000 | 25.08 |
| 1 | 9 | 0.0000 | 0.0000 | 608.67 |
| 2 | 225 | 0.0000 | 0.0000 | 17611.96 |
| 3 | 6120 | 0.0000 | 0.0400 | 398354.05 |
| 4 | 157947 | 0.0173 | 0.1818 | 2934065.38 |
| 5 | 3300091 | 0.1575 | 0.3885 | 19752634.78 |
| 6 | 42497088 | 0.3952 | 0.5355 | 59055117.10 |
| 7 | 286494566 | 0.6135 | 0.6245 | 82612511.42 |
| 8 | 956340170 | 0.7428 | 0.6421 | 31244385.17 |
| 9 | 1937015498 | 0.8212 | 0.6342 | 41471871.87 |
| 10 | 2660681036 | 0.8540 | 0.6635 | 45069685.33 |
| 11 | 2614933119 | 0.8742 | 0.6825 | 32951941.62 |
| 12 | 1984262473 | 0.9091 | 0.7108 | 19435198.26 |
| 13 | 938579161 | 0.9206 | 0.7328 | 7602716.45 |
| 14 | 338657371 | 0.9265 | 0.7514 | 2287052.36 |
| 15 | 99017742 | 0.9295 | 0.7685 | 573502.34 |
| 16 | 24225224 | 0.9320 | 0.7834 | 118175.81 |
| 17 | 4998989 | 0.9337 | 0.7944 | 20571.61 |
| 18 | 885554 | 0.9355 | 0.8028 | 3043.65 |
| 19 | 135201 | 0.9367 | 0.8082 | 389.95 |
| 20 | 18058 | 0.9311 | 0.8139 | 43.97 |
| 21 | 2317 | 0.9094 | 0.8180 | 5.07 |
| 22 | 344 | 0.8605 | 0.7995 | 0.83 |
| 23 | 77 | 0.8312 | 0.7912 | 0.23 |
| 24 | 19 | 0.7368 | 0.7333 | 0.04 |
| 25 | 8 | 0.7500 | 0.8000 | 0.02 |
| 26 | 2 | 0.0000 | 0.7500 | 0.00 |
| 27 | 2 | 0.0000 | N/A | 0.00 |

### A.12 tai35b and tai40b

Per-depth tables (nodes, branched, fathomed by QPB / DNN first solve / cut phase, enumerated, discarded at pop, DNN
bounds, phases, DNN iterations, CPU-s) are printed in full in `experiments/bound_lab/tai_solves/README.md`, section 3.
