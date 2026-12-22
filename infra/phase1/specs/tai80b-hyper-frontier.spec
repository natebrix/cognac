# tai80b-frontier again with count rows (cut.hyper = 10000:6:1000), everything else as on Dec 19:
# the root, its 80 children first, then below them until the deadline. One traced solve.
# On record without count rows: root 801,960,631, 70 of 80 children branch into 5,457.
# The count-row root on the Mac (pilot recipe, Dec 22): 806,638,649, about 2.8 CPU h.
# The deadline includes the serial root. Keep the ledger: tai80b-hyper-depth2 samples from it.
PROBLEM=tai80b
RUN=tai80b-hyper-frontier
PARAMS=infra/phase1/recipes/tai80b_hyper.par
INCUMBENT=818415044
GUIDE=none
UNITS="--budget 600 --target-unit-cpu 600 --large-depth 1 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
VISIBILITY=private
WORKERS=4
WORKER_TYPE=r7a.12xlarge
WORKER_TYPES=r7a.12xlarge
WORKER_SLOTS=24
MARKET=spot
COORD_TYPE=r7a.2xlarge
COORD_SLOTS=2
HOURS=14
DISK=100
