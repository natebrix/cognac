# sb_gate: where DNN strong branching pays, by depth and gap (Dec 6, 2026)

The question: at which nodes does a firing of DNN strong branching (`sb.*`, `latest/bnb.C`, RUNNING.md) save
more work below the node than it costs, as a function of depth, relative gap and any other cheap signal; and
what that makes of sko49's `sb.depths` and `sb.gap`. Logs and traces only: nothing was solved for this study.
[m] measured, [e] estimated or modelled.

## The answer

- **The 2000 form holds: a depth cap and a gap gate.** The data back it, but not for the reason one might expect.
  The relative gap does not say how much a firing gains, as a fraction g of the work under the node. It says
  how much work is under the node, and that varies far more than g does.
  - At a given depth, the work W under a branched node grows by a factor e every 0.012-0.016 of relative gap.
    Node by node, the gap explains 0.95 (depth 2) and 0.83-0.89 (depths 3-5) of the variance of ln W on
    sko42's closed trees [m].
  - Across a depth's gap range, W spans a factor of hundreds to thousands, while the measured g (aggregated
    over a study's nodes) lies between −0.12 and +0.41.
  - A firing's cost hardly depends on the gap. So net = g·W − C is decided by the gap.
- **Gap does not separate the gain fraction, and no other cheap signal does either.**
  - Within a depth, g rises with the gap in one data set (sko42 depth 3, a cheap rule against rule 9) and falls
    with it in another (nug30 depth 2).
  - The node's own CPU, its cut phase's gain and its number of children add at most 0.05 to the gap's R² for W
    [m]. A second signal is not worth a gate.
- **The 2000 numbers do not carry over.**
  - nug30's 2000 gates (0.34 / 0.24 / 0.12 through depths 3 / 6 / 7) were on QPB bounds: its depth-2 nodes
    averaged a relative gap of 0.62 (thesis Table 5.14).
  - `sb.gap` reads the node's DNN or cut bound. sko49's depth-2 nodes run 0.003-0.158 (median 0.08), its
    depth-3 nodes 0.001-0.123 (median 0.025).
  - The 2000 table graded effort by gap and depth (NBEST 30 at gap ≥ 0.24, 5 at 0.12-0.24, rule 2 below
    0.12 or past depth 7). Here the break-even gate falls with depth instead: a firing gets cheaper (fewer
    and cheaper cells), while W at a given gap does not shrink with depth (in these fits it grows).

**For sko49** (`infra/phase1/recipes/sko49_d2r10_sb.par`, today `sb.depths = 0:1`):

```
sb.depths = 0:3
sb.gap = 2:0.10,3:0.08
sb.exp = 2:5
```

Keep `sb.all = 0`, `sb.early = 2`, `sb.k = 4` and `sb.iters = 150`. The root and depth 1 stay as they are:
`sb.gap` sets no gate before depth 2, and `sb.exp` leaves the power at depths 0-1.

- **The gates** [e].
  - Depth 2 at 0.10: about 72 firings, 320 CPU h (0.5% of the run). They reach 95% of the work below depth 2,
    so they break even at g = 0.5%.
  - Depth 3 at 0.08: about 136 firings, 500 CPU h (0.8%). They reach 84% of the work, breaking even at
    g = 0.9%.
  - At g = 0.03-0.10 the two together save some 2,700-10,900 CPU h of the estimated 65,900 (4-16%) [e].
- **`sb.exp = 2:5` and not the plain sum.** At sko42's eight heaviest depth-2 nodes the plain sum takes
  lines priced 1.07 of the run's, a loss. exp(5 s/gap) − 1, the form `sb.exp = 5` scores, takes the cheapest-priced lines (0.97) there, and c9
  at wil50's four, measured at 0.72 of the run's work
  (`experiments/line_truth` on `claude/cool-babbage-ilnogj`). `auto` did better on whole tho30
  (`docs/strong_branching_findings.md`) but is not checked at sko's depth 2.
- **Not depth 4.**
  - Its break-even is 3-4% at the gates that pay.
  - The traced depth-4 nodes hold only 6% of the estimate's work, so the estimate cannot see where depth 4's
    work is.
