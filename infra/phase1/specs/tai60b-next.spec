# Compare each change separately against the fixed 2M live probe control.
# Four runs with two 48-vCPU Spot workers each and one on-demand coordinator per run.
PROBLEM=tai60b
RUN=tai60b-next
ARMS="base=infra/phase1/recipes/tai60b_probe2m.par adaptive=infra/phase1/recipes/tai60b_adaptive.par compact=infra/phase1/recipes/tai60b_compact.par sweeps=infra/phase1/recipes/tai60b_sweeps.par"
INCUMBENT=608215055
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 600 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
WORKERS=2
WORKER_TYPE=m7a.12xlarge
WORKER_TYPES=m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=m7a.2xlarge
COORD_SLOTS=4
HOURS=12
