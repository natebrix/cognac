# Paired full solves on one build. Keep the guide, incumbent, RC and branching fixed.
# Require two complete checked trees at 15812. Report process CPU and depth profile.
# Advance if fast uses <= 85% of base CPU. The wall limit is per arm.
PROBLEM=sko42
RUN=sko42-admm
ARMS="base=infra/phase1/recipes/sko42_rc_both.par fast=infra/phase1/recipes/sko42_admm.par"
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
