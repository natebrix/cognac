# sko42: rule 12 against rule 9 from depth 3, side by side on AWS (Dec 2-3, 2026)

Rule 12 (`BRANCH_HYBRID_LA`, `latest/branch.C`) in place of rule 9 below depth 2, on sko42 from scratch:
`infra/phase1/specs/sko42-ab.spec`, commit 13a65628, launched 10:49 am Pacific Dec 2. Each arm: one
c7a.16xlarge Spot worker (64 slots) and a c7a.2xlarge coordinator (7 slots), both AMD EPYC 9R14 in both arms,
start.sh's 20-minute traced units, the incumbent 15,814 (the best known + 2). The two arms differ only in the
params file:

- **base** `recipes/sko42_d2r10_sb_early.par`: sko42-261124's file (strong branching at depths 0 and 1, rule 10
  at depth 2, rule 9 below) with `sb.early = 2`.
- **r12** `recipes/sko42_d2r10_sb_early_r12.par`: the same with rule 12 from depth 3 down and
  `branch.xbar_lines = 2`.

CPU is the measure, as a paper reports it; the root is included.

| run | nodes | CPU s (h) | wall after the root | records |
|---|---|---|---|---|
| sko42-261202-base (rule 9) | 67,641 | 1,117,319 (310.4) | 6 h 06 min, 71 slots | `infra/phase1/runs/sko42-261202-base` |
| sko42-261202-r12 (rule 12) | **57,451** | **1,003,329 (278.7)** | 5 h 34 min, 71 slots | `infra/phase1/runs/sko42-261202-r12` |
| sko42-261124 (Nov 24, f801ef08, `sko42_d2r10_sb.par`) | 68,312 | 1,176,912 (326.9) | 5 h 12 min, 135 slots | `infra/phase1/runs/sko42-261124` |

Both arms found 15,812 and proved it optimal (collect: PASS, the optimum). r12 finished at 6:35 pm Pacific
Dec 2, base at 7:07 pm.

**Rule 12 took 10.2% less CPU and 15.1% fewer nodes than rule 9.** That is the sign and about the size of its
laptop results against rule 9 (`docs/strong_branching_findings.md`): tho30 -16.5% CPU, nug30 -13.3%, a tho40
depth-2 subtree -13.4%, a sko42 depth-1 subtree 202 nodes against 242.

