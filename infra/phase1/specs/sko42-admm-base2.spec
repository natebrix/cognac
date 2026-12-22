# Only the missing control for sko42-admm-fast. Keep the original run directory intact.
# Same solver tree and fleet as the pair in sko42-admm.spec.
PROBLEM=sko42
RUN=sko42-admm-base2
PARAMS=infra/phase1/recipes/sko42_rc_both.par
GUIDE=QAPSOLN/sko42.sln
INCUMBENT=15814
WORKERS=1
WORKER_TYPE=c7a.12xlarge
WORKER_TYPES=c7a.12xlarge,m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=c7a.2xlarge
COORD_SLOTS=7
HOURS=8
