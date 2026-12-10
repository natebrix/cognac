# tho40 rerun under tho40c_sb_r12_cp.par (Dec 10 UTC = evening of Dec 9 PT), measuring all validated solver,
# branching, cut-phase, and search-order improvements since tho40-261122 (6,795 CPU h, 27.6 h wall after 3.4 h
# init, 2,720,424 nodes):
#   - Rule 12 (BRANCH_HYBRID_LA, branch.xbar_lines = 2) from depth 2 down (replacing rule 9; tho40 root QPB gap
#     is 18.2%, under rule 12's 28% gate)
#   - Modernized SB at depths 0-2 (sb.early=2, sb.exp=auto, sb.shortlist=hybrid, sb.screen=50:2, sb.reuse=1;
#     d2 gate sb.gap=0.10; no d3 SB)
#   - cut.cp_extrap = 100:1:30:2 on top of tho40c's proven cut phase (zone 0.06, wc=2.88, cp_wc_gap=300,
#     handover 20:0:0.22:1.5:100:3:1.25, dnn.retry=1, dnn.cross_first=0)
#   - Guided search order (PR #2: start.sh defaults GUIDE=QAPSOLN/tho40.sln so 240,516 is found right after d1
#     instead of 6.8 h in as on tho40-261122)
#
# Six 48-core Spot workers (c7a.12xlarge or siblings: 288 of 300 Spot vCPUs) + c7a.2xlarge coordinator on demand
# = 295 slots. Worker group stays at 0 during root init (~1-1.3 h with sb.early=2 + sb.screen=50:2), then d1
# firings finish in ~30-45 min and all 295 slots run the tree. Expected ~3,800-4,800 CPU h (~13-18 h wall, ~$55)
# vs tho40-261122's 6,795 CPU h / 31.0 h total wall [e]. 48 h limit.
#
# The incumbent is start.sh's default, 240,518 (best known 240,516 + 2), public and traced.
PROBLEM=tho40
RUN=tho40-261210
PARAMS=infra/phase1/recipes/tho40c_sb_r12_cp.par
WORKERS=6
HOURS=48
