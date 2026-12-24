# Keep the original frontier idle. Read its known descendants and replay the 47
# branching draws from the finished depth-two survey under the same settings.
# Depth 3 draws up to 2 per known parent and 12 per replay. Depths 4 onward
# draw up to 8, 6, 4, then 2 per branching parent until the sampled paths close.
PROBLEM=tai80b
RUN=tai80b-hyper-tail
FROM=tai80b-hyper-frontier
SAMPLE=tail:tai80b-hyper-depth2:2:12:8:6:4:2
SAMPLE_SEED=20261224
PARAMS=infra/phase1/recipes/tai80b_hyper.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 1 --large-depth 2 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=10
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=24
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=18
DISK=150
