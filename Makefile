# Build the solver and run the checks. See RUNNING.md and CONTRIBUTING.md.
#
#   make               build latest/bnbdrv
#   make test          brute-force, resume and parallel tests, the settings table, params files, the regression check, the estimator, strong branching
#   make bruteforce    solver vs full enumeration on small random instances (~10 s)
#   make regression    quick suite vs bench/reference/ (~15 s)
#   make params        params files (version 2): the reader's errors, the hash, every tracked file against the translator's model (~15 s)
#   make resume        stop/resume a run in slices; totals must not change (~10 s)
#   make parallel      bench/parallel.py matches the serial solver (~20 s)
#   make sb            DNN strong branching (sb.*): statistics, trace, progress file, parallel totals (~80 s)
#   make dnntest       latest/dnntest, the DNN bound's driver (needs LAPACK, see latest/makefile)
#   make dnncheck      validate the DNN bound (tests/dnn_test.py, ~2 min)
#   make rows         count, interchange and mixed-cluster cuts against dense projection and enumeration
#   make transform    extended cut tests, a tai25b solve and a Linux tai40b peak memory check
#   make rcboundcheck   two-level reduced costs and end-to-end CP pruning vs enumeration
#   make continuationcheck  same-node DNN continuation and exact-bound checks
#   make nodetrace     the node trace (QAP_NODE_TRACE) against the statistics, parallel.py and the coordinator (~1 min)
#   make paramsv1run   a coordinator run made under git tag params-v1, converted by qapctl params-v2 and finished
#                      here (~4 min; and builds that tag in a worktree unless V1=DIR names a built checkout;
#                      AWS=1 PYTHON=VENV/bin/python: on the AWS backend against moto)
#   make phase1check   offline launch, collection and publication tests
#   make buildcheck    switch DNN on and off in an isolated build
#   make clean

PYTHON ?= python3

.PHONY: all solver test bruteforce resume parallel coord guide node-restart monitor settings-doc params regression estimate sb rule10 clean dnntest dnncheck rcboundcheck shipcheck nodetrace paramsv1run

all: solver

solver:
	$(MAKE) -C latest

test: bruteforce resume parallel coord guide node-restart monitor settings-doc params regression estimate sb rule10 rcboundcheck rows phase1check

.PHONY: phase1check buildcheck
phase1check:
	$(PYTHON) tests/phase1_start_test.py
	$(PYTHON) tests/phase1_collect_test.py
	$(PYTHON) tests/phase1_finish_test.py

# A separate target because it builds the solver in both configurations.
buildcheck:
	$(PYTHON) tests/build_modes_test.py

bruteforce: solver
	$(PYTHON) tests/brute_force.py

resume: solver
	$(PYTHON) tests/resume_test.py

parallel: solver
	$(PYTHON) tests/parallel_test.py

# the coordinator (coord/): totals equal serial under worker kills, a
# coordinator restart and a drain; the AWS scenario runs when boto3 and moto
# are importable (else it is skipped)
coord: solver
	$(PYTHON) tests/coord_init_test.py
	$(PYTHON) tests/coord_test.py
	$(PYTHON) tests/level_sample_test.py
	$(PYTHON) tests/dives_replay_test.py
	$(PYTHON) tests/row_sample_test.py
	$(PYTHON) tests/tail_sample_test.py

# guided search order (coord/guide.py, QAP_GUIDE_FILE, prio lane)
guide: solver
	$(PYTHON) tests/guide_test.py

# infra/phase1/node.sh's coordinator restarts and its watchdog, against a stand-in coordinator
node-restart:
	bash tests/node_restart_test.sh

# the run monitor (infra/monitor/): its tripwires, on made-up statuses; the Lambda handler on moto when importable
monitor:
	$(PYTHON) tests/monitor_test.py

# RUNNING.md's settings table is the solver's (tests/settings_doc.py --update rewrites it)
settings-doc: solver
	$(PYTHON) tests/settings_doc.py

# params files, version 2 (latest/params.C, tools/params_v1_to_v2.py; docs/params_v2_design.md)
params: solver
	$(PYTHON) tests/params_test.py

regression: solver
	$(PYTHON) bench/bench.py check

# the tree-size estimator (bnbdrv -e): both child weightings within 15% of nug15's count
estimate: solver
	$(PYTHON) tests/estimate_test.py

# DNN strong branching (sb.*, latest/bnb.C)
sb: solver
	$(PYTHON) tests/sb_test.py
# the count rows and the interchange rows of the cut phase (cut.hyper, cut.swap), about 2 minutes
rows: solver
	$(MAKE) -C latest mixed_projection
	./latest/mixed_projection
	$(PYTHON) tests/rows_test.py
	$(PYTHON) tests/mixed_cuts_test.py

.PHONY: rows transform
transform: solver
	$(PYTHON) tests/tai80b_transform_test.py

dnntest:
	$(MAKE) -C latest dnntest

rule10: solver
	$(PYTHON) tests/rule10_test.py

dnncheck: dnntest
	$(PYTHON) tests/dnn_test.py

# a run from before params version 2 (coord/params_v1.py): made at git tag params-v1, converted, finished here
paramsv1run: solver
	$(PYTHON) tests/params_v1_run_test.py $(if $(V1),--v1 $(V1)) $(if $(AWS),--aws --python $(PYTHON))

# the parent's DNN state through a stop and resume (state v6, QAP_DNN_SHIP), about 4 minutes
shipcheck: solver
	$(PYTHON) tests/ship_test.py

# the node trace (QAP_NODE_TRACE, latest/bnb.C): a line per node, matching the
# statistics, and each node once across bench/parallel.py's and the coordinator's processes
nodetrace: solver
	$(PYTHON) tests/node_trace_test.py

clean:
	$(MAKE) -C latest clean
	rm -f latest/bnbdrv

# Simulate a failed eigensolver call without changing the production solver.
.PHONY: lapackcheck
lapackcheck:
	$(MAKE) -C latest lapack_failure
	./latest/lapack_failure

.PHONY: continuationcheck
continuationcheck:
	$(MAKE) -C latest dnncontinuation
	./latest/dnncontinuation

rcboundcheck: solver
	$(PYTHON) tests/geo_test.py
	$(MAKE) -C latest rcbound_test rcbound_packed_test
	./latest/rcbound_test
	./latest/rcbound_packed_test
	$(PYTHON) tests/rcbound_integration.py
