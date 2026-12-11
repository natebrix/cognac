# tai50b standalone CP-ADMM A/B (Dec 11): cheap two-arm follow-up to tai50b-261210.
#
# In tai50b-261210, ho (dnn.gu_zone=0 + cut.handover=10:0:5) blew up 3.0x (104.6 -> 313.1 CPU h,
# 6,613 -> 71,207 nodes), masking the clean win from the CP-ADMM accelerators on the next rung
# (hocp vs ho: -13.3% CPU, -22.2% nodes, +66,388 tighter root bound). This spec tests the four
# CP-ADMM settings directly on top of tai50b.par while preserving dnn.gu_zone=0.003 and
# cut.giveup=2400:0 (no cut.handover).
#
#   base   recipes/tai50b.par: control (104.6 CPU h, 6,613 nodes)
#   cp     recipes/tai50b_cp.par: base + cut.cp_sweeps=2:1, cut.cp_extrap=100:1:30:2,
#          cut.cp_wc_gap=150000, cut.cp_lazycert=1
#
# One 48-core Spot worker per arm (96 of 300 Spot vCPUs). About 3.5-4.2 h wall, ~180-200 CPU h
# (~$2.50) total [e]. 16 h limit.
#
# Read results (normalize by host speed with arms_by_depth.py):
#   for a in base cp; do infra/phase1/collect.sh tai50b-261211-$a; done
#   grep -h -E "^nodes |^CPU s" infra/phase1/runs/tai50b-261211-*/compare.txt
PROBLEM=tai50b
RUN=tai50b-261211
ARMS="base=infra/phase1/recipes/tai50b.par cp=infra/phase1/recipes/tai50b_cp.par"
WORKERS=1
HOURS=16
