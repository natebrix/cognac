# tai50b: rule 12 against rule 9, side by side on AWS (Dec 1-2, 2026)

Rule 12 (`BRANCH_HYBRID_LA`, `latest/branch.C`), ported to cognac on Dec 1, against rule 9 at every level
on tai50b from scratch: `infra/phase1/specs/tai50b-ab.spec`, commit b2b4c85a, launched 4:47 pm Pacific
Dec 1. Each arm: one r7a.16xlarge Spot worker (64 slots) and a c7a.2xlarge coordinator (7 slots), the units
of `recipes/tai50b.sh`, the incumbent 458,821,518 (the best known + 1). The two arms differ only in the
params file: `recipes/tai50b_r9.par` and `recipes/tai50b_r12.par` (rule 12 at every level,
`branch.xbar_lines = 2`). CPU is the measure, as a paper reports it; the root is included.

| run | nodes | CPU s (h) | wall after the root | records |
|---|---|---|---|---|
| tai50b-261202-r9 (rule 9) | **6,629** | **374,220 (103.9)** | 4.2 h | `infra/phase1/runs/tai50b-261202-r9` |
| tai50b-261202-r12 (rule 12) | 7,135 | 409,952 (113.9) | 4.1 h | `infra/phase1/runs/tai50b-261202-r12` |
| tai50b-r9 (Nov 18, e406a047, rule 9) | 6,629 | 419,520 (116.5) | 4.3 h | `infra/phase1/runs/tai50b-r9` |

Both arms found 458,821,517 and proved it optimal (collect: PASS, the optimum).

**Rule 12 cost 9.5% more CPU and 7.6% more nodes than rule 9.** It reproduced its laptop count (7,167 nodes
on the M2 Pro, tag `archive/cheap-branch`), whose gain (-12.7% nodes) was against a rule 9 / rule 2 solve; rule 9 below
depth 6 had already taken that gain (tai50b-r9: 6,629 against 8,216).

**The rule 9 arm is tai50b's best CPU so far:** 374,220 s, on exactly Nov 18's tree (6,629 nodes, the same
levels), 10.8% less CPU. The same CPU core (EPYC 9R14), so mostly the code since e406a047, though not all of
it: Nov 18 ran coordinator and worker on one c7a.16xlarge, Dec 2 a c7a.2xlarge beside an r7a.16xlarge.

## Where the trees differ (`diverge.py`, output in `diverge_r9_r12.txt`)

Of the 71 nodes both arms branched, 58 took the same line and 13 a different one, all at depths 5 and 6
with QPB gaps of 0.259 to 0.275 of the cutoff: just under rule 12's 28% gate, above which it hands the
choice to rule 9 with one line a side (every branched node at depths 0 to 4 is above it, so the top of the
tree is the same in both). Under those 13 nodes rule 12's subtrees took 30,728 CPU s and 506 nodes more;
the other 5,002 s of the difference are the same nodes timed on two machines (1.4%).

- Rule 12 did worse at 10 of the 13 and better at 3 (a sign test, two-sided: p = 0.09).
- One node carries most of it: `31:7,33:32,32:0,45:34,40:39,30:2` (depth 6), rule 9's c31 52,876 s and
  2,749 nodes, rule 12's c1 70,324 s and 3,204 nodes (+17,448 s). The next, `...,30:3`: c6 2,652 s against
  r29 10,151 s.
- Its gains were small: at most 2,304 s (`...,30:2` under `33:0`: c31 4,486 s against c24 2,182 s).

So on tai50b rule 12 differs from rule 9 only at the handful of nodes where QPB first comes within 28% of
the cutoff, and there it chose worse more often than not. tai50b stays on rule 9 (`recipes/tai50b.par`,
`defaults.txt`). Thirteen choices are few: a repeat would move the totals by a few percent (the 1.4% on
identical nodes), but not the sign of the one node that decides most of it.

    python3 -I experiments/tai50b_ab/diverge.py \
      infra/phase1/runs/tai50b-261202-r9/nodes.txt.gz infra/phase1/runs/tai50b-261202-r12/nodes.txt.gz
