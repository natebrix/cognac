# Count rows on tai60b's whole tree: the current baseline recipe against the same recipe with
# cut.hyper = 10000:6:1000 (experiments/tai80b_ideas/README.md). Both arms at this commit, as
# tai60b-geo was run: two 48-vCPU Spot workers and one on-demand coordinator an arm.
# On record for the baseline: tai60b-geo-base, 740 nodes, 58.1 CPU h, root 605,515,697, 52 children.
# The on arm's root, run on one core here (Dec 21): 606,816,823, 45 children, 4,980 CPU s.
PROBLEM=tai60b
RUN=tai60b-hyper
ARMS="base=infra/phase1/recipes/tai60b_probe2m.par on=infra/phase1/recipes/tai60b_hyper.par"
INCUMBENT=608215055
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 600 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
WORKERS=2
WORKER_TYPE=m7a.12xlarge
WORKER_TYPES=m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=m7a.2xlarge
COORD_SLOTS=4
HOURS=12
