# run sko42-rc-scale-fixed: written by infra/phase1/start.sh at 2026-12-13T18:21:11Z, commit d3acbce3, spec infra/phase1/specs/sko42-rc-scale.spec
# sko42, the best known 15812 (QAPSOLN/sko42.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/sko42t.dat
PARAMS=../infra/phase1/recipes/sko42_rc_fixed.par
OPT=15812
UB=15814
GUIDE=QAPSOLN/sko42.sln
EXTRA=-s\ SYM/sko42t.sym
ENV=''
COORD=--budget\ 1200\ --target-unit-cpu\ 1200\ --steal-after\ 300\ --checkpoint-every\ 60\ --ckpt-upload\ 300\ --trace
