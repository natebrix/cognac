# Invoke from latest after the usual build. This driver includes dnncut.C so
# it can add one experimental row without changing the public cut pool.
include makefile
FLOW_DIR := ../experiments/triangle_slack/regional_flow
FLOW_OBJS := $(OBJS) $(filter-out dnncut.o,$(DNN_CORE))
FLOW_EXE ?= /tmp/cognac-flow
.PHONY: flow
flow: $(FLOW_OBJS)
	$(CPP) $(CFLAGS) $(INCLUDES) $(FLOW_DIR)/pilot.C $(FLOW_OBJS) -o $(FLOW_EXE) $(LDLIBS) $(DNN_LAPACK)
