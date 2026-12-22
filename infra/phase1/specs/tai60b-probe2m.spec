# Compare solver CPU and live proof depths against tai60b-p36. Stop after 12 hours.
PROBLEM=tai60b
RUN=tai60b-probe2m
PARAMS=infra/phase1/recipes/tai60b_probe2m.par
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
HOURS=12
