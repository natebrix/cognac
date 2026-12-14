# Use a scratch copy of latest/, with FRESH and OUT absolute.
$(OUT)/fresh: $(OBJS) $(DNN_CORE) $(FRESH)/fresh.C
	$(CPP) $(CFLAGS) $(INCLUDES) -I$(FRESH)/../../../admm_loop/adaptive $^ -o $@ $(LDLIBS) $(DNN_LAPACK)
