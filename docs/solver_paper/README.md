# Solver paper: status (Dec 5, 2026)

`main.tex` (33 pages; `./build.sh` builds `main.pdf`) is a complete first draft: abstract, seven sections,
11 tables, one figure, one pseudo-code block. It follows the 2000 paper's structure section for section
(`PLAN.md`), uses the bound paper's notation, and keeps the code's rule numbers (2, 4, 9, 10, 12).

How it was made: seven review reports (`notes/*.md`: branching rules read from the code, the experimental
record of the rules, node processing, the estimator, the coordinator, the results, the 2000 papers' structure
and style), section drafts from those reports, a consistency edit, and an independent fact-check
(`notes/factcheck.md`: about 150 numbers and every table entry checked against the run records; 15 errors
and 10 overclaims found and corrected). Every number in the .tex has a `% SOURCE:` comment.

Not done: figures in the 2000 manner (workers over time, queue size, estimator per level); normalisation of
CPU time to a benchmark machine; anything that needs a new run.

## Open items (the red `\todo`s in the PDF)

- `intro.tex`: Check against the current QAPLIB listing before submission.
- `sec2_bnb.tex`: It is not known whether the binary of the 2000 runs had the ranking defect.
- `sec2_bnb.tex`: The trials behind P = 8 at the root (nug30, tho30, tho40) are quoted in the solver's documentation from a branch that is not in the repository; rerun or cite them.
- `sec2_bnb.tex`: The logs of the five-subtree comparison of Rules 9 and 10 on sko42 are not in the repository.
- `sec2_bnb.tex`: Decide with Section (ref) which nug30 run the nug30 column should describe: the column is the current strategy, and the run of November 8 used Rule 2 in the last row and the DNN bound at depths 1 to 7 only.
- `sec2_bnb.tex`: Confirm from the two versions that only the estimator differed: the later one is not in the repository.
- `sec3_estimator.tex`: the thesis does not state the nug30 estimate's time unit, and its Table 5.2 gives 218,366,867 s for the run; confirm both against the 2002 paper before printing the ratio 0.87
- `sec3_estimator.tex`: dives after the first two are allocated from the dives' own results; check whether the unbiasedness claim for ((ref)) needs a qualification for this
- `sec3_estimator.tex`: Table (ref): the wil50 row of method P is in the core-hours of the machine it was measured on (22.5 s per node assumed); convert to EPYC core-hours or say so. The tai60b estimate was 279 core-hours on another machine (ratio 0.08) before its conversion to ``about 400''.
- `sec3_estimator.tex`: result of the sko49 estimate run (nodes, time, range, the estimator's own cost), and, when sko49 finishes, its row in Table (ref)
- `sec5_solver.tex`: read the same record for tai50b, tai60b, sko42 and tho40 from the store; none is in the repository. For wil50 the result of the check is a sentence in the run's notes: rerun it and keep its output
- `sec6_results.tex`: Replace by, or add, the permutation each run itself found: they are in the runs' stores and were not recorded with the results. For wil50 say whether the solution found is the one printed, its image under the grid's symmetry, or the second solution of value 48,816 mentioned below.
- `sec6_results.tex`: The replacement was started from a later version of the code than the launch: state what differed, and that the bounding code did not.
- `sec6_results.tex`: State, from a comparison of the three versions, that the bounding code was the same in all.
- `sec6_results.tex`: Run nug30 from 6,126 with the present code and report it in Table (ref).
- `sec6_results.tex`: Before submission: a second complete solve of tho40, tai60b and wil50, with another row at the root or another family of regions; the path check with the exact settings of the tho40 and wil50 runs, and one for tai50b and tai60b; the count of parentless nodes and missing units for the tho40, tai60b, tai50b and sko42 trees, and for wil50 the output of that check and a count of the 387 discarded nodes on the tree; the optimal permutations found by the runs.
- `sec6_results.tex`: verify and cite: ste36a by Brixius and Anstreicher, ste36b and ste36c by Nystr\"om
- `concl.tex`: To be written by the authors. It should state the contributions of the AI systems used in this work (see the bound paper's acknowledgements), and credit Kurt Anstreicher and Jeff Linderoth for the 2000 work on which this builds.
- `refs.tex`: verify
- `refs.tex`: verify
- `refs.tex`: verify
- `refs.tex`: verify
- `refs.tex`: verify
