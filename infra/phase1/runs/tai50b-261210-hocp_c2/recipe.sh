# run tai50b-261210-hocp_c2: written by infra/phase1/start.sh at 2026-12-11T01:54:12Z, commit ce705524, spec infra/phase1/specs/tai50b-modern.spec
# tai50b, the best known 458821517 (QAPSOLN/tai50b.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/tai50b.dat
PARAMS=../infra/phase1/recipes/tai50b_hocp_c2.par
OPT=458821517
UB=458821518
GUIDE=QAPSOLN/tai50b.sln
EXTRA=''
ENV=''
COORD=--budget\ 600\ --target-unit-cpu\ 600\ --steal-after\ 60\ --checkpoint-every\ 120\ --ckpt-upload\ 300\ --trace
