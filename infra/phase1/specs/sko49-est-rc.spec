# Fresh private estimate. Keep the solve paused after the dives for possible resumption.
# Design, resource assumptions and collection in experiments/estimates/sko49/refresh.md.
PROBLEM=sko49
RUN=sko49-est-rc
PARAMS=infra/phase1/recipes/sko49_rc_both.par
DATA=qaplib/sko49t.dat
FLAGS="-s SYM/sko49t.sym"
INCUMBENT=23388
GUIDE=QAPSOLN/sko49.sln
VISIBILITY=private
# Prioritize units still holding depth 2 work before the time-based pause.
UNITS="--budget 1200 --target-unit-cpu 1200 --steal-after 300 --checkpoint-every 60 --ckpt-upload 300 --large-depth 2 --trace"
# Same survivor weights as sko49-est-261204. Retain every shallow start and
# increase the depth-4 inclusion probability to 1/4. No automatic full solve.
ESTIMATE=12:900:a0.03
ESTIMATE_ENV="QAP_EST_MIN_DIVES=2 QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.25,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03"
ESTIMATE_DECIDE=off
WORKERS=6
WORKER_TYPE=c7a.12xlarge
WORKER_TYPES=c7a.12xlarge,m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=c7a.2xlarge
COORD_SLOTS=7
HOURS=60
