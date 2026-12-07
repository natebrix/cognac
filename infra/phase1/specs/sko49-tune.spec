# sko49's tuning round (docs/next_runs.md, "Choosing among them"): four arms side by side, each solving the same
# sample of sko49-est-261204's open nodes to the end (FROM, SAMPLE: coord/sample.py), compared node by node
# (experiments/estimates_nov19/paired.py), as wil50-tune-261125 was. The estimate ran under sko49_d2r10_sb.par; each
# arm adds one change to the arm before it:
#   base   sko49_d2r10_sb.par, the estimate's recipe
#   xl2    rule 9's shortlist two rows and two columns a side (branch.xbar_lines = 2), wil50's change of Nov 24
#   r12    rule 12 in place of rule 9 from depth 3 down, with xl2: sko42's (0.90 of the CPU in its A/B)
#   r12g   r12 and wil50's cut-phase pair (cut.cp_wc_gap = 150, cut.cp_extrap = 100:1:30:2), unmeasured at sko49's
#          wc = 1.4
# The arms act from the sampled nodes down; rule 12's choice at depth 3 is not in them.
#
# On wil50 this design (150 depth-4 nodes asked, 133 taken, in proportion to the square root of their dives'
# estimates) told its arms apart: without branch.xbar_lines = 2 1.07x the CPU (5-95% 1.02-1.14), without the
# cut-phase pair 1.16x (1.13-1.18), without both 1.25x (paired.py on infra/phase1/runs/wil50-tune-261125-*). Read
# each arm against base and each against the arm before it (paired.py takes its first record as the baseline):
#   python3 -I experiments/estimates_nov19/paired.py infra/phase1/runs/sko49-tune-261205-{base,xl2,r12,r12g}
#   python3 -I experiments/estimates_nov19/paired.py infra/phase1/runs/sko49-tune-261205-{xl2,r12}
#   python3 -I experiments/estimates_nov19/paired.py infra/phase1/runs/sko49-tune-261205-{r12,r12g}
# The run of record takes the best arm; its size is the estimate's times that arm's ratio to base.
#
# Before the launch, with sko49-est-261204 paused and collected (infra/phase1/collect.sh sko49-est-261204), the
# sample's cost from its dives:
#   python3 -I experiments/estimates_nov19/sample_design.py infra/phase1/runs/sko49-est-261204 --depths 3,4
# Its row "pi ~ size^0.5, n 150" at depth 4 is the CPU an arm [e] (wil50's read 182 CPU h; its arms ran 172-221).
# Keep an arm under about 400 CPU h: ask fewer nodes if it reads more (SAMPLE=4:100), and if the solve left few
# depth-4 strata (under 500: it stopped inside depth 3), sample depth 3 by the same row there. sko49's depth-4
# subtrees are larger than wil50's [e] (its depth-3 nodes 21% fathomed at the first solve, wil50's 74%).
#
# One worker an arm (four c7a.12xlarge, 192 of the 300 Spot vCPUs, and four coordinators on demand): 48 slots and
# the coordinator's 7 an arm, so 175-400 CPU h is 4-9 h of wall [e]; 24 h at most. The arms run side by side on
# the same instance types, which their CPU needs to be compared. The incumbent is start.sh's default, the
# estimate's (the best known 23,386 + 2). The name carries the planned UTC date of the launch; another day, change
# it here and in the paired.py lines above, and commit.
#
# The arms' path checks (Dec 3, experiments/tho40b_analysis/path_check, each file less its sb.* lines, as
# sko49_d2r10_sb.par's of Nov 24): see that README's sko49 section.
# Dec 7: not to be launched as it stands: SAMPLE=4:150 reads 2,880 CPU h an arm on the collected estimate, not
# 175-400, since the heavy depth-4 nodes are taken with certainty (docs/next_runs.md, "The paused estimate and
# params version 2"). That sko49-est-261204 ran under params version 1 no longer matters to a sampled run.
# Superseded (Dec 7) by specs/sko42-s49arms.spec: the same question on whole sko42 trees, about 300 CPU h an arm.
PROBLEM=sko49
RUN=sko49-tune-261205
FROM=sko49-est-261204
SAMPLE=4:150
SAMPLE_SEED=1
ARMS="base=infra/phase1/recipes/sko49_d2r10_sb.par xl2=infra/phase1/recipes/sko49_d2r10_sb_xl2.par r12=infra/phase1/recipes/sko49_d2r10_sb_r12.par r12g=infra/phase1/recipes/sko49_d2r10_sb_r12g.par"
VISIBILITY=private
WORKERS=1
HOURS=24
