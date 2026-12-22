# Three complete, guided solves. Relative to base each treatment enables
# 20,000 visits per child after CP. Only the precision differs between them.
# Compare total CPU, including unsuccessful checks, before comparing wall time.
# One 48-vCPU Spot worker per arm plus an on-demand coordinator per arm.
PROBLEM=sko42
RUN=sko42-rc-scale
ARMS="base=infra/phase1/recipes/sko42_s49_r12_hocp_sbd2.par fixed=infra/phase1/recipes/sko42_rc_fixed.par auto=infra/phase1/recipes/sko42_rc_auto.par"
GUIDE=QAPSOLN/sko42.sln
INCUMBENT=15814
WORKERS=1
WORKER_TYPE=c7a.12xlarge
WORKER_TYPES=c7a.12xlarge,m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=c7a.2xlarge
COORD_SLOTS=7
HOURS=24
