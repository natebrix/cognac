# Fact-check of docs/solver_paper (draft of Dec 5 2026)

Read-only check. Paths are relative to /home/user/cognac unless they start with qap: (/home/user/qap).
"runs/" = infra/phase1/runs/. Draft line numbers are those of the .tex files as they stand at commit 918aaa49.
Every ratio, percentage, hour and efficiency below was recomputed from the primary record, not from notes/.

Method: results.txt of each run parsed by script (level table, DNN / cut-phase / fathoms-by-cause / strong-branching
tables, coordinator line); launches.tsv, status.json, hosts/*/out/steps.txt and coordinator.log read for times and
interruptions; estimate.txt of each estimate run; the experiments' READMEs; the recipes (*.par) and their versions at
the runs' commits in qap: (the cognac clone has 5 commits only); latest/*.C and coord/*.py for the formulas; the
thesis text and the 2000 preprint text; the companion paper's tex. Table 2's permutations were re-read from the tex
and re-evaluated against qaplib/*.dat.

---------------------------------------------------------------------------------------------------------------

## A. WRONG (most serious first)

### A1. sec3_estimator.tex:112-114: the wil50 run's depth-7 and depth-8-to-12 node counts are those of an unfinished run
Draft: "while the run had 424,836 nodes at depth 7 against 63,164 estimated and a further 179,551 nodes at depths
8 to 12."
Record: experiments/estimates/README.md:9-27 gives 424,836 and 179,551 as "run's so far" at 11:40 am Pacific Nov 29,
"with the run unfinished" (1,803,451 nodes of the final 3,269,588). The finished run
(runs/wil50-261126/results.txt, level table) has 860,244 nodes at depth 7 and 600,899 + 261,786 + 81,472 + 22,693 +
5,265 = 972,115 at depths 8 to 12 (974,442 at depths 8 to 47).
Correction: "the run had 860,244 nodes at depth 7 against 63,164 estimated and a further 972,115 at depths 8 to 12".

### A2. sec3_estimator.tex:290-294 (and the SOURCE comment of sec6_results.tex:338-339): three figures taken from the same partial table
(a) "the node counts of depths 2 to 5 within 10%". estimate.txt of wil50-est-261124 (done + rest) against the
finished run: depth 2 635 / 635 = 1.00; depth 3 14,172 / 10,448 = 1.36; depth 4 117,158 / 129,528 = 0.90; depth 5
445,040 / 493,230 = 0.90. Depth 3 is 36% high (the README's own partial table already had 0.69 run/estimate at
depth 3, so its sentence "Depths 2-5 are within 10%" does not follow from its table either). Depths 4 and 5 are
9.6% and 9.8% low. Correction: "depths 2, 4 and 5 within 10% (depth 3 estimated 36% high)".
(b) "this changed the time of depth 1 from 6 to 103 EPYC core-hours". 103 is the partial figure; the finished run's
level 1 is 387,557.81 s = 107.7 h (strong branching 365,728.87 s = 101.6 h of it). Correction: "from 6 to 108".
(c) "a tail six times larger than estimated". The estimate's depths 6 and below: 2,544.89 + 209.22 = 2,754 h. The
finished run's depths 6 and below: 73,186,390 s = 20,330 h, 7.4 times; depths 7 and below 12,737 h against 209 (61
times); nodes at depth 7 13.6 times. "Six" matches only the partial run's depth-7 node ratio (6.73). Give the
quantity and recompute.

### A3. sec3_estimator.tex:101-102 against sec5_solver.tex:195-196 and results.txt: cost of the wil50 depth-1 nodes
Draft (sec3): "In the wil50 run each node at depth 1 took between 8.1 and 13.5 EPYC core-hours".
Record: runs/wil50-261126/results.txt level 1: 15 nodes, 387,557.81 s = 107.65 h, a mean of 7.18 h a node; strong
branching 365,728.87 s / 15 = 6.77 h (sec5:196 says "6.8 hours of CPU time on average", correctly). A mean of 7.2
is below the stated minimum of 8.1. The source (infra/phase1/specs/sko49-est.spec:17) says "8.1-13.5 CPU h each at
its 49-child nodes", i.e. only the depth-1 nodes with no symmetry left. No per-node record of the run is in the
repository (no nodes.txt.gz in runs/wil50-261126), so the range itself could not be re-derived.
Correction: "the 15 nodes at depth 1 took 7.2 EPYC core-hours each on average, and up to 13.5".

### A4. sec3_estimator.tex:356: "Differences of 5% to 7% were resolved in this way" contradicts the source for the 5% case
Draft cites the intervals 1.05 (1.03-1.08) for tho40 and 1.07 (1.02-1.14) for wil50 as differences resolved.
Record: experiments/estimates_nov19/README.md:245-249: the 1.05 arm is z03, which "builds base's trees node for
node ... Its 1.05x is the run-to-run noise between two arms here." So an interval that excludes 1 was produced by
two arms that ran the same trees: the paired bootstrap does not cover the machine-to-machine difference, and a 5%
difference is not resolved. The same weakens the 1.07 (1.02-1.14) for NLINES on wil50 (sec2_bnb.tex:542-543 and
sec3:347), which is of the same size.
Correction: state that two arms with identical trees differed by 1.05 (1.03-1.08), that this is the noise floor of
a tuning run, and that only the 1.16, 1.25 and 1.61 differences are resolved.

### A5. The sko42 run: Sections 2, 4 and 5 describe sko42-261124, Section 6's Table 1 reports sko42-261120b
- sec6 Table tab:stats (l. 82): 128,431 nodes, 539.3 h, 135 slots = sko42-261120b. Its recipe
  (runs/sko42-261120b/recipe.sh: experiments/estimates/sko42/sko42.par) has 4 strategy rows identical to Table
  tab:bnb-stratA (Rule 9 in every row), dnn.depths = 1:40 (no DNN at the root), no sb.* keys, NLINES 1.
- sec2_bnb.tex:391-393: "Table stratA is the strategy used for tho40, tai50b and tai60b ... sko42 was solved with
  rows 1, 3, 6, 7 and 8 of Table stratB". True of sko42_d2r10_sb.par (runs sko42-261124 and later), not of the
  run in Table 1, which used Table stratA.
- sec2 Table tab:bnb-const, column sko42 (l. 443-462): "Strong branching at depths 0, 1" is the Nov 24 recipe; the
  Table 1 run had none (sec6:234 says so itself).
- sec2_bnb.tex:56-57: "for nug30 and wil50 it [the DNN bound] is omitted at the root"; it was also omitted in the
  Table 1 sko42 run (sec6:152-153 says "for sko42 and wil50 the root is bounded by QPB alone in seconds";
  results.txt level 0: 1.16 s, DNN table starts at level 1). With sko42_d2r10_sb.par (dnn.depths = 0:40) it is not.
- sec4_platform.tex Table tab:fleet (l. 71): sko42 "4 instances, 1 notice" is sko42-261124 (4 host directories, 1
  notice). The run of Table 1 has 5 host directories and 2 notices (sec6:223 "two workers were reclaimed"). The
  text at sec4:81 calls the table "the machines of the five runs of Section 6".
- sec5 Table tab:eff has both rows, with the unmarked "sko42" = sko42-261124 (46.4%) and "sko42^a" = Table 1's run.
- intro.tex:117-118: "sko42 ... was solved in 279 core-hours" is a third run (sko42-261202-r12), where Table 1
  gives 539.3.
Correction: pick one sko42 run as the run of record everywhere (or name the run in each table) and make the sko42
column of tab:bnb-const, the strategy sentence, tab:fleet and the introduction agree with it.

### A6. sec6_results.tex:220: "The retry of Section 2 was added for this case"
Record: the retry predates the sko42 failure of Nov 20. latest/bnb.C:1533-1543 ("tai_solves (pool_retry.patch) ...
tai35b, depth 7"); qap: `git show 749b36b2:infra/phase1/recipes/tai50b.par` (Nov 16) and
`316361fc:.../tai60b.par` both have dnn.retry = 1; experiments/estimates/sko42/sko42.par:80 "Nov 20: dnn.retry =
1, as tho40c"; runs/sko42-261120b/spec.txt: "Nov 20: with dnn.retry = 1 ... sko42-261120 ... ran without it".
sec2_bnb.tex:367-369 itself attributes the retry to tai35b (6 of 894).
Correction: "The retry of Section 2, which this run's settings had left off, was switched on."

### A7. sec6_results.tex:243: "Only this last comparison is of two runs that differ in one setting"
Record: the r12 arm differs from base in two settings: rule 12 from depth 3 down and branch.xbar_lines = 2
(diff of recipes/sko42_d2r10_sb_early.par and sko42_d2r10_sb_early_r12.par; experiments/sko42_ab/README.md:10-11).
sec2_bnb.tex:252-255 says so ("the Rule 12 arm also had two candidates a side where the Rule 9 arm had one, so the
effect of the rule is not separated from that of NLINES"). The two sections contradict each other.
Correction: "of two runs that differ only in the branching rule below depth 2 and its number of candidate lines".

### A8. sec2_bnb.tex:395, sec3_estimator.tex:361 against sec6_results.tex:421-422: status of sko49, and the date
- sec2: "the column for sko49, whose solution is in progress"; sec3: "At the time of writing the solution of sko49
  is in progress (Section 6)". sec6: "An estimate run for it was started ... and we have no result to report."
  Record: runs/sko49-est-261204 holds launches.tsv, recipe.sh, spec.txt, region.txt, launch.err only; the spec
  (infra/phase1/specs/sko49-est.spec:8) says "the solve left paused and not resumed". No solve of sko49 is in
  progress in the record; an estimate run is.
- Date: sec6:422 "started on December 3, 2026"; sec3:371 "started on December 4, 2026". launches.tsv:
  2026-12-04T05:02:08Z = Dec 3, 9:02 pm PST. In the paper's time zone it is December 3; sec3 has the UTC date.

### A9. sec6_results.tex:195 and sec3_estimator.tex:226-227: "99.95%" of the tai60b tree in two children
Record: experiments/tai60b_postmortem/README.md:10-12 says 99.95% and gives 155,549 and 175,311 nodes; (155,549 +
175,311) / 331,149 = 330,860 / 331,149 = 99.91%. The percentage does not follow from the two counts printed
beside it (in the draft or in the README). Correction: 99.91%, or re-derive both from chains.txt.

### A10. sec6_results.tex:153-154 against sec4_platform.tex:195-196 and 216-217: two definitions of the CPU time, and eta's numerator
sec6: "The CPU time is the solver's, summed over all nodes with the root included". sec4: "The CPU time is the sum
of the CPU seconds of the solver processes over all merged units", and (second remark on eta) the root "lies
outside [the wall time] and is reported separately". Record: the coordinator's CPU does include the root
(runs/tho40-261122/.../coordinator.log first line: "0h00m00s ... nodes 1 ... CPU 12310 s"), so sec6 is right and
eta = CPU / (slots x wall) has the root's CPU in the numerator and not its wall in the denominator. Effect: none to
two digits for four runs (tai50b .472 against .468), 46.4% against 45.7% for sko42-261124 (root 17,523 s of
1,176,912 s; the coordinator's own "slots busy" is 45.9%). Correction: say in sec4 that the CPU time includes the
root node, or subtract it in eta.

### A11. intro.tex:117-118: "nug30 in 83 seconds on a laptop computer" without the incumbent
The run (experiments/nug30_record/runs/g5e_r11x2_gu83_rt-2/log.txt: 856 nodes, 586.81 s, wall 82.83 s, 8 workers)
was started from the optimal value 6,124 (sec6:345-347 says so and adds "a run of the present code from 6,126 has
not been made"). Every other figure in that paragraph is a run from BKV + 2 or + 1 that found the solution. The
introduction (and the abstract's "new solutions of ... nug30") should carry the qualification.

### A12. sec6_results.tex:234: "A run of November 24" in a text that gives Pacific time throughout
runs/sko42-261124/launches.tsv: 2026-11-24T02:33:16Z = Nov 23, 6:33 pm PST (created 07:32 UTC = Nov 23, 11:32 pm
PST; finished 12:45 UTC = Nov 24, 4:45 am PST). In PST the run was started on November 23. Likewise the dates in
Table tab:record (sec3:256-265) are the run names' UTC dates; not converted. Also sec6:216 gives the first sko42
run's creation time (01:13 UTC = 5:13 pm) as "started", where every other run's "started" is its launch time
(launches.tsv; here 01:07:02Z = 5:07 pm).

### A13. sec3_estimator.tex:96-99: "In the finished trees ... at depth 7 of wil50"
Record: experiments/estimator_replay/README.md:262-270: the wil50 row (0.017 / 0.22 at depth 7) is from
wil50-tune-261125-neither, a tuning run on 133 sampled depth-4 subtrees under another parameter set, not from the
finished tree of wil50-261126; the sko42 row is from sko42-261120b (finished). The numbers themselves are as in the
README (sko42 depth 5: 0.017 against 0.16; wil50 depth 7: 0.017 against 0.22).

### A14. sec2_bnb.tex:107-109 (Rule 4's w_ij) against latest/branch.C:1703-1724
Draft: w_ij = |J_ij| z_ij + v_ij, v_ij "the maximal row sum of U^ij".
Code: `U->me[di][dj] = max(U->me[di][dj], temp)` (l. 1703, temp = z_ij - z^Q), then
`u_row_sum[di] += J3_child_dim*(U->me[di][dj]+bound) + best_u1_sum` (l. 1723) with
`best_u1_sum = max(best_row_sum, best_col_sum)` (l. 1720). So (i) the multiplier applies to max(z_ij, z^Q + U_ij),
not to z_ij; (ii) v_ij is the larger of the maximal row sum and the maximal column sum of U^ij. (The same holds at
branch.C:1482 for the row-only version, with the row sum only.) Minor; the draft's next paragraph (l. 124) has the
max for the predicted bound but not for the score.

### A15. sec2_bnb.tex:251-252: "one of them accounts for more than half of the difference in time" (tai50b, Rule 12)
Record: experiments/tai50b_ab/README.md:31-36: +17,448 s at one node, of +30,728 s under the 13 divergent nodes
(56.8%). The difference in time between the two runs is 409,952.28 - 374,220.30 = 35,732 s, of which 17,448 is
48.8%. Correction: "more than half of the difference under those 13 nodes", or "about half of the difference".

---------------------------------------------------------------------------------------------------------------

## B. STRONGER THAN THE SOURCE SUPPORTS

B1. sec6:398-401: "it holds 3,269,975 records, which is the 3,269,588 nodes of Table 1 and the 387 nodes that were
    discarded". docs/next_runs.md:36-37 gives only "3,269,975, final, no orphans or missing units"; the identity
    3,269,588 + 387 holds (fathoms by cause: popped 387), but that the extra records are the popped nodes is an
    inference (the draft's own SOURCE comment says so). The text states it as fact. The orphan / missing-unit check
    itself is a sentence in a note; no script output for it is in the repository.
B2. sec2:489-490: "with a solver that had changed only in its estimator" (tai50b-r9 against tai50b-261116). Commit
    e406a047 (runs/tai50b-r9/launches.tsv) is in neither repository, so the diff could not be made. Could not
    verify. The node counts by level do agree through depth 8 (results.txt of both: 1, 50, 490, 576, 282, 782, 630,
    484, 430), as the text says.
B3. sec2:498-503 (Table tab:bnb-effect) "other settings being equal": the tho40 reference arm g200 is the earlier
    giveup_ab run's settings (experiments/bound_lab/laptop/README.md:9, 36); the README has the three arms in one
    table on the M2 Pro, so the comparison stands, but one subtree (which contains the optimum) carries it; the
    draft says "one subtree of the 468" (468 not found in the README; from notes only).
B4. sec6:54: "The largest grid problem solved before this work is sko42", sec6:32-33, intro.tex:114-115 ("no proof
    of optimality ... had been reported"), sec6:441-443 (open list), sec6:425-428 (ste36 solved): all rest on
    experiments/bound_lab/literature/README.md Q1 ("QAPLIB page of April 15 2025 and searches through November
    2026") or on memory (ste36). The draft has \todo for each; none is checked against QAPLIB's present listing.
    The README's own open list also has sko49, tai50a, tai60a, tai80a/b, which the sentence at sec6:441 omits
    (tai80b and sko49 are discussed just above it).
B5. intro.tex:73-75: regional inequalities "close a quarter to nearly all of the gap". Companion Table tab:large
    (qap:docs/dnn_plus/dnn_plus.tex:852-862): 25% to 33% on the grids, 88% and 86% on tai50b and tai60b. "Nearly
    all" for 86-88%.
B6. sec6:389-391: "a few nodes deep in the tree are fathomed by QPB ..., 7 for wil50 and 6 for tho40". Right for
    those two (fathoms by cause); tai60b has 5,088 (given at sec6:201), tai50b 42, sko42-261120b 5. The sentence
    reads as if "a few" held for all five.
B7. sec3:209-214 and 217-219 (the replay): figures as in experiments/estimator_replay/README.md:321-327. "With a
    budget of 10% the medians were 1.02 and 0.99": the README gives "0.99-1.02" without saying which is depth 1 and
    which depth 2; the assignment could not be verified from the README (out/wil50_261126_law.md not opened).
B8. sec6:260 "Estimates ... put the whole tree at 25,000 to 31,000 core-hours" (tho40-b's settings):
    docs/next_runs.md:224 has 1,036 (se 463) and 1,308 c7a CPU-days ("laptop, 3,322 dives, read as low") = 24,864
    and 31,392 h. The lower figure has a standard error of 45% and the upper is flagged low in the source; the
    draft's following sentence does hedge the comparison.
B9. sec5:113-120 (exactness tests: n = 17, "about 90 units a run", the kill points): coord/README.md and tests/
    were not run or read in detail. Could not verify the counts.
B10. sec2:214-220: the 0.53 for sko42 with strong branching is correctly hedged ("three ways at once", different
    code). OK as written; listed because sec5:181-183 then says "Strong branching thus saved CPU time" without the
    hedge (the two runs differ in root row, strong branching at depth 1, rule 10 at depth 2 and code: f801ef08
    against 4c0e166a; docs/next_runs.md:88-91).

---------------------------------------------------------------------------------------------------------------

## C. CONTRADICTIONS BETWEEN SECTIONS (summary; details above)

| quantity | one place | another place | record |
|---|---|---|---|
| the sko42 run | sec6 Table 1: sko42-261120b, 539.3 h | intro: 279 h; sec2 strategy and tab:bnb-const, sec4 tab:fleet: sko42-261124 | A5 |
| instances / notices, sko42 | sec4 tab:fleet: 4 / 1 | sec6:223: two workers reclaimed (5 hosts) | 261124: 4 / 1; 261120b: 5 / 2 |
| sko42 r12 against base | sec6:243 "differ in one setting" | sec2:252-255 "not separated from NLINES" | two settings (A7) |
| wil50 depth-1 node cost | sec3:101 "between 8.1 and 13.5 h each" | sec5:196 "6.8 hours on average" | mean 7.18 h (6.77 h strong branching) (A3) |
| sko49 | sec2:395, sec3:361 "solution in progress" | sec6:421 estimate run started, no result | estimate run only (A8) |
| sko49 estimate start | sec3:371 Dec 4 | sec6:422 Dec 3 | 05:02 UTC Dec 4 = Dec 3 PST |
| origin of the retry | sec6:220 "added for this case" (sko42) | sec2:367 tai35b | in tai50b.par on Nov 16 (A6) |
| CPU time | sec6:153 root included | sec4:195 merged units; root "reported separately" | root included (A10) |
| DNN at the root | sec2:56 omitted for nug30 and wil50 | sec6:152 sko42's root by QPB alone | A5 |
| eta, wil50 / tai50b | sec6 Table 1: .91, .47 | sec5 tab:eff: 91.4%, 47.2% | consistent (0.9145, 0.4718) |

---------------------------------------------------------------------------------------------------------------

## D. FORMULAS AGAINST THE CODE

| rule (draft) | code | verdict |
|---|---|---|
| cutoff, tolerance delta = 1.95 / 0.95 / 0 (sec2:76-78) | latest/qap.C:143-170 | matches |
| child made iff z^Q + U_ij < v - delta (sec2:33) | latest/branch.C:797, 867, 1096 | matches |
| Rule 4 score w_ij (sec2:102-109) | latest/branch.C:1703-1724 | differs in two details: A14 |
| Rule 10: s_ij, G, sum exp(LEXP s/G) over s > 0, least wins, tie to Rule 4's score (sec2:136-142) | latest/branch.C:55-78, 1725-1726, 1745-1750 | matches (code has exp(L(s - s_max)/G), a common factor) |
| Rule 12: two rankings, alternate merge starting with the first, ln m / median of max(U, z_ij - z^Q), 0.28 gate (sec2:144-153) | latest/bnb.C:459-483; branch.C:923-970 (k = 0.5 ln m / median U over children not eliminated), 1612-1633, 62-70, 2002-2009 | matches (gate: cutoff - z^Q > 0.28 max(|cutoff|, 1); fallback kr = kc = 1) |
| strong branching: shortfall = cutoff - max(z^D_ij, z^Q + U_ij, node bound), 0 if fathomed or dropped; sum s^P; least; tie to marginal score; P = 8 at root, 1 below; NCAND 4; NSB 150 (sec2:174-188) | latest/bnb.C:653-671, 776, 897-899; settings.C:85-90 | matches |
| give-up rule: omega, z_t + 5 a_1 omega/(1 - omega) < cutoff, from NGIVEUP, 110 at the earliest, CONFIRM deferral (sec2:296-311) | latest/dnn.C:2079-2114 | matches (the deferral is `hopeless_delay` iterations; 100 not checked in the caller) |
| ZONE test: cutoff - z^D <= ZONE |v| (sec2:285) | latest/bnb.C:1581-1582 | matches |
| hand-over rule: H(g) = m (HN0 + HB g^HP), HPHI gap/rate > H and rate dH/dgap < HKAPPA, not before max(HW, 200), nor before HW iterations of rising, ended at 400 if not moved; g in 0.001 |cutoff| (sec2:323-343) | latest/dnncut.C:870-887, 1085; defaults bnb.C:1637 {0,0,0,1.5,200,2,0} | matches (code also has a linear term A g, A = 0 in every recipe, as the draft's header says) |
| NPHASE = rounds x iters + freeze = 3,400 (tab:bnb-const) | latest/dnncut.C:1089 | matches |
| retry: unfathomed and more than 0.01 |v| below the inherited bound; without the pool, then cold (sec2:364-367) | latest/bnb.C:1546-1569 | matches |
| strategy selection and relative gap (sec2:380-389) | latest/bnb.C:1071-1087 | matches (the code also forces row 1 at the root) |
| survivor law (eq:law), epsilon = 0.1 (sec3:156-162) | latest/estimate.C:177-198; settings.C:96 | matches (s from v, not from the cutoff: a constant, as the draft's comment says) |
| estimate (eq:est), 400 bootstrap replications, 5-95%, jackknife over 20 groups (sec3:176-194) | coord/dives.py:215-270, 440-447 | matches |
| eta = CPU / (slots x wall) (sec4 eq:eta) | paper's own definition; the coordinator prints "slots busy" = attempt wall / (slots x wall) (46.9, 93.0, 86.6, 93.9, 91.6%) | all table values recompute; see A10 for the root |
| lease 30 min, renewed every 60 s; unit dead after max_attempts; name limit 255, 126 generations | coord/worker.py:137-170; coord/coordinator.py:313-320; coord/backend.py:47-56 | match (30 min, 60 s and "three" are recipe settings, not read from a run's config) |

---------------------------------------------------------------------------------------------------------------

## E. CHECKED AND FOUND CORRECT

### Tables (every entry)
- sec6 Table tab:stats (5 rows x 7 columns): nodes, wall hours, core-hours, core-years (/ 8,766), slots, eta, all
  from results.txt's coordinator line. 4.394 / 30.348 / 4.625 / 27.573 / 125.226 h; 132.66 / 3,596.93 / 539.32 /
  6,794.60 / 30,117.74 h; 0.0151 / 0.4103 / 0.0615 / 0.7751 / 3.4357 y; eta .4718 / .9260 / .8638 / .9370 / .9145.
- sec6 Table tab:opt: incumbents (recipe.sh UB), values (results.txt, compare.txt "PASS: the optimum"), and the five
  permutations: each equals QAPSOLN/NAME.sln, is a permutation, and evaluates to the stated value with A the first
  matrix of qaplib/NAME.dat (458,821,517; 608,215,054; 15,812; 240,516; 48,816). (With the matrices swapped it does
  not.)
- sec6 Table tab:nug30: thesis 11,892,208,412 nodes (nb_thesis.txt:7569), 597,872 s = 6.92 d, 652.7 workers,
  218,823,577 s (7626-7633); preprint Table 7 (a.txt:1065: 1.19E10, 6.92, 653, 1009); laptop log 856 nodes, 586.81
  s, 82.83 s, 8 workers; runs/nug30-c7a 3,688 nodes, 2,544.94 s, 325.03 s, 16 slots.
- sec2 Tables tab:bnb-stratA and tab:bnb-stratB: every entry against tho40c_sb.par and
  wil50_d2r10_g150xl2_sb.par; the footnote (Rule 2 in the last row) against tai50b.par at 749b36b2 and tai60b.par
  at 316361fc in qap:.
- sec2 Table tab:bnb-const: all seven columns against the .par files and the defaults in latest/settings.C and
  bnb.C:1637 (correct for the files named; the sko42 column is not the Table 1 run's: A5).
- sec2 Table tab:bnb-effect: tho40 22,895 / 31,594, 1,312 / 9,796, 877 / 3,894 (bound_lab/laptop/README.md:36-38;
  3.23 and 8.11); nug30 3,688 / 3,030, 1,674 / 2,197, 1,221 / 1,895, 1,302 / 1,667 (bound_lab/nug30_phase/README.md:
  13-17; base2 3,083 = +1.7%).
- sec2 Table tab:bnb-levels (wil50, 14 rows + total): every entry recomputed from results.txt; row 13-47 and the
  totals; "phases = nodes left open at every level 1-46" true; 66% / 68%, 88% / 91%, 92%, 8.2%, 73% (72.5), 45%,
  54%.
- sec3 Table tab:record: the six Q rows against estimate.txt (nodes, time, ranges); the run columns; all 20 ratios
  (1.46, 1.05; 0.09, 0.11; 0.69, 0.76; 0.69, 0.66; 0.76, 0.84; 1.36, 1.01; 0.79, 0.60; 2.23, 6.22; 0.37-0.92,
  0.25-0.62; 0.31, 0.34). tho40 K: 215 x 24 = 5,160, 82 x 24 = 1,968. tai50b 140 (60-350), tai60b 29,357 and 400
  (200-850): docs/next_runs.md:131, 195, 365. NOT checked at the source: tai50b's 12,023 nodes, the "39 dives", the
  wil50 P row (refit.txt), the dates.
- sec4 Table tab:fleet: slots, host directories and notice counts (0, 1, 1 for sko42-261124, 7, 23).
- sec5 Table tab:eff: units, hours, CPU per unit (67, 310, 135, 93, 402, 689) and eta (47.2, 92.6, 86.4, 46.4, 93.7,
  91.4%).

### Abstract, introduction, conclusion
28 h / 263 / 6,795; 4 h / 64; 30 h / 128; 5.2 days / 30,118 / 3.4 core-years; "almost seven years" (218,823,577 s =
6.93 y); 83 s (but A11); 279 core-hours is sko42-261202-r12 (A5); "factor of three" (30,117.7 / 10,145.1 = 2.97);
"two minutes' notice" (notice 11:35:33Z for termination at 11:37:26Z in steps.txt).

### Running text (numbers checked at the primary record and found right)
sec6: tai50b start 22:53:25Z = 2:53 pm, end 04:35:08Z = 8:35 pm, no notice; 92.5%; 570 nodes, 58.5%; 40 of 50
children fathomed, 16 + 24; root 71 min; six solves (8,216, 8,206, 6,629, 5,085, 6,629, 7,135 nodes; 116.5, 104.0,
113.9 h; 68.8 and 50.7 M2 Pro h; 10 and 8 processes); the two 6,629-node runs Nov 18 and Dec 1 PST. tai60b: 9:14
pm, reclaimed 13:57:36Z = 5:57 am, replaced 14:31:58Z = 6:31 am, 34 min, end 13:11:11Z = 5:11 am Nov 18; 60
children, 55 fathomed; 155,549 and 175,311; 44% and 24%; 6.2%, 56.5%; QPB 5,088; 29,357 nodes, factor 11.3 and
9.0; 12 and 17 levels; root gaps 0.36 and 0.73; 27.1 times; root 89 min; 256 GiB. sko42: first run 5:13 pm Nov 19
(creation), 12 h 48 min, 756,482 nodes, 1,631.6 h, -36,269 against 15,640, 236,000 nodes and 387 h; second run
6:40 am to 11:24 am Nov 20, 7 + 2 x 64 slots, 2 notices, 93.6%, 83.6%; 324 h = 0.60; Nov 24 run 68,312 nodes,
326.9 h, 0.53 and 0.61, 9.4%; Dec 2 runs 67,641 / 310.4 and 57,451 / 278.7, 5.58 h, eta .70, 15.1% and 10.2%;
Fujii 6,019,419 nodes, 5.12e5 s x 5,184 / 3,600 = 737,280. tho40: tho40-b 8:46 am Nov 14 to noon Nov 16, 51.1 h,
3,325,118 nodes, 3,232.4 h, 61,541 open, 240,518; main run 8:40 am, root 3 h 25 min, run from 12:13 pm, 7 notices
(12 hosts), one commit, 240,516 at 03:00:14Z = 6 h 47 min, end 3:47 pm Nov 23; 1,895,776 nodes and 72.2% at depths
5-7; 91.7%; 8.3%, 64.8%, 44.2%; 13 strong-branching nodes, 0.29%; forecast 6,844 h and 3,704,675 nodes (0.7% and
+36%), other root row (r26 against r2); 4.11%; 9.0 s a node. wil50: 7:05 am Nov 26 to 12:26 pm Dec 1; three
coordinators (commits 28177ac8, 125ff0f7, 2b81342a); stop 01:25:56Z = 5:26 pm Nov 28, resumed 05:22:09Z = 9:22
pm, 3 h 56 min; 263 to 217 core-hours an hour; exit 03:59:12Z = 7:59 pm Nov 30, third running 06:00:15Z = 10:00
pm; 35 workers, 23 notices; 240.5 cores on average; 48,816 at 18:15:48Z = 10:15 am, 123 h 03 min in, 2 h 11 min
before the end; 65.9% and 68.3%; 91.8%, 8.2%, 72.5%, 45.2%; 101.6 h = 0.34%; forecast 10,145 (7,013-14,443), 2.97
and 3.20; 1.06%; 90% and 40%; 25%; 33.2 s. 2000 problems: kra30b 1,686 / 651, kra32 10,807 / 5,603, tho30 11,205 /
3,942, tai35b 922, tai40b 733; 5.14E9, 1.67E10, 3.43E10; 2,620,547 and 278,465; BKV + 2 and "within 15%" in the
preprint (a.txt:1101, 1117); ste36 "outstanding open challenge" (a.txt:1243-1246). Verification: QPB 7 and 6;
157,418 units; popped 387; path checks (tho40c Nov 16, sko42 Nov 17 with the Nov 12 settings, wil50 Nov 24 ending
at another optimal permutation, none for tai-b; all without sb.*). Open problems: sko49 2.24% against 2.03%; four
readings 17,000 / 31,000 / 40,000-70,000 / 85,000-165,000 (docs/next_runs.md:19-22); tai80b 46% against 81%; tai30a
6.12% and 34,000,579 nodes.
sec2: strong-branching costs (3,216 solves / 70,421 s; 4,080 / 365,729 s; 3,590 / 110,891 s = 9.4%); root of
sko42 504 against 213 solves; 68,312 against 128,431 = 0.53; 11 of 12 (sb_depth1/README.md:57); line truth (1,584 =
696 + 888 subtrees, -0.55 to 0.60, 0.71 to 0.93, ranks 1 to 5, 0.60 to 1.00); tai60b 18-27% and 97 nodes at depth
7; Rule 12 on tai50b 7,135 against 6,629 (+7.6%, +9.5%, 13 branchings); 0.51 for Rule 10 (comment in
sko42_d2r10_sb.par:113; logs not in the repository, as the \todo says); 48 nodes, 3 fathomed; HN0 19.1, 20.5,
20.6; 2.4 to 4.6 times; 6 of 894; zones 14,431 and 586; tai50b 8,216 to 6,629 = -19%, identical through depth 8;
sko42 zone comparison (3,885 subtrees, 1.02, 0.65, 2.7% against 9.1%); wil50 133 nodes, 1.07 (1.02-1.14), 1.16
(1.13-1.18).
sec3: 133 h to 30,118 h; nug30 2000 estimate 13,913,619,194 nodes and 1.91134e8 s, ratios 1.17 and 0.87; 10,264
dives, 153 / 2 at depth 6, 2 / 0 at 7; replay of the 2000 design on tai60b (20,000 dives, 2.6%, 0.09, 0.06-0.12,
level 7 of 57); 1.02, 19,329 dives, 4.7 times; 2.7 h a survivor dive; slopes 0.027-0.031, 23-26 units, 0.001;
sko49 sampling 1 / 0.15 / 0.1 / 0.03 and two dives; replay 0.95, 90%, factor 2; 1.01, 75%; 0.99-1.04; tai60b 1.2
and 20-30%; sko42 514 against 493, 0.42 / 0.63 / 0.80, deepest dive at depth 6, 85% in one dive; tho40 828 of
1,108; 2,795 of 6,307 = 44%; 35% in ten dives; 2.9 and 0.81; 0.71; tho40 tuning 137 nodes (48 + 89), 1.04
(0.98-1.09), 1.05 (1.03-1.08), 1.61 (1.57-1.67); wil50 1.25; 14,443 / 30,118 = 0.48.
sec4: 8 h 43 min; 38 instances, 35 workers; 8,216 against 8,206, the same through depth 5; 2.3 GB for tai60b
(recipes/defaults.txt:33); 263 = 4 x 64 + 7; 13,557 merges in 11.1 min; six restarts in place (5 + 1 in steps.txt).
sec5: 10.3 MB (1601 x 1602 x 4 bytes); tho40-b eta 98.8%; 2.8 of 5.2 h, at most 12 of 135 slots; 1.65; root 3 h 25
min and 4.9 h (17,452 s); 31.1 h from launch; 6.8 h; first merge at 2h08m04s, 263 held at 3h20m44s; 0.5% (172 of
32,935 slot-hours); 402 and 689 s, 45 and 21 nodes a unit; 21 units a minute; 125.2 h against 51.1 h; 12 hours;
13.5 h node restarted nine times (coord/worker.py:286); 126 generations, 255 characters (coord/backend.py:47-52);
4.7 s, 12.6-12.8 and 14.8-17.6 a minute, 851 at 5:02 am and 2,086 at 11:20 am (Pacific, as the source), 90,000
entries, 0.18 s, 3,494 units in 10.4 min, 12.6 h at 40 a minute, 336 against 40 = eight times, 20,000-unit test.

### Not checked
The reference list (refs.tex) and the bibliographic details marked "(verify)"; the provenance paragraph of sec6
(years, grid sizes other than the cut.grid settings, Euclidean / Manhattan distances); sec3's solve-phase lengths
(0.3 to 10 h) and "Since November 19"; the root children counts 12 / 12 / 15 / 50 / 60 beyond results.txt level 1
(which agree); anything requiring the runs' stores.
