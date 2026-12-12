# Two fresh solves at the same commit. cp is the control from tai50b-261211-cp.
# rc adds the two residual-search budgets. See experiments/triangle_slack/production/.
PROBLEM=tai50b
RUN=tai50b-rc
ARMS="cp=infra/phase1/recipes/tai50b_cp.par rc=infra/phase1/recipes/tai50b_cp_rc.par"
INCUMBENT=458821518
GUIDE=QAPSOLN/tai50b.sln
UNITS="--budget 600 --target-unit-cpu 600 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
WORKERS=1
WORKER_TYPE=c7a.12xlarge
WORKER_TYPES=c7a.12xlarge,m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=c7a.2xlarge
COORD_SLOTS=7
HOURS=16
