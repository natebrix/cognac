# Step 2's second batch (docs/next_runs.md, "Step 2's results", Dec 8): two more arms on whole sko42 trees, after
# specs/sko42-s49arms.spec's four (sko42-261208-base, -sbg, -ho10, -cp), on the same instance types.
#   hocp   recipes/sko42_s49_r12_hocp.par: base with ho10's and cp's changes together. Alone each saved CPU (ho10
#          -6.7% with more and cheaper nodes, cp -5.0% with fewer, one run each); both change the cut phase, so
#          their savings may overlap. This measures the pair before it goes into sko49's file (cp's at 72 there).
#   base2  recipes/sko42_s49_r12.par, base again, unchanged: how much a repeat moves the totals. Every arm starts
#          at 15,814 and finds 15,812 itself, which tightens the pruning from then on, so when a run finds it moves
#          its tree a little; base2 against base measures that, and so what a few percent from one run is worth.
# The root cache (coord/coordinator.py, frontier_key) holds base's frontier pass, keyed on the solver binary, the
# coordinator's CPU, the data and the resolved settings: if this launch's build and CPU match base's, base2 reads it
# back (the same frontier, its recorded CPU) and measures the tree below it; otherwise it repeats the root, which
# is deterministic. hocp's settings differ, so its root runs.
#
# One 48-core worker an arm (c7a.12xlarge or a sibling, 96 of the 300 Spot vCPUs) and a c7a.2xlarge coordinator on
# demand: 55 slots an arm, as the first four. They took 5.7 to 6.3 h and 230-260 CPU h each; about 500 CPU h and
# $8 in all [e]. 24 h at most.
#
# Read each against base, and base2 against base (collect.sh each; nodes.txt.gz for depths):
#   for a in hocp base2; do infra/phase1/collect.sh sko42-261208-$a; done
#   grep -h -E "^nodes |^CPU s" infra/phase1/runs/sko42-261208-*/compare.txt
#
# The path check (experiments/tho40b_analysis/path_check, "sko42 arms"): base's passed (Dec 7); hocp's (without
# strong branching, which chooses lines and never bounds a node) is to pass before the launch (Dec 8).
#
# The name carries the planned UTC date of the launch, the first four arms' (before 4 PM PT on Dec 8); another
# day, change it here and in the lines above, and commit.
PROBLEM=sko42
RUN=sko42-261208
ARMS="hocp=infra/phase1/recipes/sko42_s49_r12_hocp.par base2=infra/phase1/recipes/sko42_s49_r12.par"
WORKERS=1
HOURS=24
