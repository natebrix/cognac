# run tai80b-hyper-tail: written by infra/phase1/start.sh at 2026-12-24T15:19:54Z, commit 74fb3554, spec infra/phase1/specs/tai80b-hyper-tail.spec
# tai80b, the best known 818415043 (QAPSOLN/tai80b.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/tai80b.dat
PARAMS=../infra/phase1/recipes/tai80b_hyper.par
OPT=818415043
UB=818415044
GUIDE=''
EXTRA=''
ENV=''
COORD=--budget\ 600\ --target-unit-cpu\ 1\ --large-depth\ 2\ --steal-after\ 60\ --checkpoint-every\ 120\ --ckpt-upload\ 300\ --trace
