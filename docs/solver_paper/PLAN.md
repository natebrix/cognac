# Solver paper: plan, notation and rules for every section

Working title: "Solving large quadratic assignment problems with an extended doubly nonnegative bound"
(Brixius and Goux). Companion of the bound paper (`/home/user/qap/docs/dnn_plus/dnn_plus.tex`, cited as
`\cite{bound}`), modelled on Anstreicher, Brixius, Goux, Linderoth 2000/2002 (`\cite{abgl}`; preprint text at
`notes/` is summarised in `notes/style_2000.md`). Nathan will rewrite to taste: the draft must be complete,
accurate and plain.

## Files
- `main.tex`: preamble, abstract, Section 1, conclusion, bibliography. Sections are `\input`:
  `sec2_bnb.tex`, `sec3_estimator.tex`, `sec4_platform.tex`, `sec5_solver.tex`, `sec6_results.tex`.
- `notes/*.md`: seven review reports (Dec 5 2026) with file:line sources. Use them first; go to the
  repository (`/home/user/cognac`) only for what they lack. `./build.sh secN_name` compiles one section alone.

## Outline (mirrors abgl section for section)
1. Introduction (main.tex)
2. The branch-and-bound algorithm: the two bounds at a node (QPB then DNN+, by citation: only the properties
   the search uses); polytomic branching, U, elimination, symmetry; the rules as labelled paragraphs "Rule k:"
   (2000's 2 and 4 recalled; new 9, 10, 12; strong branching on the DNN bound as the counterpart of Rule 4);
   the bounding policy at a node (give-up, zone, phase stopping/hand-over, penalty, warm start, inherited pool,
   retry) as the counterpart of 2000's NFW parameters; the strategy tables by gap and depth; a per-level summary
   table of one run; what changed in the code since 2000.
3. The branch-and-bound tree estimator: Knuth's procedure (one pseudo-code block), 2000's g^q sampling and
   breadth-first start; why it fails on DNN trees; survivor dives and the estimate-then-solve flow; replay on
   finished trees; the record of estimates against actual runs, misses included; tuning runs.
4. The computing platform (counterpart of "Computational grids"): properties; 4.1 the resources (Spot
   instances, queue, ledger, store); 4.2 the coordinator paradigm (units, leases, exactly-once merge, restart
   by replay, incumbent); statistics and the definition of efficiency.
5. The parallel QAP solver: 5.1 considerations (goals (I)-(IV) and how units meet them: siblings kept
   together, parent states stored once, checkpoints, stealing); 5.2 what was learned in production (start-up,
   merge rate incident, long nodes), each with its measured number.
6. Computational results on large problems: table of solution statistics; table of optimal values; one
   paragraph per problem in the order solved (tai50b, tai60b, sko42, tho40, wil50); nug30 2000 against 2026;
   verification; what remains open (sko49 in progress, ste36, tai80b, tai-a).
7. Conclusions (main.tex).

## Notation (fixed; do not introduce clashes)
- From the companion, unchanged: QAP(A,B,C), Pi, X, x_ij (facility i at location j), n, m free facilities at a
  node, `\inner{.}{.}`, Y, Z, R, L, V, beta, theta, regions S, moments p^S, W^S, `\DNN`, `\DNNp`, `\QPB`,
  "certified", "cutoff", "zone", "pool", "give up", BKV.
- New here: depth d = n - m; v incumbent value; \delta the fathoming tolerance (1.95 even data, 0.95 integer,
  0 otherwise); cutoff \bar v = v - \delta; z the bound at a node (z^Q for QPB, z^D for DNN/DNN+ when both
  appear), z_0 the root's QPB bound, z' the bound a node inherits, z_{ij} a prospective bound for the child
  (i,j); relative gap g = (v - z')/(v - z_0); U the QPB dual (reduced-cost) matrix, with
  tr(AXB+C)X^T >= z^Q + <U,X>; shortfall s_{ij} = max(0, \bar v - z_{ij}); \bar x the DNN marginals
  (\bar x_{ij} = Y_{0,(ij)}); "line" = a row or a column, defined once in Section 2.
- Estimator: node \alpha, root \alpha_0, tree \mathcal{T}, cost C(.), children D(\alpha), weights d_k,
  n_k = |D(\alpha_k)|, sampling probability p(\alpha), exponent q, M dives (never m).
- Parallel run: efficiency \eta defined by formula; everything else in words. Do not use bare S, T, W, N, K,
  p, z_i in a second sense.
- Macros available in main.tex: \QPB \DNN \DNNp \GL \LAP \R \Sym \tr \vecop \inner{}{} \todo{} \bv (= \bar v).

## Style (from notes/style_2000.md sections 3 and 6: read them)
- "we" for choices and observations; passive with the system as subject for what was run; own earlier papers
  cited in the third person by number. Present tense for the algorithm, past for runs.
- Prose first; rules as bold run-in paragraphs; strategies as tables; one pseudo-code block in the whole paper
  (the estimator); goals as (I)-(IV). Captions are short noun phrases; interpretation goes in the text.
- No hype words, no contribution bullets, no future-work section, no code, no command lines, no file names,
  no setting names in the text (use the paper's own parameter names; setting names may go in % SOURCE comments).
- Plain sentences. No em-dash asides, no "not X but Y" constructions, no rhetorical questions.
- Use they/them for any person whose pronouns are unknown.

## Evidence rules (strict)
- Every number carries a LaTeX comment `% SOURCE: file (section)` on the line after it.
- Keep three things apart in the text: what is from the 2000 work, what is from the literature, what is new.
- State the design behind each measured effect: whole runs side by side at one commit; whole runs at different
  times; paired subtrees; a few subtrees; single nodes. Say so when evidence is thin. Negative results get one
  plain sentence with the reason.
- CPU time is solver CPU seconds on one AMD EPYC 9R14 core with all cores loaded ("EPYC core-hours"); it is
  not normalized to a benchmark. Say this once where first used. Laptop figures are Apple M2 Pro.
- Never give a dollar cost. Never write an AWS account number. Never claim a check that was not built
  (see notes/coordinator.md section 6.3).
- Anything missing from the record: `\todo{what is needed}` in the text, not a guess.
- sko42 was not open (Fujii et al. 2021). tho40, tai50b, tai60b, wil50: the repository's literature search
  found no published proof; say "to our knowledge" and leave `\todo{check QAPLIB's current listing}` once.
- sko49 is in progress: no result.

## Revision of Dec 5 (Nathan's direction)
- Sections 4 and 5 are one section, "The computing platform and the parallel solver" (`sec4_platform.tex`,
  labels `sec:platform`, `sec:efficiency`, `eq:eta`, `tab:fleet`), about 2.5 pages. No account of production
  defects and no deep detail of the distributed implementation.
- Re-solves of problems solved before are reported as results only, unless they make a point about the algorithm.
- Results are organised by comparison: the problems of 2000; larger problems solved previously; problems solved
  for the first time; open problems. Tables and plots carry the comparisons (`figs/`, each with its script).
- The estimator section is short (about 2,500-2,900 words): it is not a primary contribution.
- Symmetry files: validated case by case by the authors, as in 2000; not discussed beyond how symmetry is used.
- An alternative draft by another system was consulted for presentation only; no number comes from it.
