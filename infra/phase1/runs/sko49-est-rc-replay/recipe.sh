# run sko49-est-rc-replay: written by infra/phase1/start.sh at 2026-12-17T17:46:41Z, commit 4368fa25, spec infra/phase1/specs/sko49-est-rc-replay.spec
# sko49, the best known 23386 (QAPSOLN/sko49.sln). INSTANCE is relative to the repository,
# PARAMS and EXTRA's paths to latest/, as in recipes/*.sh
# a dives run of sko49-est-rc (QAP_FROM, QAP_DIVES): node.sh makes it with qapctl dives; this recipe is not used
INSTANCE=qaplib/sko49t.dat
PARAMS=../infra/phase1/recipes/sko49_d2r10_sb_r12_hocp_sbd2.par
OPT=23386
UB=''
GUIDE=''
EXTRA=-s\ SYM/sko49t.sym
ENV=''
COORD=--budget\ 1200\ --target-unit-cpu\ 1200\ --steal-after\ 300\ --checkpoint-every\ 60\ --ckpt-upload\ 300\ --trace
