# Compare total CPU with the archived tai60b-frozen arm. Keep its 260 slots,
# initial upper bound, no guide, tracing and work unit sizes.
# Record every live CP probe, including misses. See experiments/admm_loop/early_rc/late/.
PROBLEM=tai60b
RUN=tai60b-live
PARAMS=infra/phase1/recipes/tai60b_live.par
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