- **Confidence.**
  - High on the form [m].
  - Moderate on the thresholds [e]. The optimum is flat: any depth-2 gate from 0.08 to 0.115 and any depth-3
    gate from 0.065 to 0.105 is near the best for g from 0.02 to 0.2.
  - Low to moderate on the payoff. No firing has been measured against the rule's line at sko's depths 2-3
    with this score, and a score that picks dearer lines would lose several percent, not just the 1.2%
    the firings cost.
  - Run the probe below before launching with depth 3. Depth 2 has the stronger case: wil50 [m], sko42 by
    price [model], and a 0.5% break-even.

## 1. What a firing costs at sko49 [e from m]

Measured at sko49's depth 1 [m] (`infra/phase1/runs/sko49-est-261204`, `results_partial.txt`):

- 10 firings made 1,652 child solves of 150 iterations in 136,043 CPU s, **82 s a child solve**.
- Under the plain sum, `sb.early = 2` solved 0.90 of the cells.
- Under exp L = 5, wil50's depth-2 firings solved 154-263 of 384 cells (`line_truth/d2/solver.txt`).

Below depth 1, `econ.py` models the cost as 0.6 × 8 lines × (49 − d) cells:

- A cell is the child's first solve where the trace shows it fathomed there; otherwise it is 150 iterations at
  the child depth's rate, scaled to the measured 82 s.
- 0.6 is the share of cells solved, with a range of 0.4-0.9, which scales the cost by 0.67 to 1.5.

| depth, gap | a firing, CPU h | for scale |
|---|---|---|
| 2, ≥ 0.10 | 4.4 (2.9-6.6) | the node's own bound 530 s; mean W at gap 0.10-0.12: 204 CPU h |
| 3, 0.08-0.10 | 3.6 (2.4-5.3) | own bound 463 s; mean W 87 CPU h |
| 4, 0.06-0.08 | 2.5 (1.7-3.8) | own bound 391 s; mean W 24 CPU h (median 3) |

As a cross-check, sko42's depth-2 firings (nine or so lines, 304-340 children) cost 1.7-2.0 CPU h, 11% of the
work under its eight heaviest depth-2 nodes [m] (`line_truth`, sko42 section).

## 2. The work under a node: the gap predicts it [m on closed trees, e on sko49]

