# Pass COMPARE=<absolute path to this directory> and OUT=<absolute output directory>.
$(OUT)/scalecheck: $(OBJS) $(DNN_CORE) $(COMPARE)/scalecheck.C
	$(CPP) $(CFLAGS) $(INCLUDES) -I../experiments/admm_loop/adaptive $^ -o $@ $(LDLIBS) $(DNN_LAPACK)
