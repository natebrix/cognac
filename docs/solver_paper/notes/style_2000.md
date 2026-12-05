# Structure and style guide from the 2000-2002 papers, for the 2026 solver paper

## 0. Sources, and what was and was not obtained

| item | status |
|---|---|
| (A) Anstreicher, Brixius, Goux, Linderoth, "Solving large quadratic assignment problems on computational grids", Math. Programming 91 (2002) 563-588 | Full text read. Preprint PDF (26 pages, Math. Programming manuscript style) from `https://optimization-online.org/wp-content/uploads/2000/10/233.pdf`; saved as `(session scratchpad)/dl/oo233/233.pdf`, text in `a.txt` beside it. All quotes of (A) below are from this preprint, not the published version (which may differ in small edits). |
| (B) doi 10.1007/PL00011402 | Identified through Crossref: K. M. Anstreicher and N. W. Brixius, "A new bound for the quadratic assignment problem based on convex quadratic programming", Math. Programming 89 (2001) 341-357. It is the QPB bound paper, not the OMS branch-and-bound paper. **Full text not obtained**: the Springer page returns a client challenge, OpenAlex and Semantic Scholar list it as closed with the abstract withheld, it is not on optimization-online, nathanbrixius.com/papers/ has only the thesis, and CiteSeerX and the Internet Archive did not answer. Section 2 below therefore describes (B) through thesis chapter 2 (`/home/user/qap/docs/sources/nb_thesis.txt`, lines 2723-4470), which covers the same material. Nothing below is a verbatim quote of (B). |
| Thesis (Brixius 2000) | Read: contents, ch. 2 (bound), ch. 3 sections 3.5-3.7 (branching), ch. 4 opening, Table 5.7, Appendix A (notation). |
| Companion draft `/home/user/qap/docs/dnn_plus/dnn_plus.tex` | Read: lines 37-736 (abstract, Sections 1-5 and the start of 6) and the Conclusion (943-979). |

The third 2000 paper, Brixius and Anstreicher, "Solving quadratic assignment problems using convex quadratic programming relaxations" (OMS 16, 2001), is reference [4] of (A) and the source of the serial algorithm; it was not fetched. Thesis ch. 3 covers it.

A caution on symbols: `pdftotext` drops most Greek and calligraphic glyphs of (A). I checked two pages as images: the tree node is the Greek letter alpha (root alpha_0), and the MW statistics T, W, N are calligraphic. The efficiency symbol is dropped everywhere in the text; I believe it is eta but did not confirm it.

---

## 1. Paper (A): structure

### 1.1 Outline with lengths (preprint, 26 pages: 24 of text, 2 of references)

| section | pages | share | paragraphs (approx.) |
|---|---|---|---|
| Abstract, key words | 0.2 | 1% | 1 (5 sentences) |
| 1. Introduction (ends with an unnumbered "Notation." paragraph) | 2.6 | 11% | 7 + notation |
| 2. The branch-and-bound algorithm (no subsections) | 4.6 | 19% | 15, with Rules 2 and 4, a parameter list, Tables 1-3 |
| 3. The branch-and-bound tree estimator (no subsections) | 4.5 | 19% | 12, with the procedure, Theorem 1, Table 4, Figs. 1-2 |
| 4. Computational grids | 3.1 | 13% | |
| 4.1 Grid computing toolkits | 1.2 | | 5, Table 5 |
| 4.2 The master-worker paradigm | 1.6 | | 6, two displayed formulas |
| (4, lead-in before 4.1) | 0.4 | | 2 + a 4-item list |
| 5. The grid-enabled QAP solver | 5.0 | 21% | |
| (5, lead-in) | 0.2 | | 1 |
| 5.1 Grid computing considerations | 1.3 | | 5, list (I)-(IV), Fig. 3 |
| 5.2 Tuning the parallel QAP solver | 3.5 | | 9, Figs. 4-5, Table 6 |
| 6. Computational results on large problems (no subsections) | 4.0 | 17% | 12, Tables 7-8, Figs. 6-7 |
| 7. Conclusions | 0.2 | 1% | 1 (4 sentences) |
| Acknowledgements | 0.3 | | 1 |
| References | 2 | | 50 entries, numbered, alphabetical |