Least squares of ln W on the gap, fitted node by node, on the three closed sko42 trees
(`sko42-261124`, `-261202-base`, `-261202-r12`; `signals.py` on `sko49_law.py`'s `*_law.tsv`):

| depth | nodes | R², gap alone | rms factor | + ln own CPU | + cut gain | + children | own CPU alone |
|---|---|---|---|---|---|---|---|
| 2 | 243 | 0.95 | ×1.3-1.4 | 0.97 | 0.96 | 0.95-0.96 | 0.11-0.21 |
| 3 | 526 | 0.87-0.88 | ×1.4 | 0.92 | 0.88-0.89 | (constant) | 0.01-0.02 |
| 4 | 333-423 | 0.86-0.89 | ×1.4 | 0.89-0.90 | 0.86-0.89 | (constant) | 0.15-0.24 |
| 5 | 223-298 | 0.83-0.88 | ×1.3-1.4 | 0.85-0.89 | 0.83-0.88 | (constant) | 0.18-0.24 |

On wil50-261126, ln CPU h against the shortfall at depth 2 gives R² 0.97 (`line_truth/where.txt`).

sko49's estimate, from the trace plus Horvitz-Thompson estimates of the open nodes, gives R² 0.91 / 0.82 /
0.50 / 0.35 at depths 2-5 with an rms factor of ×1.9-2.3. Most of that is sampling noise: open nodes are
sampled at pi = 0.15 to 0.03.

The law from bins of the gap (`sko49_law.py`), as ln(mean W, CPU h) = a + b × gap:

| | depth 2 | depth 3 | depth 4 |
|---|---|---|---|
| sko49 estimate [e] | −2.65 + 72.7 gap | −2.27 + 81.2 gap | −2.38 + 89.4 gap |
| sko42-261202-base [m] | −3.46 + 62.2 gap | −3.22 + 71.3 gap | −3.34 + 86.2 gap |
| a factor e every (sko49 / sko42) | 0.014 / 0.016 | 0.012 / 0.014 | 0.011 / 0.012 |

On sko49, gap ≥ 0.10 is 28% of the traced depth-2 nodes and 95% of their work; gap ≥ 0.056 is 10% of the
traced depth-3 nodes and 93% of theirs.

## 3. What a firing gains: every measured pair

g is 1 − (the subtree under the firing's line) / (the subtree under the rule's line), with the firing
excluded unless stated.

| where | pairs | base rule | g | source |
|---|---|---|---|---|
| nug30, tho30 depth 1 | 43 nodes (34 changed line) | rule 9 | 0.22 nodes, 0.19 CPU [m] | `pairs.py` |
| nug30, tho30 depth 2, gated | 30 (23 changed) | rule 9 | 0.16 nodes, 0.16 CPU [m] | `pairs.py` |
| wil50 depth 2, in one solver | 4 | rule 10 (r31) | 0.41 children alone; 0.28 with the firing [m] | `line_truth/d2`, RUNNING.md |
| sko42 depth 1 | 12 (11 kept rule 9's line) | rule 9 | ≈ 0; 36:0: 0.28 (242 → 175 nodes) [m] | `experiments/sb_depth1`, sb_lab |
| sko42 depth 2, eight heaviest | 8 | rule 10 | 0.03 with exp L = 5; −0.07 with the plain sum [price model] | `line_truth` |
| tho40 depth 2, 26:10,8:0 | 1 | rule 12 | −0.12 [m] | sb_lab |
| tho30 depth 1, 5:0 and 5:1 | 2 | rule 12 | 0.08, 0.16 [m] | sb_lab |
| sko42 depth 3 (rule 12, not a firing) | 334 topmost divergences | rule 9 | 0.24 [m] | `sko42_lines.py` |

**At n = 30 the firings lose on CPU** even with g = 0.16-0.19 [m]. Each firing cost 0.71 (depth 1) and 1.55
(depth 2) of the rule's subtree, because the subtrees are small. At sko49 a depth-2 firing at gap ≥ 0.10 costs
about 2% of the mean subtree there (section 1). The same g that loses at n = 30 pays several times over at
sko49.

**Does gap say anything about g?** Not consistently [m]:

| data | ρ(gap, ratio) | ratio by gap tercile or quartile (low → high) | ρ(base subtree, ratio) |
|---|---|---|---|
| n = 30 depth 1 (43) | −0.19 | nug30 0.87 / 0.98 / 0.91; tho30 0.69 / 0.89 / 0.68 | −0.38 |
| n = 30 depth 2 (30) | +0.43 | nug30 0.65 / 0.70 / 0.95; tho30 0.80 / 0.88 / 0.95 | +0.24 |
| sko42 depth 3, rule 12 vs 9 (334) | −0.25 | 0.97 / 0.88 / 0.78 / 0.74 | −0.43 |
| sko42 depth 4, rule 12 vs 9 (103) | −0.05 | 1.00 / 0.92 / 0.86 / 0.97 | −0.23 |

A ratio below 1 is a gain. A larger subtree leans toward a larger gain in three of the four rows, and the
fourth goes the other way. The sign of the gap's effect changes between data sets. So the gate has to rest on
W, and W is what the gap predicts.

## 4. The trade at sko49, by depth and gate [e]

`econ.py`, on a fresh tree:

- fires = the tree's branched depth-d nodes × the traced share above the gate;
- reach = the share of the traced depth-d nodes' work under the fired nodes, × the estimate's work below
  depth d;
- "w/o top" removes the single heaviest traced node (next paragraph).

| depth | gate | fires | cost CPU h (% run) | reach (w/o top) | break-even g | net at g = 0.02 / 0.05 / 0.10, CPU h |
|---|---|---|---|---|---|---|
| 2 | 0.08 | 135 | 585 (0.89%) | 99% (97%) | 0.009 | 713 / 2,661 / 5,907 |
| 2 | **0.10** | 72 | 318 (0.48%) | 95% (88%) | 0.005 | 927 / 2,796 / 5,910 |
| 2 | 0.12 | 23 | 101 (0.15%) | 81% (57%) | 0.002 | 967 / 2,568 / 5,237 |
| 3 | 0.065 | 341 | 1,119 (1.7%) | 90% (80%) | 0.019 | 48 / 1,800 / 4,719 |
| 3 | **0.08** | 136 | 498 (0.76%) | 84% (67%) | 0.009 | 590 / 2,222 / 4,943 |
| 3 | 0.10 | 44 | 172 (0.26%) | 77% (53%) | 0.003 | 824 / 2,318 / 4,809 |
| 4 | 0.05 | 518 | 1,132 (1.7%) | 47% (42%) | 0.040 | −571 / 271 / 1,673 |
| 4 | 0.06 | 224 | 581 (0.88%) | 29% (22%) | 0.034 | −236 / 281 / 1,143 |

The gate that fires exactly where g·W(gap) ≥ the firing's cost, from the law in section 2:

| g | 0.03 | 0.05 | 0.10 | 0.20 | 0.30 |
|---|---|---|---|---|---|
| depth 2 | 0.105 | 0.098 | 0.088 | 0.077 | 0.072 |
| depth 3 | 0.087 | 0.080 | 0.070 | 0.061 | 0.053 |
| depth 4 | 0.076 | 0.070 | 0.063 | 0.052 | 0.047 |

Over a g range of 0.03-0.3, 0.10 / 0.08 sits at the cautious end. It gives up little if g is large and stays
positive if g is small.

**One open node dominates the estimate's heaviest subtree.** The open depth-4 node 45:0,27:1,40:16,46:7 was
sampled at pi = 0.1, and its two dives (2.4M and 10.3M CPU s) make it 17,700 CPU h. That is 28% of the
estimated tree. It makes 45:0,27:1 (depth 2, gap 0.158) hold 56% of the traced depth-2 work (33% without it),
and 45:0,27:1,40:16 (gap 0.123) 51% of the depth-3 work (about 2.5% without it). Without the heaviest node at
each depth the break-even rises to about 1.2% (depth 2 at 0.10) and 2.3% (depth 3 at 0.08). The gates' order
and size stay the same.

## 5. What the logs cannot say

- **g at sko49's depths 2-3 under `sb.exp`.** Nothing has measured it. The nearest evidence:
  - sko42's depth 2 by price (0.03);
  - wil50's depth 2 measured (0.28);
  - sko42's depth 3 with a different rule (0.24 at divergent nodes, so better lines exist there).

  If sko49's run of record takes rule 12 from depth 3, as sko42's recipe does since Dec 2 and as the tuning
  arms may decide, a depth-3 firing competes with rule 12, not rule 9. Against rule 12 there are only three
  pairs (tho40 −0.12; tho30 0.08 and 0.16).
- **Whether the traced nodes stand for the open ones.**
  - The traced depth-3 nodes are 1,961 of about 6,200 that will branch, holding 56% of the work. Their
    open siblings (411 strata at pi 0.15, 16,700 CPU h) have no bound in the files.
  - The 13 dives units that never merged, the largest subtrees, are missing (readout: SLOW PENDING).
- **A run resumed from the estimate.** If the run of record resumes from `sko49-est-261204`'s store, its 181
  traced depth-2 and 1,961 traced depth-3 nodes have already branched. A depth-2 gate then reaches only the
  105 open depth-2 nodes (10,500 CPU h of the estimate), and depth 3 at most the 44% of the work not under a
  traced depth-3 node. Section 4 is for a fresh tree.
- **Wall time and Spot.** A firing is 3.6-4.4 CPU h in one process. A lost instance repeats it, because
  `QAP_SB_PROGRESS` does not survive one. The fired nodes' subtrees start some 4-9 h after their siblings',
  while the unfired nodes' subtrees keep the slots busy [e].
- **`sb.k`, `sb.iters`, `sb.reuse`.** No data here separates them.
  - Twice the iterations did not change the plain sum's line at wil50 21:1,45:0 (`line_truth`).
  - The cost and the break-even scale with `sb.k` and `sb.iters` alike.
  - wil50's 0.72 was measured with `sb.reuse = 1`, which the cost model above does not credit.

## 6. The smallest experiment that would settle it (not run)

**A. A probe of the line, about 90 CPU h.** Each firing is one process of about 4 h, so the probe takes a few
hours of wall on one c7a.16xlarge, or about a night on the laptop.

1. Take, from `sko49-est-261204`, 8 traced depth-2 nodes at gap ≥ 0.10 and 12 traced depth-3 nodes at
   gap ≥ 0.08. Prefer different depth-1 parents, and include 45:0,27:1 and 45:0,27:1,40:16.
2. Fire at each with the recommended settings (`QAP_SB_TRACE`). Where the recipe's line (from the trace:
   rule 10 at depth 2, rule 9 at depth 3) is not among the candidates, bound its children with the same 150
   iterations too.
3. Price both lines by the law in the firing's own units, as `line_truth` did at sko42 and wil50.

The cost: 20 firings at about 4 CPU h, plus about 1 h a node for the rule's line. The decision:

- At a depth where the firing's lines price at ≤ 0.97 of the rule's, work-weighted, keep it.
- At ≥ 1.0, drop it. For depth 3 that means `sb.depths = 0:2`, `sb.gap = 2:0.10`.
- If the firing keeps the rule's line at ≥ 9 of 12 depth-3 nodes, as at sko42's depth 1, drop depth 3.

Prices can flatter. At wil50 the first price for the firing's line was 0.57, and 0.77 once corrected by
measured offsets (`line_truth`). So the probe settles the sign, not the size.

**B. If A is close, a paired measurement, about 250-700 CPU h.** Take 4-6 depth-3 nodes at gap 0.07-0.09,
where the estimate's W is 15-90 CPU h. Solve each twice to the end by one binary on one CPU type: once under
the recipe, and once with a firing at that node, as wil50's four were (`line_truth/d2`). That gives g at
sko49's depth 3 with the firing counted [m]. Keep depth 3 if the work-weighted ratio is ≤ 0.97.

The tuning run (`specs/sko49-tune.spec`) cannot answer this. Its arms act from depth 4, and about 1% of the
traced depth-4 nodes have gap ≥ 0.06.

## Files

| file | what |
|---|---|
| `tracelib.py` | reads a node trace (`QAP_NODE_TRACE`) from a path or `git:BRANCH:PATH`; subtree totals. It reads the archived branches from a clone of natebrix/qap at `/home/user/qap` (`OLD_REPO`) |
| `pairs.py`, `pairs.tsv` | the n = 30 pairs from the Nov 21-22 branching lab (`experiments/branching_lab/root`, `grid` on `claude/cool-babbage-ilnogj`): each fired node's subtree under the rule's line and under the firing's, with gap and the firing's CPU |
| `gain.py` | g by depth and set; g against the gap and subtree size; the other studies' pairs (`OTHER`, with sources) |
| `sko49_law.py`, `sko49_law.tsv` | W per branched node of sko49's estimate (trace plus Horvitz-Thompson open nodes) against the gap; the law by depth. Given a closed run's directory it writes `<run>_law.tsv` |
| `sko42-261124_law.tsv`, `sko42-261202-base_law.tsv`, `sko42-261202-r12_law.tsv` | the same for the closed sko42 runs (exact) |
| `signals.py` | ln W on the gap, plus each other signal, node by node, on a `*_law.tsv` |
| `sko42_lines.py` | rule 12 against rule 9 at the topmost nodes where sko42's A/B arms differ, by depth and gap |
| `econ.py` | a firing's cost at sko49, the trade by depth and gate, and the marginal gate per g |

To rerun, from the repository root (each takes seconds):

```
python3 -I experiments/sb_gate/pairs.py && python3 -I experiments/sb_gate/gain.py
python3 -I experiments/sb_gate/sko49_law.py && python3 -I experiments/sb_gate/econ.py
for r in sko42-261124 sko42-261202-base sko42-261202-r12; do
  python3 -I experiments/sb_gate/sko49_law.py infra/phase1/runs/$r
  python3 -I experiments/sb_gate/signals.py experiments/sb_gate/${r}_law.tsv; done
python3 -I experiments/sb_gate/sko42_lines.py
```
