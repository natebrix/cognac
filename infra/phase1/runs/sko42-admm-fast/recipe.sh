# run sko42-admm-fast: written by infra/phase1/start.sh at 2026-12-22T05:56:32Z, commit cf9030b2, spec infra/phase1/specs/sko42-admm.spec
# sko42, the best known 15812 (QAPSOLN/sko42.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/sko42t.dat
PARAMS=../infra/phase1/recipes/sko42_admm.par
OPT=15812
UB=15814
GUIDE=QAPSOLN/sko42.sln
EXTRA=-s\ SYM/sko42t.sym
ENV=''
COORD=--budget\ 1200\ --target-unit-cpu\ 1200\ --steal-after\ 300\ --checkpoint-every\ 60\ --ckpt-upload\ 300\ --trace
