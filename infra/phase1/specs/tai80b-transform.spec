# Transformed tai80b frontier test: cross-cluster + 5-point hypermetric cuts,
# warm-child CP acceleration, adaptive Chebyshev, cut.xbar=1, and Work RSS slimming.
# Slimmed Work RSS (~3.0-3.6 GiB/slot at m=80 vs 8.83 GiB) doubles r7a.12xlarge
# concurrency from WORKER_SLOTS=24 to WORKER_SLOTS=48 (all 48 physical cores).
# For Intel AMX-BF16 (dnn.amx=1 is already enabled in tai80b_transform.par),
# swap WORKER_TYPE/WORKER_TYPES to r7i.16xlarge with WORKER_SLOTS=32 (32 physical cores).
PROBLEM=tai80b
RUN=tai80b-transform
PARAMS=infra/phase1/recipes/tai80b_transform.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 600 --large-depth 1 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=4
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=14
DISK=100
