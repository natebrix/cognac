# tai50b, rule 12 against rule 9, side by side (Dec 2): the first run of rule 12 (BRANCH_HYBRID_LA,
# ported to cognac Dec 1) and the record attempt, measured in CPU time, what a paper reports.
#   r9   recipes/tai50b_r9.par: rule 9 at every level, the recipe of tai50b-r9 (Nov 18, e406a047:
#        6,629 nodes, 116.5 CPU h, the root included; 5.54 h from init to the end), the control;
#   r12  recipes/tai50b_r12.par: the same file with rule 12 at every level and branch.xbar_lines = 2
#        (cheap-branch's tai50b_r15.par: 7,167 nodes, 56.8 CPU h on the M2 Pro).
# Its laptop gain (-12.7% nodes, -17.4% CPU) was against a rule 9 / rule 2 solve; against rule 9 at
# every level nothing is known yet, which is what the control is for: the same commit, the same CPU (the
# worker group's c7a, m7a and r7a are one EPYC 9R14 core; the coordinators c7a.2xlarge) and the same units
# (recipes/tai50b.sh, as tai50b-r9), so the arms' CPU totals compare with each other and with tai50b-r9's.
# About 120 CPU h and 5.5 h an arm [e]: tai50b-r9 ran within 9% of its critical path (5.07 h, the root's
# 4,297 s then 1,000 to 1,500 s a node to depth 6), so a second worker would not shorten it. Spot (the
# on-demand quota, 64 vCPUs, holds the two coordinators but not a 64-core worker beside them): 2 of the
# 4 Spot workers. The incumbent is start.sh's default, the best known 458821517 + 1.
PROBLEM=tai50b
RUN=tai50b-261202
ARMS="r9=infra/phase1/recipes/tai50b_r9.par r12=infra/phase1/recipes/tai50b_r12.par"
WORKERS=1
HOURS=24
