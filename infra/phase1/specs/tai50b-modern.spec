# tai50b modernization A/B (Dec 10): nested four-arm ladder testing whether our unified cut-phase and
# subspace-kernel philosophy (from sko42, nug30, and params v2) accelerates the tai*b Euclidean family
# (and informs tai60b and sko49).
#
# In tai50b-261202-r9 (104.0 CPU h, 6,629 nodes), 58% of all CPU was in cut phases (33.4 h fathomed,
# 33.4 h non-fathoming phases forced to run all 2,400 iterations because v1 couldn't keep cut.stall = 0
# at the root while enabling stopping on children).
#   base     recipes/tai50b.par: control (current 104 CPU h record, now with PR #2 guide)
#   ho       recipes/tai50b_ho.par: dnn.gu_zone = 0 + params-v2 [dnn dnn-root] keeping 6,000-iter root
#            while enabling cut.handover = 10:0:5 on all children
#   hocp     recipes/tai50b_hocp.par: ho + cut.cp_extrap = 100:1:30:2 + cut.cp_lazycert = 1 +
#            cut.cp_sweeps = 2:1 + cut.cp_wc_gap = 150000 (near-miss bottom quartile keeps w=0.36)
#   hocp_c2  recipes/tai50b_hocp_c2.par: hocp + dnn.cheb = 2 + dnn.tight_lam = 1 (nug30 Round-4 -7.5%
#            ms/iter kernel win, tested on n = 50 AWS hardware)
#
# One 48-core Spot worker per arm (192 of 300 Spot vCPUs; launch after tho40-261210 finishes so quota is
# free). About 3-4.5 h wall, ~300-350 CPU h (~$5) total [e]. 24 h limit.
#
# Read results (normalize by host speed with arms_by_depth.py):
#   for a in base ho hocp hocp_c2; do infra/phase1/collect.sh tai50b-261210-$a; done
#   grep -h -E "^nodes |^CPU s" infra/phase1/runs/tai50b-261210-*/compare.txt
PROBLEM=tai50b
RUN=tai50b-261210
ARMS="base=infra/phase1/recipes/tai50b.par ho=infra/phase1/recipes/tai50b_ho.par hocp=infra/phase1/recipes/tai50b_hocp.par hocp_c2=infra/phase1/recipes/tai50b_hocp_c2.par"
WORKERS=1
HOURS=24
