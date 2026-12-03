# sko42, rule 12 against rule 9 below depth 2, side by side (Dec 2): a record attempt in CPU time, what a
# paper reports, and rule 12's test on a grid instance, where QPB's gap (11.5% at the root) keeps its 28% gate
# open at every node (on tai50b it decided at 13 nodes and cost 9.5% more CPU: experiments/tai50b_ab).
#   base  recipes/sko42_d2r10_sb_early.par: sko42's default, never run to the end: sko42-261124's file
#         (strong branching at depths 0-1, rule 10 at depth 2, rule 9 below) with sb.early = 2, the same
#         choices for less strong-branching CPU; the control, and a record candidate on its own (sko42-261124,
#         f801ef08: 68,312 nodes, 1,176,912 CPU s, 327 h, root included; the code is faster since: tai50b's
#         tree took 10.8% less CPU on Dec 2 than on Nov 18);
#   r12   recipes/sko42_d2r10_sb_early_r12.par: the same with rule 12 in place of rule 9 from depth 3 down and
#         branch.xbar_lines = 2. In sko42-261124 the subtrees from depth 3 held 215 of the 327 CPU h.
# The same commit, CPU and units (start.sh's 20-minute traced units, as sko42-261124), so the arms' CPU totals
# compare with each other and with sko42-261124's. One worker an arm: CPU is the measure, and sko42-261124 kept
# 46% of its 135 slots busy. About 300 CPU h and 6 to 8 h an arm [e]; 2 of the 4 Spot workers. The incumbent
# is start.sh's default (the best known 15,812 + 2).
PROBLEM=sko42
RUN=sko42-261202
ARMS="base=infra/phase1/recipes/sko42_d2r10_sb_early.par r12=infra/phase1/recipes/sko42_d2r10_sb_early_r12.par"
WORKERS=1
HOURS=24
