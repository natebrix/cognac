# Compare adaptive live probes with probes off, keeping two-sided child screening.
# Two runs with one 48-vCPU Spot worker and one on-demand coordinator per run.
PROBLEM=sko42
RUN=sko42-next
ARMS="off=infra/phase1/recipes/sko42_rc_both.par adaptive=infra/phase1/recipes/sko42_adaptive.par"
GUIDE=QAPSOLN/sko42.sln
INCUMBENT=15814
WORKERS=1
WORKER_TYPE=c7a.12xlarge
WORKER_TYPES=c7a.12xlarge,m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=c7a.2xlarge
COORD_SLOTS=7
HOURS=12
