# run sko49-est-261204: written by infra/phase1/start.sh at 2026-12-04T05:01:19Z, commit 0e601d42, spec infra/phase1/specs/sko49-est.spec
# sko49, the best known 23386 (QAPSOLN/sko49.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/sko49t.dat
PARAMS=../infra/phase1/recipes/sko49_d2r10_sb.par
OPT=23386
UB=23388
EXTRA=-s\ SYM/sko49t.sym
ENV=''
COORD=--budget\ 1200\ --target-unit-cpu\ 1200\ --steal-after\ 300\ --checkpoint-every\ 60\ --ckpt-upload\ 300\ --trace
