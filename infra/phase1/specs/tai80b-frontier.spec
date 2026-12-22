# One traced solve. Prioritize the first generation, then explore below it.
# The deadline includes the serial root. Keep the ledger for possible resumption.
PROBLEM=tai80b
RUN=tai80b-frontier
PARAMS=infra/phase1/recipes/tai80b_frontier.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 600 --large-depth 1 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=4
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=24
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=14
DISK=100
