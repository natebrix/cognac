# run tai60b-next-adaptive: written by infra/phase1/start.sh at 2026-12-15T16:26:12Z, commit 6baf0360, spec infra/phase1/specs/tai60b-next.spec
# tai60b, the best known 608215054 (QAPSOLN/tai60b.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/tai60b.dat
PARAMS=../infra/phase1/recipes/tai60b_adaptive.par
OPT=608215054
UB=608215055
GUIDE=''
EXTRA=''
ENV=''
COORD=--budget\ 600\ --target-unit-cpu\ 600\ --steal-after\ 60\ --checkpoint-every\ 120\ --ckpt-upload\ 300\ --trace
