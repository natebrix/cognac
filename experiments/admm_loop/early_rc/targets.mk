# Use alongside latest/makefile to link the unmodified solver objects.
STUDY = ../experiments/admm_loop
$(OUT)/save: $(OBJS) $(DNN_CORE) $(STUDY)/adaptive/save.C $(STUDY)/adaptive/nodes.h
	$(CPP) $(CFLAGS) $(INCLUDES) $(filter %.o %.C,$^) -o $@ $(LDLIBS) $(DNN_LAPACK)
$(OUT)/probe: $(OBJS) $(DNN_CORE) $(STUDY)/early_rc/probe.C $(STUDY)/adaptive/nodes.h
	$(CPP) $(CFLAGS) $(INCLUDES) -I$(STUDY)/adaptive $(filter %.o %.C,$^) -o $@ $(LDLIBS) $(DNN_LAPACK)
