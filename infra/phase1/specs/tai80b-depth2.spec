# Launch after tai80b-frontier shuts down (scheduled for Dec 19, 9:49 PM Pacific).
# Use its remaining depth-two nodes and warm states without changing the source.
PROBLEM=tai80b
RUN=tai80b-depth2
FROM=tai80b-frontier
SAMPLE=level:2:4
SAMPLE_SEED=20261220
PARAMS=infra/phase1/recipes/tai80b_frontier.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 1 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=6
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=24
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=10
DISK=100