**The r12 arm is sko42's best CPU so far:** 14.7% under sko42-261124. The base arm alone is 5.1% under it
(1.0% fewer nodes): `sb.early = 2` (the root took 7,386 CPU s against Nov 24's 17,523) and the code since
f801ef08.

sko42's default recipe is r12's file from 5662712e (`infra/phase1/recipes/defaults.txt`).

## By depth (`nodes.txt.gz`)

| depth | nodes base / r12 | branched base / r12 | CPU h base / r12 |
|---|---|---|---|
| 0-2 | 451 / 451 | 256 / 256 | 40.8 / 41.2 |
| 3 | 9,702 / 9,702 | 526 / 526 | 90.9 / 89.7 |
| 4 | 20,514 / 20,514 | 421 / **333** | 84.5 / 78.2 |
| 5 | 15,998 / 12,654 | 294 / 223 | 50.1 / 41.2 |
| 6 | 10,878 / 8,251 | 168 / 96 | 26.3 / 19.2 |
| 7 | 6,048 / 3,456 | 65 / 54 | 11.7 / 6.4 |
| 8 | 2,275 / 1,890 | 28 / 8 | 4.2 / 2.4 |
| 9-39 | 1,882 / 700 | 46 / 31 | 2.0 / 0.4 |

The node counts are the trace's (67,748 and 57,618 lines), a little over the coordinator's.

The trees are the same through depth 3's node set: rule 12 first chooses at depth 3. Its choices there cost no
more than rule 9's (89.7 CPU h against 90.9, the same 526 nodes branched). They left depth-4 nodes that were
easier to fathom: of the same 20,514, rule 12's tree branched 333 against 421 (-21%). The saving compounds
below: depths 5 to 8 took 69.2 CPU h against 92.3 (-25%).

## Where the trees differ (`../tai50b_ab/diverge.py`, output in `diverge_base_r12.txt`)

Of the 924 nodes both arms branched, all 256 at depths 0 to 2 took the same line (strong branching and rule 10,
unchanged). Below, 458 of 668 took a different one: 334 of the 526 at depth 3. There are 447 topmost
divergences (334 at depth 3, 103 at 4, 10 at 5), with QPB gaps of 0.08 to 0.09 of the cutoff, far under rule
12's 28% gate: rule 12 chose for itself at every node it branched. Under them rule 12's subtrees took 110,101
CPU s and 10,226 nodes less, of the whole runs' 113,991 s and 10,190.

- Rule 12 did better at 305 of the 447 and worse at 142 (a sign test, two-sided: p = 9e-15). Median -35 s,
  mean -246 s.
- One node gains the most: `22:0,40:41,15:35` (depth 3), rule 9's r21 48,612 s and 4,086 nodes, rule 12's c6
  12,091 s and 966 nodes (-36,521 s). But the gain does not rest on it. Without it, -73,580 s (-6.6% of base's
  CPU); without the five largest gains, -57,387 s (-5.1%); without the ten largest, -42,813 s (-3.8%).
- Its losses were small: at most +1,885 s (`22:1,15:0,40:6`, depth 3: c35 2,601 s against r7 4,486 s).
- The divergences' subtrees hold 56% of base's CPU (625,364 s).

Outside the divergences the trees are the same, with two differences:

- **Timing.** On the 17,763 nodes both arms solved alike, base took 4,065 s more of 491,944 (0.8%): two
  machines of one type. If that holds over the whole run, the rule's own share is about -9.5%, not -10.2% [e].
- **The cutoff.** Base found 15,812 with 5,733 nodes left to solve, r12 with 304, so base fathomed a few nodes
  with the tighter cutoff that r12 branched (36 nodes). The incumbent's timing favored base.

## tai50b and sko42

On tai50b (`../tai50b_ab`) rule 12 cost 9.5% more CPU. There it decided at only 13 nodes, at depths 5 and 6
where QPB first came within 28% of the cutoff, and did worse at 10 of them (p = 0.09). Above that, its gate
handed every choice to rule 9.

On sko42 the root's QPB gap is 11.5%. The gate was open at every node, and rule 12 made 447 choices from
depth 3, better at 305.

The two results do not conflict. On tai50b the gate kept rule 12 out of the top of the tree, and the few
choices it made were at the gate's edge. The evidence for rule 12 is where its gate is open: tho30, nug30,
tho40 and now sko42, all grid instances.

## Caveats

- **One run each.** A repeat would move the totals by about the 0.8% seen on identical nodes, and by where
  the optimum turns up. The comparison is over 447 choices, better at 305, not over one node.
- **The start costs wall time, not CPU, in both arms.** Before the coordinator started, the root's strong
  branching ran as one process for 2 h 04 min (10:56 am to 1:00 pm Pacific). Then came twelve depth-1 units,
  one node each, of 33 to 133 CPU minutes, nine of them over 99. The coordinator's log, every 30 s, shows
  what that did to the slots. The worker joined 9 minutes in (its group is raised when the coordinator
  starts). For the first 2 hours, 9 to 36 of the 71 slots were leased: the three short depth-1 nodes'
  subtrees were small and soon done. All 71 were leased from 2.1 h on, with 76 to 140 units queued.
  Of the idle slot-hours over the whole run (base 123, 28%; r12 118, 30%), the first 2 hours hold 109 and
  106, about 1.5 h of wall [e]. The tail holds the rest. The start is the same in both arms and is not what
  this A/B measures.

```
python3 -I experiments/tai50b_ab/diverge.py \
  infra/phase1/runs/sko42-261202-base/nodes.txt.gz infra/phase1/runs/sko42-261202-r12/nodes.txt.gz
```

## sko49's step-2 arms (Dec 8)

Six whole sko42 trees, sko49's recipe on sko42's grid and at most one change each (`infra/phase1/specs/
sko42-s49arms.spec`, `sko42-s49arms2.spec`; base, a repeat of it, strong branching gated, an earlier hand-over, cp's
pair, the hand-over and cp's pair together). The write-up is in `docs/next_runs.md` ("Step 2's results" and "The
second batch's results"); the comparison by depth is `arms_s49_by_depth.txt`, with each arm's worker speed
(ms per DNN iteration) and its CPU normalized by it, which the comparison needs: the workers differed by up to
8.5% on the same work:

```
python3 -I experiments/sko42_ab/arms_by_depth.py \
  infra/phase1/runs/sko42-261208-{base2,base,ho10,cp,hocp,sbg}
```

## RC precision (Dec 14)

[Three guided solves and their matched children](rc_scale.md) compare no
RC, a fixed scale of 256 and automatic precision. Automatic screening
saved 12.79 CPU hours over the control.
