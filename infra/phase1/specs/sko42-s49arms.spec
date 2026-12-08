# sko49's recipe chosen on whole sko42 trees (docs/next_runs.md, "Step 2: the recipe on sko42", Dec 7): four arms
# side by side, each sko49's recipe with sko42's grid and at most one change, solved from the root to the end.
# sko42 is sko49's family (Skorin-Kapov grids) and solves in about 300 CPU h, where a sample of sko49's own
# frontier would cost 2,880 CPU h an arm (docs/next_runs.md, "The paused estimate and params version 2"); that is
# how rule 12 was measured (specs/sko42-ab.spec: 0.90 of the CPU, 0.85 of the nodes).
#   base  recipes/sko42_s49_r12.par: sko49_d2r10_sb_r12.par (sko49's recipe with rule 12 and branch.xbar_lines = 2
#         from depth 3, sko42's measured change) with cut.grid = 6:7
#   sbg   and DNN strong branching at depths 2-3, gated at relative gaps 0.10 and 0.08 (experiments/sb_gate:
#         4-16% of sko49's run [e])
#   ho10  and cut.handover = 10:0:5 in place of 27:0:5 (experiments/giveup_rules: 2-4% [e])
#   cp    and wil50's cut-phase pair, cut.cp_wc_gap at sko42's scale (49) and cut.cp_extrap (wil50: 1.17 of the
#         CPU without it, in its tuning run; unmeasured on the sko family, whose phases use wc = 1.4)
# The incumbent is start.sh's default, the best known 15,812 + 2, so each arm's tree is fixed by its settings and
# the arms differ only by them: CPU and nodes compare directly. A change of a few percent is then read from one
# run each, on the same instance types (every arm's worker and coordinator AMD EPYC 9R14 in sko42-ab; check
# hosts in each collect). The root, the same in every arm but ho10's and cp's phases, is in each arm's CPU.
#
# One worker an arm (a 48-core c7a.12xlarge or an m7a/r7a sibling, start.sh's default since Dec 4: four of them,
# 192 of the 300 Spot vCPUs, and four c7a.2xlarge coordinators on demand): 55 slots an arm, where sko42-ab's had
# 71 (16xlarge workers). sko42-ab's arms took 8 to 8.3 h from launch to the end, the root's strong branching inside
# qapctl init included, about 4 h of it not shortened by slots; at 55 slots about 9-10 h [e], sbg's firings at
# depths 2-3 adding some. About 280-310 CPU h an arm, 1,200 CPU h and about $15 in all [e]. 24 h at most.
#
# Read each arm against base (collect.sh each; nodes.txt.gz for depths):
#   for a in base sbg ho10 cp; do infra/phase1/collect.sh sko42-261208-$a; done
#   grep -h -E "^nodes |^CPU s" infra/phase1/runs/sko42-261208-*/compare.txt
# sko49's run of record (a fresh start from the root, 720 hours: docs/next_runs.md) takes sko49_d2r10_sb_r12.par
# with each change that saves CPU here; cp's at 72 (sko49's cutoff, 23,388). Changes that each save a few percent
# are not measured together: if two or more pass, their sum is the expectation, not a measurement.
#
# The path check (experiments/tho40b_analysis/path_check, "sko42 arms", Dec 7): PASS for base, ho10 and cp, each
# without strong branching, which chooses lines and never bounds a node; sbg's path is base's.
#
# The name carries the planned UTC date of the launch; another day, change it here and in the lines above, and
# commit. sko42-261207's four arms (Dec 7, 8:08 AM PT) stopped at their coord gate before init, each within
# about 10 minutes: coord/params_v1.py imported a file from tools/, which the archive leaves out
# (infra/phase1/archive_check.sh, run by launch.sh, now catches that at launch). Their names keep the hosts'
# records, so the relaunch takes the next day's.
PROBLEM=sko42
RUN=sko42-261208
ARMS="base=infra/phase1/recipes/sko42_s49_r12.par sbg=infra/phase1/recipes/sko42_s49_r12_sbg.par ho10=infra/phase1/recipes/sko42_s49_r12_ho10.par cp=infra/phase1/recipes/sko42_s49_r12_cp.par"
WORKERS=1
HOURS=24
