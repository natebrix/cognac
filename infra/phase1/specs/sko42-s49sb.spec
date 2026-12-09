# Modernized & deeper strong branching test on whole sko42 trees (Dec 9): nested four-arm ladder on top of
# sko42_s49_r12_hocp.par (step 2's winning cut-phase recipe) with PR #2's guided search order (GUIDE defaults to
# QAPSOLN/sko42.sln so every arm enumerates 15,812 at the start).
#
# In sko42-261208-sbg, sko49's gates (0.10 at d2, 0.08 at d3) fired on only 1 depth-2 node and 0 depth-3 nodes on
# sko42, leaving deeper strong branching untested. This spec uses sko42-calibrated gates and modernized SB
# (sb.exp = auto, sb.shortlist = hybrid, sb.screen = 50:2 with Stage 1->2 ADMM continuation, sb.reuse = 1):
#   hocp   recipes/sko42_s49_r12_hocp.par: control arm (legacy SB at d0-d1: root power=8, d1 plain sum, xbar,
#          no screening, reuse=0; rule 10 at d2; rule 12 at d3+)
#   sb01   recipes/sko42_s49_r12_hocp_sb01.par: modernize d0-d1 SB only (auto, hybrid, 50:2, reuse=1)
#   sbd2   recipes/sko42_s49_r12_hocp_sbd2.par: sb01 + depth-2 SB at sb.gap = 0.06 (~34 firings, 67% of d2+ CPU;
#          exact node-for-node paired comparison vs sb01's rule 10)
#   sbd23  recipes/sko42_s49_r12_hocp_sbd23.par: sbd2 + depth-3 SB at sb.gap = 0.045 (~32 firings, 35% of d3+ CPU;
#          exact node-for-node paired comparison vs sbd2's rule 12)
#
# Key readout for sko49: in addition to host-normalized total CPU (arms_by_depth.py), measure the downstream
# subtree reduction g (nodes and non-SB DNN CPU below each fired node) in sbd2 vs sb01 and sbd23 vs sbd2. On
# sko49, gap >= 0.10 d2 subtrees average ~204 CPU h and gap >= 0.08 d3 subtrees ~87 CPU h (vs ~2.5-3.5 CPU h per
# screened firing), so even a 5-10% downstream reduction on sko42 translates to thousands of CPU hours on sko49.
#
# One 48-core worker an arm (c7a.12xlarge or sibling: 192 of 300 Spot vCPUs; four c7a.2xlarge coordinators on
# demand, 55 slots an arm). About 5-7 h wall and ~1,000 CPU h (~$14) in all [e]. 24 h at most.
#
# Read results (normalize by host speed with arms_by_depth.py):
#   for a in hocp sb01 sbd2 sbd23; do infra/phase1/collect.sh sko42-261209-$a; done
#   grep -h -E "^nodes |^CPU s" infra/phase1/runs/sko42-261209-*/compare.txt
#
# Path check: strong branching chooses lines and never changes node bounds; all four share sko42_s49_r12_hocp.par's
# bound settings, which passed experiments/tho40b_analysis/path_check on Dec 8.
#
# The name carries the planned UTC date of the launch (Dec 9 UTC = evening of Dec 8 PT); another day, change RUN
# here and commit.
PROBLEM=sko42
RUN=sko42-261209
ARMS="hocp=infra/phase1/recipes/sko42_s49_r12_hocp.par sb01=infra/phase1/recipes/sko42_s49_r12_hocp_sb01.par sbd2=infra/phase1/recipes/sko42_s49_r12_hocp_sbd2.par sbd23=infra/phase1/recipes/sko42_s49_r12_hocp_sbd23.par"
WORKERS=1
HOURS=24
