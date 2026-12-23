# run tai80b-hyper-frontier: written by infra/phase1/start.sh at 2026-12-23T05:49:29Z, commit dcdd7277, spec infra/phase1/specs/tai80b-hyper-frontier.spec
# tai80b, the best known 818415043 (QAPSOLN/tai80b.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
INSTANCE=qaplib/tai80b.dat
PARAMS=../infra/phase1/recipes/tai80b_hyper.par
OPT=818415043
UB=818415044
GUIDE=''
EXTRA=''
ENV=''
COORD=--budget\ 600\ --target-unit-cpu\ 600\ --large-depth\ 1\ --steal-after\ 60\ --checkpoint-every\ 120\ --ckpt-upload\ 300\ --trace
