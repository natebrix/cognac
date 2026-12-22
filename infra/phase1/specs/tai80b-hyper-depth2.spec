# Launch after tai80b-hyper-frontier's coordinator and workers have shut down.
# The Dec 20 depth-two survey again, from the count-row frontier: up to four remaining
# grandchildren per branching root child, the same seed, each bounded once.
# On record without count rows (tai80b-depth2): 2,034 (128) of 5,457 branch, 6,277 CPU h.
PROBLEM=tai80b
RUN=tai80b-hyper-depth2
FROM=tai80b-hyper-frontier
SAMPLE=level:2:4
SAMPLE_SEED=20261220
PARAMS=infra/phase1/recipes/tai80b_hyper.par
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
