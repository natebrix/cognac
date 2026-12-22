# Compare a single frozen exit probe with the completed tai60b-rc run.
# Keep the same guide-free incumbent, tracing, 600s units and 260 slots.
# Allow memory for 64 simultaneous DNN solves and their RC buffers per worker.
# Keep post-CP RC and screen every eligible frozen exit regardless of gap.
PROBLEM=tai60b
RUN=tai60b-frozen
PARAMS=infra/phase1/recipes/tai60b_frozen.par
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
