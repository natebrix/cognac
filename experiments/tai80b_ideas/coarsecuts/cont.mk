# Invoke from a private copy of latest (never the repository's build):
#   make -C /home/user/work/coarsecuts/latest -f /home/user/cognac/experiments/tai80b_ideas/coarsecuts/cont.mk cont
include makefile
CONT_DIR := /home/user/cognac/experiments/tai80b_ideas/coarsecuts
CONT_OBJS := $(OBJS) $(filter-out dnncut.o,$(DNN_CORE))
CONT_EXE ?= /home/user/work/coarsecuts/cont
.PHONY: cont
cont: $(CONT_OBJS)
	$(CPP) $(CFLAGS) $(INCLUDES) $(CONT_DIR)/cont.C $(CONT_OBJS) -o $(CONT_EXE) $(LDLIBS) $(DNN_LAPACK)
