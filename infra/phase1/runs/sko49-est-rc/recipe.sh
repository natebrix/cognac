# run sko49-est-rc: written by infra/phase1/start.sh at 2026-12-15T23:25:34Z, commit 335c554e, spec infra/phase1/specs/sko49-est-rc.spec
# sko49, the best known 23386 (QAPSOLN/sko49.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/sko49t.dat
PARAMS=../infra/phase1/recipes/sko49_rc_both.par
OPT=23386
UB=23388
GUIDE=QAPSOLN/sko49.sln
EXTRA=-s\ SYM/sko49t.sym
ENV=''
COORD=--budget\ 1200\ --target-unit-cpu\ 1200\ --steal-after\ 300\ --checkpoint-every\ 60\ --ckpt-upload\ 300\ --large-depth\ 2\ --trace
