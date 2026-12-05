# tai60b to the end a second time, for the solver paper (docs/solver_paper on claude/solver-paper), Dec 5:
# under recipes/tai60b.par as it stands, which has rule 9 in the last strategy row where the run of
# record, tai60b-261117 (331,149 nodes, 3,597 core-hours, 30.35 h on 128 slots; 316361fc, relaunched at
# 8df95737), had rule 2. The file at that run's commit differs from today's in that row only
# (docs/solver_paper/notes: the two files were diffed). One change, so the effect is the rule's:
#   - on tai50b the same change took 8,216 nodes to 6,629 (experiments/rule9_bottom);
#   - in tai60b-261117, depth 7 and below, where rule 2 chose, held 81% of the nodes and 75% of the CPU,
#     and rule 2's tie-break took location 54 at all 97 branchings of depth 7 (experiments/tai60b_postmortem).
# What it is for: every first-time solve of the paper under one family of settings; a second complete
# solve of tai60b; the tree's record (traced, public) kept this time. No strong branching: its effect has
# not been measured on any problem, and a second change would not be separable in a tree that two
# branchings decide (Nathan, Dec 5). No estimate first (Nathan: no time), and none exists for this recipe:
# the size is unknown; 3,597 core-hours is the rule 2 tree's, and the tree could come out larger.
# No path check exists for tai60b. The run starts from the best known + 1, so it has to find 608,215,054
# itself: a path wrongly cut shows as a run that ends without the optimum (compare.py).
# Machines: m7a.16xlarge by recipes/defaults.txt (3 GiB a process). Four workers, 256 of the 300 Spot
# vCPUs; tai60b-261117 kept 128 slots 93% busy, and whether this tree fills 256 is not known. With
# WORKERS=2 the run repeats that fleet (about 30 h then [e]).
PROBLEM=tai60b
PARAMS=infra/phase1/recipes/tai60b.par
WORKERS=4
HOURS=96
