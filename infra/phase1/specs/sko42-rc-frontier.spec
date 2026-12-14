# Paired full-tree check of shortfall-gated Mode 2 child screening + selective 500k retry
# against sko42-rc-scale-auto before launching sko49_rc_frontier.par on sko49.
PROBLEM=sko42
RUN=sko42-rc-frontier
ARMS="auto=infra/phase1/recipes/sko42_rc_auto.par frontier=infra/phase1/recipes/sko42_rc_frontier.par"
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