Counts: 8 tables, 7 figures, 1 theorem (Knuth's, stated without proof), 1 pseudo-code procedure, about 10 displayed formulas in total. Only Sections 4 and 5 have subsections; there are no sub-subsections and no appendix.

### 1.2 Abstract (verbatim, 5 sentences)

> "The quadratic assignment problem (QAP) is among the hardest combinatorial optimization problems. Some instances of size n = 30 have remained unsolved for decades. The solution of these problems requires both improvements in mathematical programming algorithms and the utilization of powerful computational platforms. In this article we describe a novel approach to solve QAPs using a state-of-the-art branch-and-bound algorithm running on a federation of geographically distributed resources known as a computational grid. Solution of QAPs of unprecedented complexity, including the nug30, kra30b, and tho30 problems, is reported."

Shape: problem is hard; instances open for decades; two ingredients needed; what this article does; what is reported. No numbers at all in the abstract (the 7 years and 650 workers are kept for the introduction). Key words: four.

### 1.3 How the introduction is built (7 paragraphs + notation)

1. **Definition first, no motivation sentence before it.** Opens "The quadratic assignment problem (QAP) is a standard problem in location theory." then the Koopmans-Beckmann sum, then the trace form QAP(A,B,C) with the standing assumption "Throughout we assume that A and B are symmetric", one sentence of applications, one pointer to surveys.
2. **Difficulty.** NP-hard; "Problems of size n = 20 are challenging, and problems with n = 25 have been until very recently the practical limit". Heuristics in one sentence with four citations, and a mild caveat on their variability.
3. **Exact methods and bounds.** B&B dominates; polyhedral methods "at this point is not competitive". A catalogue of bounds (GLB, LP, dual-LP, eigenvalue, SDP) with a one-clause verdict on each. Ends on the criterion that organizes the whole paper: the relation "between the quality of a bound and its computational cost", and "the quality of the branching information that bound computations provide".
4. **The authors' own prior work, in the third person by citation number.** "A new convex quadratic programming bound (QPB) for the QAP was introduced in [1], and incorporated into a complete B&B algorithm in [4]". The claim of standing is hedged and names the rival: "state-of-the-art performance, being rivaled only by the dual-LP based algorithm of Hahn et al."
5. **History of landmark solves on parallel hardware**: the Nugent set since 1968; nug20 in 1995 on 16 processors; nug21/22 on up to 96; nug25 in 1998 with a 128-processor machine. Each with machine and year.
6. **The platform idea**: supercomputers are limited by "expense and lack of availability"; grid computing defined in two sentences; then advantage and disadvantage stated as a balanced pair ("The advantage ... The disadvantage ...").
7. **Roadmap and headline results in one paragraph**: "In Section 2 we review ... In Section 3 we consider ... In Section 4 we give ... In Section 5 we describe ... In Section 6 we give ...". The key figures are embedded in the roadmap: "over 2500 CPUs", "an average of 650 worker machines were utilized over a one-week period, providing the equivalent of almost 7 years of computation on a single HP9000 C3000 workstation", tho30 "over 15 years". It ends with the one strong claim of the paper, hedged: "To our knowledge these are among the most extensive computations ever performed to solve discrete optimization problems to optimality."
8. **"Notation."** as a run-in paragraph: tr, the dot product A • B = tr(AB^T), Kronecker product, vec, e, |D|, and the convention that a problem's name also denotes its optimal value.

There is no bulleted list of contributions and no "our contributions are" sentence. The contribution is positioned by sequence: the bound exists [1], the serial code exists [4], this paper is the grid implementation plus the extensions it needed (gap-based strategies, the estimator).

### 1.4 Section summaries

**2. The branch-and-bound algorithm.** Recalls QPB in one display and four sentences (Q = B⊗A − I⊗S − T⊗I, V, the inequality PB ≤ QPB ≤ QAP) and sends the reader to [1]. Recalls the Frank-Wolfe computation and why it is attractive despite poor asymptotics, and states the one property the branching uses: a bound z and a dual matrix U ≥ 0 with tr(AXB + C)X^T ≥ z + U • X, hence z + U_ij > v fixes X_ij = 0. Defines polytomic row and column branching, then Rules 2 and 4 as labelled paragraphs "as they would be implemented at the root node, using row branching", followed by one paragraph interpreting them (Rule 4 as strong branching and as look-ahead). Then symmetry (sets J1, J2, J3), the parameter list (NBEST, NFW1, NFW2, NFW3, UPDATE), depth-based strategies (Table 1) and what is "noteworthy" about them, the limitation of depth alone that motivated gap ("two nodes on level 5 might both fail to fathom, with gaps ... equal to .1 and .7 of the gap at the root"), the definition of relative gap g, the gap-and-depth strategy (Table 2) with its advantage and its "main disadvantage", a paragraph of smaller code changes (floating-point LAP solver), and the per-level summary output (Table 3) with the observation that Rule 4 is used on 0.1% of nodes but takes 27.4% of the time.

**3. The branch-and-bound tree estimator.** Gives two reasons an estimator is needed (choosing parameters without solving; knowing the time before committing resources). Presents Knuth's procedure as pseudo-code and Theorem 1 (unbiasedness). Shows it working on nug20 (Table 4: errors −2.2% and +6.9%), then failing on nug25 (Fig. 1: −37% nodes, −27% time, nothing below level 9), quoting Knuth's own warning. Draws the consequence for earlier work ("past work ... has tended to underestimate the difficulty of large problems like nug30"). Introduces importance sampling with p proportional to g^q, shows q = 2 on nug25 (errors +10% and −1%, dives reach level 12; Fig. 2: mean depth 5.25 to 6.62). A paragraph on why the sample standard error is a poor accuracy indicator under skew. The breadth-first start to depth NBFS and its two benefits. Closes with the use made of it: "approximately 5-10 years of CPU time on a single HP9000 C3000 would be required to solve the nug30 problem", and the decision that followed.

**4. Computational grids.** Defines a grid, compares it to a power grid, lists four properties as a dashed list (dynamically available, unreliable, weakly linked, heterogeneous). 4.1: what resource-management software does; Condor (owner policy, cycles "that would have otherwise been wasted", flocking), its drawback, Globus and glide-in as the bridge; the resulting pool (Table 5, 2510 CPUs, one dated remark about a Top500 rank). 4.2: master-worker defined in three sentences; why B&B and fault tolerance fit it; the MW class library (three abstract classes named), its communication options and which one was used, master checkpointing, and the performance statistics: benchmark task sent to every worker, normalized CPU time T, wall time W, worker uptime U_i, task time t_j, average workers N = sum U_i / W, parallel efficiency = sum t_j / sum U_i.

**5. The grid-enabled QAP solver.** Lead-in states the aim and that design choices will be justified "through a suite of experiments". 5.1: four goals (I)-(IV) for a master-worker algorithm at this scale; the "parallel depth-first oriented search strategy" (deepest node to a worker, depth-first for t_max seconds, remainder returned) and how it meets each goal, goal by goal; a closing caveat that depth-first can explore more nodes in general, neutralized here because a very good solution is known. 5.2: a tuning narrative on nug25, each experiment being seven solves: initial efficiency 41.8% ("surprisingly low"), diagnosis from logs (many fast tasks, master contention), then three remedies in order with the efficiency after each (re-order children by gap: 66.1%; finish-up phase with d_max = 5, g_min = 0.28: 82.1%; second finish-up: 84.8%), then two measures against an empty master pool (grain size reduced below s1 = 100 nodes; "lazy best-first" re-sort below s2 = 3000) giving 85.6%. Table 6 summarizes with means and standard deviations; three numbered observations ("First ... Second ... Third ...") and the wall time ("approximately 80 minutes" on about 200 processors).

**6. Computational results on large problems.** Two-sentence recap, then the history of the Nugent problems and of earlier solves by bound type. Then Tables 7 and 8, the incumbent convention (BKV + 2, so the algorithm "must recover an optimal solution of the problem, in addition to proving optimality"), definitions of each column, and a statement on estimator accuracy ("within 15% of the actual time"). Then the problems in the order solved, one paragraph each: nug27/nug28 (constructed, heuristics for BKV), nug30 (dates and times of start and finish, five interruptions and their causes, resumption from checkpoint, Figs. 6 and 7, one "remarkable statistic"), kra30b and kra32 (origin, the division of the distance matrix by 5, symmetry explains relative ease, a by-product result about kra30a), tho30 (harder; root gaps 17.1% vs 12.4% offered as explanation). Ends with what remains open and why: tai25a/tai30a (not practical, with the reason from the estimator), esc32, ste36 as "an outstanding open challenge".

**7. Conclusions.** One paragraph, four sentences: "Three advances were vital" (the bound, the "intelligently engineered" B&B, the parallel implementation); an opinion marked as such ("In our opinion"); "To date this power has been largely untapped."; a hope that others will follow. No summary of numbers, no future-work list.

### 1.5 Inventory of tables and figures

| # | caption | columns / axes | used to show |
|---|---|---|---|
| Table 1 | "A depth-based branching strategy" | Depth, Rule, NFW1, NFW2, NFW3, NBEST, UPDATE; 4 rows | what a strategy is; expensive rule shallow, cheap rule deep |
| Table 2 | "A branching strategy based on gap and depth" | Gap, Depth, then as Table 1; 6 rows | the paper's extension; the strategy used in every later run |
| Table 3 | "Summary output from solution of nug25" | Level 0-22; fraction of nodes under each of six rule/parameter sets (4a, 4b, 4c, 2a, 2b, 2c); total Nodes; Time (s); footer rows Nodes and Time per rule in E-notation | where the rules are used and what they cost (0.1% of nodes, 27.4% of time) |
| Table 4 | "Actual vs. estimated performance on nug20" | Level; Actual nodes, time; Estimated nodes, time; Total row | plain Knuth estimator is good on a medium problem |
| Table 5 | "A computational grid" | # CPUs, Architecture/OS, Location, Access Method; total 2510 | the pool and how each part was reached |
| Table 6 | "Performance statistics for MWQAP on nug25" | columns Initial, w/R, w/R/F1, w/R/F1/F2, Final; rows nodes N, mean machines, wall time W, normalized time T, efficiency; each mean with standard deviation in parentheses beneath | effect of each parallel-search refinement over seven runs each |
| Table 7 | "Solution statistics for large QAPs" | Problem; Nodes; Time (Days); C3000 Years; Workers Ave., Max; Pool Factor; Parall. Eff. Six rows in order solved | the results |
| Table 8 | "Optimal solutions for large QAPs" | Problem, Value, Optimal Solution (the permutation written out) | the certificate a reader can check |
| Fig. 1 | "Performance of estimator on nug25" | x: Level 0-22; y: Nodes, log scale 1 to 1E+08; series Est_0, Est_2, Actual | uniform sampling misses deep levels; q = 2 reaches three levels deeper |
| Fig. 2 | "Dive depths using estimator on nug25" | x: Depth of Dive 1-12; y: Number of Dives; bars q = 0 and q = 2 | biased sampling dives deeper |
| Fig. 3 | "Parallel depth-first oriented search strategy" | schematic: master task pool, workers A, B, C, "Unexplored nodes sent back to master" | the search strategy |
| Fig. 4 | "Distribution of task times for MWQAP on nug25" | x: Task Time (seconds) in bins [0,.1], (.1,1], (1,10], (10,100], >100; y: Number of Tasks (000); four series | fast tasks vanish as refinements are added |
| Fig. 5 | "Likelihood of fast tasks for nug25" | x: Depth of Node 1-12; y: P(Task Time < 1 sec) | fast tasks come from deep nodes; jump from depth 5 to 6 justifies d_max |
| Fig. 6 | "Number of workers in nug30 computation" | x: Time, dates 6/9-6/15; y: Workers 0-1000 | the run; five interruptions visible |
| Fig. 7 | "Nodes in master queue during nug30 computation" | x: Tasks Completed (00); y: Master List Size | the saw-tooth of the lazy best-first rule at 3000 |

Captions are noun phrases of 4 to 9 words with no sentence, no period, and no interpretation; all interpretation is in the text, which refers to every table and figure by number.

### 1.6 How results are narrated

- **Statistics for each solved problem (Table 7)**: nodes (three significant figures, E-notation: 1.19E10); wall time in days, counting only time the master ran ("time during which the master was shut down is not counted"); CPU time normalized to one reference machine and expressed in years of it; workers, average and maximum; "pool factor" (equivalent number of reference machines for the given wall time); parallel efficiency (two decimals, .87-.92). For nug30: 1.19E10 nodes, 6.92 days, 6.94 C3000 years, 653 average and 1009 maximum workers, pool factor 366, efficiency .92.
- **Narrative facts for nug30 only**: exact start and end ("started on June 8, 2000 at 11:05"; "completed on June 15, at 21:20"), where the master was, the five halts ("twice due to failures of the resource management software and three times to perform maintenance"), resumption by checkpoint, one vivid rate ("approximately one million linear assignment problems were solved per second"). The thesis (Table 5.7) adds what the paper leaves out: 597,872 wall seconds, 346,640,860 total CPU seconds, mean machine speed 0.560 of the reference, 19,063 joins.
- **Normalization**: a benchmark task (a fixed small part of the tree) runs on every worker that joins; CPU time is scaled by it; "The CPU times from a parallel run can then be normalized to an equivalent time on any reference machine by simply running the benchmark task on that machine." The conversion is shown once with its arithmetic (3.64 s benchmark on the C3000; "about 7.15E5 seconds, or 8.3 days" for nug25). The reference machine is named in full every time a headline number appears.
- **Efficiency** is defined by formula in Section 4.2 and thereafter reported as a bare percentage.
- **Estimator**: presented as method (pseudo-code, theorem), then validated on problems that can be solved (per-level actual vs estimated, then signed percentage errors of the totals), then shown failing, then repaired; its accuracy on the new solves is one sentence ("within 15% of the actual time"). The pre-run forecast is given as a range ("5-10 years").
- **Tuning** is narrated as a sequence of experiments with one measured number after each change, all on one test problem (nug25), each repeated seven times "To reduce the random effects of the changing nature of the computing platform", with standard deviations in the table. Parameter values are stated exactly with their names (t_max = 100, d_max = 5, g_min = 0.28, s1 = 100, s2 = 3000) and the text says which are problem-specific and how to obtain them.
- **The per-problem parameters are not printed**: "The exact parameters used for the different problems, and complete solution statistics, are available on request."
- **Relative difficulty is explained, briefly, by structure**: symmetry (8-fold vs 4-fold), root gap (17.1% vs 12.4%).
- **By-products are recorded**: BKV proved optimal for each; kra32 shows the kra30a choice of removed grid points "is in fact optimal".

---

## 2. Paper (B), as far as available

Identity: Anstreicher and Brixius, "A new bound for the quadratic assignment problem based on convex quadratic programming", Math. Programming 89 (2001) 341-357 (17 pages). Reference [1] of (A), cited there as a 1999 Iowa technical report. Full text and abstract were not retrievable (Section 0). What follows is thesis ch. 2, "A convex quadratic programming bound for QAP" (38 thesis pages), which the thesis presents as the same work; the paper is about half that length, and the thesis's Section 2.5 (Frank-Wolfe) belongs mostly to the OMS paper [4], not to (B).

**Thesis ch. 2 outline** (thesis pages): 2.1 The Quadratic Programming Bound (2 pp., overview); 2.2 Derivation of QPB (6 pp.); 2.3 Finding a Dual Solution (11 pp.; 2.3.1 initial dual solution, 2.3.2 improving it); 2.4 A Long-step Path Following Algorithm for QP (4 pp.); 2.5 Solution Using the Frank-Wolfe Algorithm (6 pp.); 2.6 Performance of QPB (9 pp.).

**Argument, in order.**
1. A relaxation searches a larger set. Permutation matrices are the intersection of orthogonal (O), nonnegative (N) and row/column-sum-one (E) matrices; each known bound drops some of these; QPB works over E ∩ N.
2. Derivation by the chain EVB (orthogonal relaxation, min tr AXBX^T = <λ(A), λ(B)>_−) to PB (projection with V onto e-perp: Â = V^T A V, B̂ = V^T B V, D = C + (2/n) A e e^T B). PB's defects for branch and bound are stated as the motivation: it gives no X in E ∩ N for branching, and "in some cases PB even decreases" as variables are fixed.
3. A semidefinite pair SDP(A,B) / SDD(A,B): max tr S + tr T s.t. (I⊗S) + (T⊗I) ⪯ (B⊗A), with a theorem that both equal the eigenvalue bound. An optimal (S,T) for the projected matrices gives Q = (B̂⊗Â) − (I⊗Ŝ) − (T̂⊗I) ⪰ 0, hence a convex QP over E ∩ N whose value lies between PB and QAP.
4. The dual solution (S,T) is obtained in closed form from the two spectral decompositions and an optimal basis of a small transportation-like LP (so no SDP solver is needed); it is not unique, and a procedure updates it using the current X to raise the bound.
5. Two solvers for the QP: an interior-point method (accurate, used to define the bound's value) and Frank-Wolfe (one matrix product and one LAP per iteration, a valid lower bound at every iteration).
6. Computational comparison.

**Tables and figures (thesis numbering).** Table 2.1 "Bounds for QAPLIB problems": Name, BKV, GLB, KCCEB, PB, QPB-IP, QPB-FW, EVB3, SDPB1, on the test set of an earlier SDP paper, others' values taken from the literature with the source of each column stated, "n.a." where unavailable, all "rounded up to the next largest integer" with the reason. Table 2.2 QPB-IP vs QPB-FW vs GLB, quality and CPU time. Table 2.3 a parametric improvement procedure. Table 2.4 effect of the dual-update interval on nug20. Figures: algorithms in boxed numbered steps (Figs. 2.1, 2.3-2.7, 2.9), FW convergence against the IP value by problem size and by depth (2.10, 2.11), and GLB/PB/QPB as assignments are made on nug20 (2.12). I recall (B) itself having one main bound-comparison table of this form ((A) cites "[1, Table 1]" for root gaps), but did not see it.

**Narration of results.** Verdicts are comparative and qualified: QP bounds "generally better than PB and worse than SDPB1"; on esc and scr problems QPB is "poor compared to GLB or KCCEB". The cost side is always given with the quality side, and an implementation difference is disclosed and sized ("QPB-IP is coded in Matlab, whereas QPB-FW is coded in C++, however this difference accounts for only a small constant factor"). The conclusion drawn is modest: QPB "may be a good candidate for use in a branch-and-bound implementation".

**The abstract of (B)**, from my memory and not verified against any text fetched in this session, says in three sentences that a new convex QP bound is described, that its construction uses a semidefinite programming representation of a basic eigenvalue bound, and that it dominates the projected eigenvalue bound and "appears to be competitive" with existing bounds in the trade-off of quality against effort. Do not quote it without checking the published page.

---

## 3. Style guide

### 3.1 Person, voice, tense

- **First person plural for the authors' choices and observations** ("we employ", "we found that", "we were able to", "we decided that", "In our experience", "In our opinion"). About one "we" every three or four sentences in Sections 2, 3, 6.
- **Passive for what the software or the experiment did** in the systems sections ("the parallel strategy in MWQAP was modified", "a suite of computational experiments ... were undertaken", "The computation was initialized using the BKV"). Section 5.2 is mostly passive with the system (MWQAP, the master, workers) as grammatical subject.
- **Own earlier papers in the third person by number**: "The algorithm of [4] uses", "In [4] excellent computational results are obtained". Never "our earlier paper".
- **Tense**: present for the algorithm, definitions, and what tables show ("Rule 2 simply minimizes", "Table 5 shows"); simple past for what was run and what happened ("increased to", "was halted five times"); present perfect for the state of the art ("have now been solved", "has previously been used").
- **Sentence length**: median about 22-25 words; range 6 to about 55. Long sentences are chains of main clauses joined by "and"/"but", or carry one "which" clause. Short declaratives close an argument ("The effect of biased sampling in increasing the depth of the dives is clear."). Paragraphs are 4-8 sentences, each opening with its topic.

### 3.2 How algorithms are presented

- **Prose first.** The bound is one display and a paragraph, with "See [1] for details." The search strategy of 5.1 is five plain sentences ("The strategy works as follows. An available worker is given the deepest active node in the master's list.").
- **Labelled paragraphs for rules**: "Rule 2:" and "Rule 4:" in bold run-in, each two to six sentences mixing words and symbols, described "as they would be implemented at the root node, using row branching", with the general node and the column case dismissed in a sentence ("The modifications ... to implement column branching are straightforward.").
- **Exactly one pseudo-code block**, for Knuth's procedure, 8 lines, typewriter name `EstimateCost`, keywords For / If / Else / Return / Next in bold, no line numbers, not a float, followed at once by a one-sentence gloss and Theorem 1. Later modifications are given as a one-line change to it ("if the statement d_{k+1} = d_k n_k ... is replaced by d_{k+1} = d_k / p_k").
- **Parameters as a definition list** in capitals (NFW1, NFW2, NFW3, NBEST, UPDATE, NBFS), one line each; runtime parameters as italic symbols with subscripts (t_max, d_max, g_min, s1, s2).
- **Strategies as tables** (Tables 1, 2): the table is the specification; the text explains how to read it ("the rules are scanned from the top down ... until one is found").
- **Design goals as a short Roman-numbered list** (I)-(IV), then referred to as "Goal I" etc.; **modifications as a numbered list** of two.
- **One schematic figure** for the parallel search. No flowcharts, no class diagrams, no code.
- The thesis is more formal (boxed step-numbered figures `weak(U, w)`, `strong(Z, U, w)`); the paper deliberately is not.

### 3.3 How notation is introduced

- In line, at first use, in the sentence that needs it ("Let V be a matrix whose columns are an orthonormal basis for the nullspace of e^T."; "Let N = {1, 2, ..., n}."). No notation table.
- General matrix notation in one "Notation." paragraph at the end of Section 1.
- Acronyms defined once in parentheses and then used bare: QAP, B&B, GLB, LP, SDP, QPB, PB, FW, LAP, BKV.
- Problem names lower-case roman as in QAPLIB (nug30, kra30b, tho30); capitalized only to start a sentence ("Nug25 was first solved"). Families with a wildcard: "taixxa", "esc32x", "nug21/22".
- Quotation marks for a term being introduced or used informally: "polytomic", "harder", "dive", "easy", "lazy best-first", "important". Italics for the defining occurrence of a technical term (flocking, glide-in, finish-up, importance sampling).
- Software names in typewriter: MW, MWQAP, MWTask, EstimateCost.

### 3.4 How prior work is credited

- Numeric citations; people named when the work is a rival or a direct source ("the dual-LP based algorithm of Hahn et al. [24,25]", "the dynamic programming lower bounding approach of Marzetta and Brüngger [38]", "A well known procedure due to Knuth [31]").
- Each earlier landmark gets year, machine, processor count.
- Courtesy where due: "See [23] for an excellent history of these problems."; "See [26] for an interesting discussion".
- Disagreement is specific, reasoned and brief: earlier estimates were made "without being able to evaluate the accuracy of their estimates. As a result we believe that past work (for example [9]) has tended to underestimate the difficulty".
- Knuth is quoted directly with page number for the estimator's known weakness.
- Tools and data sources credited with URL where one exists; other people's codes named with their author ("the simulated annealing code of Taillard").
- Acknowledgements name individuals, projects, grants with numbers, and every institution that gave machines.

### 3.5 How limitations and negative results are stated

- Plainly, in the same register as successes, usually with the reason attached:
  - "With errors of this magnitude the estimator becomes essentially useless in trying to decide on good values for algorithm parameters."
  - "this efficiency is surprisingly low."
  - "The main disadvantage is that explicit min-gap parameters must be chosen".
  - "the performance of the algorithm can be relatively sensitive to the values used".
  - "A drawback of the Condor system is that system software must be installed".
  - the taixxa problems: QPB does not increase fast enough "for their solution using MWQAP to be practical, even with our large computational grid".
  - S_C "may be a poor indicator of the accuracy" of the estimate.
- A trade-off that went against expectation is reported both ways: "Although the LAP solver itself runs faster with integer data, we found that the overall performance ... was improved using the floating-point solver".
- A general objection is raised by the authors themselves and then bounded: "It is important to note that in the general B&B context this depth-first oriented strategy could result in a parallel algorithm exploring many more nodes ... In our case, however, ...".
- The thesis uses "Unfortunately," to open such sentences (about ten times); paper (A) does not use the word in this role (once, of the GLB). Things that failed outright (e.g. branching on GLB, in the thesis) are one sentence: "Unfortunately, this rule did not improve the performance of the algorithm."
- What is not known is said: "To our knowledge", "In our experience", "we believe".

### 3.6 How numbers are reported

- **Node counts**: E-notation with three significant figures in summary tables (1.19E10, 6.6E2); exact integers with thousands separators in the tuning table (71,770,751) and bare integers in per-level tables.
- **Time**: seconds for per-level and tuning tables; days (two decimals) for wall time of big runs; "C3000 Years" (two decimals) for normalized CPU; minutes in prose for a human-scale remark ("approximately 80 minutes"). Conversions are shown once.
- **Always normalized to one named machine**, and the name repeated at each headline figure.
- **Percentages**: efficiency to one decimal (41.8%) or two-decimal fractions in the table (.92); estimator errors signed and to two significant figures (−37%, +10%, −2.2%); shares to one decimal (27.4%) or rounded with "about"/"approximately" ("about 0.1%", "up to 40%").
- **Gaps** as fractions without leading zero in strategy tables (.42, .09) and in prose (".1 and .7").
- **Variation**: mean with standard deviation in parentheses over seven runs. No confidence intervals, no significance tests.
- **Counts of machines** exact in tables (2510) and rounded in prose ("over 2500", "about 650", "a peak of over 1000").
- **Hedged quantities** use "approximately", "about", "almost", "over"; ranges for forecasts ("5-10 years").
- **Dates and clock times** given exactly for the main run.
- **Sample sizes** always stated: "m = 10,000 dives", "seven times".
- Rounding rule for bounds, with reason, in (B)/thesis: rounded up to the next integer because the data are integral, with the further remark that even-valued objectives allow one more.

### 3.7 Typical phrases and transitions (exact, each under 25 words; all from (A))

1. "In Section 2 we review the algorithm, and describe extensions to branching rules from [4] that we employ here."
2. "See [4] for details."
3. "We describe these below as they would be implemented at the root node, using row branching."
4. "Several aspects of the branching strategy in Table 1 are noteworthy."
5. "This observation led us to devise branching strategies based on both gap and depth."
6. "The ability to make such estimates is important for two reasons."
7. "The utility of the procedure stems from the following easily-proved result."
8. "In our experience the performance of Knuth's estimator on small and medium-sized QAPs is excellent."
9. "We observe exactly this behavior when the estimation procedure is applied to larger QAPs."
10. "This is useful for two reasons."
11. "The strategy works as follows."
12. "Since there are no large synchronous portions in the branch and bound algorithm, this efficiency is surprisingly low."
13. "Examining the logs from these runs, we discovered that there were a large number of tasks that workers completed very quickly"
14. "Not surprisingly, most fast computing tasks come from nodes that are deep in the B&B tree."
15. "Besides the large improvement in parallel efficiency ..., a few other items are of note." (elided in the middle)
16. "The problems are listed in the order in which they were solved."
17. "The BKV was proved optimal."
18. "From Table 7 it is clear that this problem was substantially more difficult to solve than the nug30 problem."
19. "It is worth noting that the root gap between the BKV and QPB was approximately 17.1% for tho30"
20. "Three advances were vital in bringing about the solutions of the large QAP instances described herein"

Recurring connectives: "Note that", "It is worth noting that", "It is important to note that", "In addition to", "On the other hand", "However", "Intuitively", "In particular", "As a result", "In both cases", "First, ... Second, ... Third, ...", "The latter point", "Eventually", "At this point".

### 3.8 What is conspicuously absent

- No "novel" outside the abstract's single use; no "breakthrough", "dramatically", "significantly outperforms", "orders of magnitude", "first ever", "revolutionary". The strongest self-description is "state-of-the-art", used twice, once with the rival named. "Unprecedented" appears once (abstract), "remarkable" once (a statistic), "powerful" for the platform.
- No contribution list, no research questions, no "the rest of the paper is organized as follows" boilerplate beyond the roadmap with results folded in.
- No speed-up curves, no scaling plots, no comparison table against other codes on the big problems (the comparison is historical, in prose).
- No proofs (one cited theorem), no complexity analysis.
- No code listings, no command lines, no file formats, no implementation language (C++ is mentioned only as what MW is).
- No dollar costs, no energy.
- No future-work section; open problems are the last two paragraphs of Section 6.
- No footnotes in the body (only author-support footnotes on the title page).
- No exclamation marks, no rhetorical questions, almost no dash asides (dashes appear in the bulleted list of Section 4 and as a parenthetical pair twice, both in Section 4).
- No apology and no overclaim: each claim of priority carries "To our knowledge" or names what it supersedes.

### 3.9 Small habits worth copying

- Every table and figure is introduced in the text by number before it is discussed, and then one or two specific readings are taken from it in prose ("Note the large increase in this probability as the depth goes from 5 to 6.").
- Parenthetical asides carry the reminders ("(Recall that the B&B algorithm, as described in Section 2, fully exploits any symmetry ...)") and the unit conversions ("(Note: The normalized time must be multiplied by ...)").
- Cross-references are by section number and are frequent ("as defined in the previous section", "see Section 4.2").
- A section's lead-in says what the section will show and why it matters, in two or three sentences.
- The problem instances get a sentence of provenance each (who posed it, when, what the application or grid is).

---

## 4. Notation side by side, and a recommendation

### 4.1 Comparison

| object | (A) / (B) / thesis | companion `dnn_plus.tex` | clash? | recommended for the solver paper |
|---|---|---|---|---|
| problem | QAP(A,B,C): min tr(AXB + C)X^T, X in Π; name also denotes optimal value | identical, eq. (1) | none | as companion |
| index convention | a_ij flow between facilities i, j; b_kl distance between locations k, l; X_ik = 1 | a_ik flow between facilities i, k; b_jl distance between locations j, l; x_ij = facility i at location j | yes: (A)'s X_ik vs companion's x_ij | companion: facilities i, k; locations j, l; x_ij. Note that (A)'s Rules already write X_ij with i a row (facility) and j a column (location), so the rules transcribe unchanged |
| permutation | π(i) = k; set Π | π in the intro; σ in the GL formula; Π set; Π_Y a projection | mild | π for the permutation, Π for the set; avoid Π_Y in the solver paper |
| size | n everywhere; subproblem "reduced problem QAP(A', B', C')" | n at the root, m = facilities left at a node; N = m^2 + 1; K = (m−1)^2 + 1 | N: (A) uses N = {1..n} as the index set and calligraphic N for mean workers; Table 6 uses N for nodes | n root size, m free facilities at a node, depth d = n − m. Do not use N for an index set or a count; reserve it for the companion's lifted dimension if needed at all |
| free index sets | N (all), I (candidate rows, NBEST best), N_i' = {j : z + U_ij < v} (surviving children of row i), J, J1, J2, J3 (symmetry) | none | N only | F for the free facilities and J for the free locations at a node; I for a candidate set of lines; J(i) = {j in J : child (i,j) not eliminated}. Keep J1, J2, J3 only if symmetry is described at that level |
| assignment | "X_ij = 1", thesis "i → j", child problem S_ij | "x_ij = 1" | S_ij vs region S | "x_ij = 1" or "i → j"; call the child "the child (i, j)"; do not use S_ij |
| lower bound at a node | z (FW bound), z_k at iteration k; z_0 at the root; z' inherited estimate; z^{ij} (thesis z_ij) prospective child bound | no symbol for the bound value; z_i^S is the 0/1 region indicator; "certified value" in words | **yes: z** | keep z, z_0, z', z_ij for bounds (the 2000 heritage, and what the branching formulas need), and do not display the indicator z_i^S in the solver paper: refer to "the regional moments p^S, W^S of [companion]". If indicators must appear, write them with the region superscript always and add one sentence. Distinguish the two bounds by subscript or name: z^Q (QPB) and z^D (DNN or DNN+), or QPB(·) and DNN+(·) as functions |
| incumbent / upper bound | v incumbent value; thesis also v_k the FW upper bound at iteration k; BKV best known value | "incumbent value", "cutoff" (incumbent less a tolerance), "BKV"; no symbols | none | v incumbent value; cutoff written v̄ (define once: v less the objective step δ, δ = 2 where all values are even, else 1, less the tolerance the companion states); BKV as acronym. Check δ against the companion's three uses of \delta before fixing it |
| QPB dual matrix | U ≥ 0, with tr(AXB+C)X^T ≥ z + U • X; U^{ij} dual matrix of child (i,j); v^{ij} its maximal row sum; w_ij = (|N|−1) z^{ij} + v^{ij} (thesis ẑ_ij) | U not used | U_i is also worker uptime in (A) 4.2; v^{ij} collides visually with v; w with nothing in the companion (W is used) | U for the reduced-cost matrix of QPB (keep; no clash with the companion). Row and column sums r_i, c_j as in the thesis only if c_ij is not in the same passage; otherwise "the row sums of U". Rename v^{ij} (e.g. ū_ij) and never use U for uptime |
| QPB construction | Q = (B⊗A) − (I⊗S) − (T⊗I); S, T from spectral decompositions; constant γ; V n×(n−1) basis of e-perp; Â, B̂, D | QPB as a name only; S a region, script-S the family of regions, Sym^N; T number of cuts and a set of facilities; V the N×K face basis, V_m the m×(m−1) basis; s the subproblem constant | **yes: S, T, V** | do not restate QPB's construction; cite [ab01] and say "the matrices of [ab01]". If one line is needed, write Q = B⊗A − I⊗S_Q − T_Q⊗I and V_m |
| inner product | A • B = tr(AB^T) | <A, B> = tr(AB^T) | notational only | <A, B> (companion) |
| lifted objects | none | y = (1, x), Y = yy^T, L lifted cost, R, Z multiplier, Z', W = V^T(Y + Z/β)V, β, γ, θ, λ, μ, ν, G_t, h_t, GL(·), LAP_ij | W (wall time in (A)), T, γ (constant in QPB) | take all from the companion unchanged; mention only Y, Z and the cut pool by name ("the node's Y, Z and its pool") |
| regions | none | S region; p_i^S, W_ij^S moments; "zone" for the band below the cutoff in which the cut phase is entered | p (estimator probabilities), W | as companion. Give the zone a symbol only if tables need it (e.g. ζ) |
| relative gap | g = (v − z') / (v − z_0), z' the bound inherited from the parent; thesis g(z); "Gap" column | none | none | g, same definition; state which bound z' and z_0 are (QPB or DNN) since both now exist. If strong-branching scores are given, define shortfall(i,j) = max(0, v̄ − z_ij) in words or as a new letter, not g |
| depth, level | "depth" of a node = number of fixed assignments; "level k" in tables; d_max | "depth" | none | d for depth; "level" in table headers as in 2000 |
| branching | "polytomic" [Mautor-Roucairol]; row branching, column branching; a row or column is chosen ("line" is repo usage, not 2000) | "branched on" | none | keep "polytomic", "row branching", "column branching"; if "line" is used for "row or column", define it once |
| rules | Rule 1-4 (thesis: weak(U,w), weak(F,i), strong(Z,U,w), strong(Ẑ,U,w)); (A) uses 2 and 4; "prospective bound computations"; "strong branching"; "look-ahead" | "the rules of [companion]" | none | keep "Rule k" numbering, continue the sequence for new rules, and say which 2000 rule each new one descends from; keep "prospective bound" |
| strategy | a table of rows (Gap, Depth, Rule, NFW1, NFW2, NFW3, NBEST, UPDATE), scanned top-down; parameter sets labelled 4a, 4b, 2a ... in Table 3 | "settings" | none | same table form, with added columns for the DNN side; capitals for parameter names as in 2000 |
| tree, estimator | node α, root α_0, tree T (calligraphic), cost C(α), C(T), D(α) children, n_k = |D(α_k)|, d_k weight, m dives, p(α_i) = g(α_i)^q / Σ g^q, p_k, q, C-bar sample mean, S_C standard error, NBFS | m = free facilities; p^S moments; T count of cuts; D not used; ν Dykstra multipliers | **yes: m (dives vs size)**, p, T | node α, tree 𝒯 (calligraphic), C(·), D(α), d_k, n_k, q as in (A); number of dives M (not m); sampling probability written p(α) with the node as argument, which the region superscript keeps apart from p_i^S; NBFS kept |
| parallel statistics | calligraphic T normalized CPU time, W wall time, N mean workers; U_i uptime of worker i; t_j CPU time of task j; efficiency (eta, believed) = Σ t_j / Σ U_i; t_max, d_max, g_min, s1, s2; "pool factor" | W, T, N, s, U all taken or at risk | **yes** | use words in table headers ("Wall time (days)", "Core-years", "Workers, mean / max") and define efficiency η by a formula with fresh letters: η = Σ_j t_j / Σ_w u_w, u_w the time instance w was up. No calligraphic T, W, N |

### 4.2 Recommended unified notation, in one place

- QAP(A,B,C), Π, X, x_ij, e, tr, <·,·>, ⊗, vec: companion.
- n, m, d = n − m; F, J free sets; child (i, j) for x_ij = 1.
- v incumbent value, v̄ cutoff, BKV.
- z bound at a node (z^Q, z^D when both appear), z_0 at the root, z' inherited, z_ij prospective child bound; g relative gap.
- U the QPB reduced-cost matrix; no other use of U.
- Y, Z, R, L, V, β, θ, μ, G_t, h_t, S, p^S, W^S, DNN, DNN+, GL, LAP, "certified", "cutoff", "zone", "pool", "give up": companion, by reference.
- Estimator: α, α_0, 𝒯, C, D(α), d_k, n_k, p(α), q, M dives.
- Parallel run: η efficiency; everything else in words.
- Letters to keep out of new roles: S, T, W, N, V, K, L, R, Y, Z, s, p (bare), z_i (with a facility subscript), m as a count of dives, γ, β, θ, λ, μ, ν.

---

## 5. Proposed outline for the solver paper, mirroring (A)

Working title in (A)'s form: "Solving large quadratic assignment problems on [cloud / spot] instances" or similar. Target the same proportions: introduction about a tenth, algorithm and estimator about a fifth each, platform and parallel solver about a third together, results a sixth, conclusion one paragraph. Aim for a similar count of floats (8 tables, 7 figures) and one pseudo-code block.

**Abstract** (5 sentences, (A)'s shape): the problem and how long the instances have been open; the two ingredients (a stronger bound that can be stopped and inherited, and a platform); what the article describes; which problems are reported solved. Following (A), keep run statistics out of the abstract; the companion's abstract, by contrast, carries numbers, so decide deliberately.

**1. Introduction** (7 paragraphs + Notation).
1. Definition, verbatim in the companion's form (the companion's opening already copies (A)'s).
2. Difficulty, and where the practical limit stood: n = 30 in 2000; what has been solved since and by whom.
3. Bounds since 2000 in one paragraph with a clause each (RLT, SDP/DNN, first-order methods, Lagrangian-DNN in branch and bound), ending on (A)'s criterion: quality against cost, and the branching information a bound gives. Add the companion's third criterion: reuse from node to node.
4. Own prior work by citation: QPB [ab01], the B&B of [ba01], the grid solve [abgl], and the bound of [companion], "introduced in" and "incorporated into" as in (A).
5. History of landmark solves with year, machine, core count: nug30 (2000) and the solves since (for example the DNN-based searches the companion cites as [fujii]).
6. The platform idea, as a balanced pair: what a cloud spot market offers and what it costs in reliability (the 2026 counterpart of "the availability of individual machines is variable").
7. Roadmap by section with the headline figures folded in, ending with one hedged claim of scale.
- Notation paragraph: copy the companion's, add v, v̄, z, g, d.
- *Difference in kind*: in 2000 the bound paper preceded by a year and was summarized in four sentences; in 2026 the companion is simultaneous, so say explicitly what is taken from it and not repeated.

**2. The branch-and-bound algorithm** (no subsections in (A); two or three unnumbered run-in heads are acceptable if the length demands).
- The two bounds at a node: QPB first (one sentence and a citation), then DNN / DNN+ where QPB does not fathom; from the companion only the properties the search uses (certified at every check, stops at the cutoff, gives up, warm start from the parent's Y and Z, inherited pool).
- Polytomic branching, the dual matrix U, elimination of children; symmetry.
- The rules, as labelled paragraphs "Rule k:", at the root, row case: the 2000 rules still in use, then the new ones, with strong branching on the DNN bound as the counterpart of 2000's Rule 4 (candidates, iterations per child, score from the shortfalls, the exponent by depth).
- **Cut-phase policy** as the counterpart of 2000's NFW1/NFW2/UPDATE parameter paragraph: when the cut phase is entered (the zone), when a phase is ended, the penalty within it, the give-up rule. The companion defers exactly this to the solver paper ("Rules for ending a phase that will not fathom, and the choice of penalty within it ... are described in [companion]").
- Parameter list in capitals; then the strategy as a table by gap and depth (the counterpart of Table 2), now with bound choice and cut-phase columns.
- A per-level summary table for one solved medium problem (counterpart of Table 3), with a sentence of the form "used on about x% of the nodes, it accounts for y% of the time".
- A paragraph of smaller changes to the code since 2000, each with its measured effect, including any that went the other way.
- *Difference in kind*: two bounds of very different cost at one node (in 2000 one bound with an iteration budget), so the strategy decides which bound and how far, not only which rule; and state is carried from parent to child, which 2000 did not have.

**3. The branch-and-bound tree estimator** (same title).
- The two reasons, restated.
- Knuth's procedure as the one pseudo-code block and theorem; the 2000 refinements (g^q sampling, breadth-first start to NBFS) in a paragraph with citation.
- **Estimator evolution**: what had to change for trees with few, expensive nodes and inherited state (a dive must carry the parent's warm start and pool; node costs vary by orders of magnitude between QPB-fathomed and DNN+ nodes; estimating the rest of a paused solve from its open nodes). Present as 2000 did: validate on a problem that can be solved (actual vs estimated per level), show where the older form fails, then the repair.
- Accuracy on the new solves in one sentence with a percentage; the pre-run forecast as a range in normalized core-years.
- *Difference in kind*: in 2000 the estimator's output chose gap/depth parameters; in 2026 it also chooses instance type, core-hours and memory per process, and may be re-run mid-solve.

**4. [Cloud] computing platform** (counterpart of "Computational grids").
- Lead-in defining the platform and its properties as a four-item list in (A)'s manner (available on demand, reclaimed without notice, priced by the hour, homogeneous within a type). Note the reversal: 2000's grid was heterogeneous and free; 2026's is homogeneous and metered.
- 4.1 The resources (counterpart of "Grid computing toolkits"): Spot instances, interruption, the queue and object store used as building blocks; a table of the pool by instance type, cores, region, share of work (counterpart of Table 5).
- 4.2 The coordinator paradigm (counterpart of "The master-worker paradigm"): units of open nodes, leases and heartbeats, exactly-once merge, replay after a coordinator restart (the counterpart of master checkpointing), incumbent publication and its verification. Then the statistics and the **normalization of CPU time to a reference machine**: name the machine, give the benchmark and the conversion arithmetic once, define efficiency by formula.
- *Difference in kind*: MW was a library by two of the authors, credited and cited; the coordinator is purpose-built on commodity services. Keep the same level of description (what it guarantees and why B&B fits), not its interfaces.

**5. The [cloud]-enabled QAP solver** (counterpart of Section 5).
- Lead-in: aim, and that choices are justified by experiments.
- 5.1 Considerations: goals as a list (I)-(IV) adapted (little work lost to an interruption; small state per unit although nodes now carry Y, Z and a pool; siblings kept together so they share a parent's state; no idle workers), and how the unit/steal design meets each, goal by goal.
- 5.2 Tuning: a narrative on one test problem, each change followed by its measured efficiency and a summary table with means and standard deviations (counterpart of Table 6), figures for task-time distribution and for whatever diagnostic drove the main change (counterparts of Figs. 4, 5).
- *Difference in kind*: a task is a subtree with heavy state rather than a node list of a few bytes each; the 2000 concern was master contention from fast tasks, the 2026 concern is likely interruption loss and state transfer. Report whichever it actually was.

**6. Computational results on large problems** (same title).
- Recap in two sentences; provenance of each problem family (sko, tho, wil, tai-b), who posed it, the grid or cluster structure.
- Table of solution statistics in (A)'s columns: Problem, Nodes, Time (days), reference-machine years, Workers mean and max, Pool factor, Efficiency; rows in the order solved: tho40, sko42, tai50b, tai60b, wil50; sko49 either as a last row marked in progress or in the closing paragraph only.
- Table of optimal values and permutations (counterpart of Table 8).
- The incumbent convention exactly as 2000 states it: BKV + 2 where all objective values are even, BKV + 1 otherwise, so that the run "must recover an optimal solution ..., in addition to proving optimality".
- One paragraph per problem in order solved: date and time started and finished, interruptions and their causes, estimate against actual, anything the solve proved (BKV optimal), and a structural reason for relative difficulty (symmetry, root gap under DNN+ from the companion's tables).
- For the main run, the two figures of 2000: workers over time, and queue size over the run; and one vivid rate.
- Closing paragraphs on what remains open and why (sko49 in progress, larger sko and tai-a, with the reason from the estimator), ending on an open challenge.
- *Difference in kind*: five or six solves rather than one celebrated one, so the per-problem paragraphs carry more weight and the nug30-style day-by-day account is given for one of them; a direct 2000-versus-2026 comparison on nug30 (nodes, normalized time) is available and has no counterpart in (A): one short paragraph or one table row.

**7. Conclusions.** One paragraph, four or five sentences: the advances that were needed (the bound, the branching and cut-phase policy with the estimator, the platform); one opinion marked "In our opinion"; one sentence on what the platform makes possible for others. Open questions stay at the end of Section 6.

**Acknowledgements**: people, programs, credits and grants, each resource provider.

**Not in (A), consider whether to include**: an appendix. (A) has none and offers parameters "on request"; in 2026 a repository reference serves the same purpose in one sentence.

---

## 6. Checklist for the draft

- Open with the definition; no motivational sentence before it.
- "we" for decisions and observations; passive with the system as subject for what was run.
- One pseudo-code block; rules as labelled paragraphs; strategies as tables; goals as (I)-(IV).
- Every headline number carries its reference machine; conversions shown once.
- Each tuning step: one change, one measured number, the sample size.
- Negative results in one plain sentence with the reason; "To our knowledge" on each priority claim.
- Captions are short noun phrases; all interpretation is in the text.
- Symbols per Section 4.2; none of S, T, W, N, U, V, m, p, z reused in a second sense.
- No hype words, no contribution bullets, no future-work section.
