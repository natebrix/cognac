# Invoke from the patched private copy of latest (never the repository's build):
#   make -C /home/user/work/coarsecuts/impl/latest -f /home/user/cognac/experiments/tai80b_ideas/coarsecuts/impl/rowcheck.mk rowcheck
include makefile
RC_DIR := /home/user/cognac/experiments/tai80b_ideas/coarsecuts/impl
RC_OBJS := $(OBJS) $(filter-out dnncut.o,$(DNN_CORE))
RC_EXE ?= /home/user/work/coarsecuts/impl/rowcheck
.PHONY: rowcheck
rowcheck: $(RC_OBJS)
	$(CPP) $(CFLAGS) $(INCLUDES) $(RC_DIR)/rowcheck.C $(RC_OBJS) -o $(RC_EXE) $(LDLIBS) $(DNN_LAPACK)
