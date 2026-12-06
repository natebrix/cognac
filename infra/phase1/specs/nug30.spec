# nug30 for the solver paper's Table tab:nug30 (docs/solver_paper on claude/solver-paper, Dec 5): from
# 6,126, the best known + 2, so that the search has to find 6,124 itself, under recipes/nug30.par as it
# stands (rule 9 in every row and the DNN bound at every depth since Nov 18) and today's code. The table's
# EPYC row is nug30-c7a (Nov 13, acf08a6: rule 2 in the last row, DNN at depths 1-7, from 6,124: 3,688
# nodes, 2,545 CPU s, 325 s on 16 slots); nug30-smoke-261119 ran today's recipe from 6,124 (3,688 nodes,
# 2,527 CPU s, 439 s on 71 slots). About 1,300-2,500 CPU s of work [e], 30-45 minutes in all with the
# coordinator's build and gates; a dollar or two. Data and flags as the smoke's (no symmetry file);
# traced, so the tree's record (no parentless node, no missing unit) is there for the paper.
PROBLEM=nug30
PARAMS=infra/phase1/recipes/nug30.par
INCUMBENT=6126
FLAGS=none
UNITS="--budget 60 --target-unit-cpu 60 --steal-after 20 --checkpoint-every 20 --ckpt-upload 60 --trace"
VISIBILITY=public
WORKERS=1
HOURS=2
DISK=32
