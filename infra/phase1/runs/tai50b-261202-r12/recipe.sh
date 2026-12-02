# run tai50b-261202-r12: written by infra/phase1/start.sh at 2026-12-02T00:47:18Z, commit b2b4c85a, spec infra/phase1/specs/tai50b-ab.spec
# tai50b, the best known 458821517 (QAPSOLN/tai50b.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/tai50b.dat
PARAMS=../infra/phase1/recipes/tai50b_r12.par
OPT=458821517
UB=458821518
EXTRA=''
ENV=''
COORD=--budget\ 600\ --target-unit-cpu\ 600\ --steal-after\ 60\ --checkpoint-every\ 120\ --ckpt-upload\ 300\ --trace
