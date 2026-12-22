# Use choices/panel.py --launch. The read-only preflight records the actual
# three line lists in runs/tai80b-nbest/panel.json before start.sh commits it.
PROBLEM=tai80b
RUN=tai80b-nbest
FROM=tai80b-frontier
SAMPLE=${QAP_NBEST_SAMPLE:-rows:missing-preflight}
SAMPLE_SEED=20261221
PARAMS=infra/phase1/recipes/tai80b_frontier.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 1 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=10
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=24
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=24
DISK=100
