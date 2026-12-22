include makefile
group_probe: $(OBJS) $(DNN_CORE) ../group_probe.C
	$(CPP) $(CFLAGS) $(INCLUDES) ../group_probe.C $(OBJS) $(DNN_CORE) -o ../group_probe $(LDLIBS) $(DNN_LAPACK)
