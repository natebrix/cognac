# Compare total solver CPU with tai60b-retry. Both child retry limits change.
PROBLEM=tai60b
RUN=tai60b-p36
PARAMS=infra/phase1/recipes/tai60b_p36.par
INCUMBENT=608215055
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 600 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
WORKERS=4
WORKER_TYPE=m7a.16xlarge
WORKER_TYPES=m7a.16xlarge,r7a.16xlarge
WORKER_SLOTS=64
MARKET=spot
COORD_TYPE=m7a.2xlarge
COORD_SLOTS=4
HOURS=24
