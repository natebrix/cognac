# run tai60b-p36: written by infra/phase1/start.sh at 2026-12-14T23:52:58Z, commit a1ea50b9, spec infra/phase1/specs/tai60b-p36.spec
# tai60b, the best known 608215054 (QAPSOLN/tai60b.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/tai60b.dat
PARAMS=../infra/phase1/recipes/tai60b_p36.par
OPT=608215054
UB=608215055
GUIDE=''
EXTRA=''
ENV=''
COORD=--budget\ 600\ --target-unit-cpu\ 600\ --steal-after\ 60\ --checkpoint-every\ 120\ --ckpt-upload\ 300\ --trace
