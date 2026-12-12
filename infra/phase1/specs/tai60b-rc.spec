# One full proof with the exit-only RC bound. Compare with tai60b-261205.
# Keep the same guide-free incumbent, tracing, 600s units and 260 slots.
# Allow memory for 64 simultaneous DNN solves and their RC buffers per worker.
# See experiments/triangle_slack/tai60b/ for the isolated early-probe experiment.
PROBLEM=tai60b
RUN=tai60b-rc
PARAMS=infra/phase1/recipes/tai60b_rc.par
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
