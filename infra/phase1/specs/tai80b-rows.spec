# A private comparison of overlapping alternatives from the same two warm states.
# Under 6:20 and 6:36, bound all 79 children per row plus two draws per survivor.
PROBLEM=tai80b
RUN=tai80b-rows
FROM=tai80b-frontier
SAMPLE=rows:6:20,36:11,75:2
SAMPLE_SEED=20261220
PARAMS=infra/phase1/recipes/tai80b_frontier.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 1 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=8
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=24
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=14
DISK=100
