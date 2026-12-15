# Three complete solves. Compare both against auto for screening, then live against both for probes.
# Each arm requests one 48-vCPU Spot worker and an on-demand coordinator for up to 12 hours.
PROBLEM=sko42
RUN=sko42-rc-probe
ARMS="auto=infra/phase1/recipes/sko42_rc_auto.par both=infra/phase1/recipes/sko42_rc_both.par live=infra/phase1/recipes/sko42_probe2m.par"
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
