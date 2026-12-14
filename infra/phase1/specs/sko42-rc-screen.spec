# First-pass comparison only. Keep automatic scale and 20k visits in both arms.
# Use total solver CPU including all failed child screens.
PROBLEM=sko42
RUN=sko42-rc-screen
ARMS="auto=infra/phase1/recipes/sko42_rc_auto.par both=infra/phase1/recipes/sko42_rc_both.par"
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
