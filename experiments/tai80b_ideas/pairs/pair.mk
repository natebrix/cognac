# In a private copy of latest/ with entry.patch applied:
#   make -C COPY/latest -f PATH/pair.mk P=PATH pair_probe      (writes COPY/pair_probe)
include makefile
pair_probe: $(OBJS) $(DNN_CORE) $(P)/pair_probe.C
	$(CPP) $(CFLAGS) $(INCLUDES) -I. $(P)/pair_probe.C $(OBJS) $(DNN_CORE) -o ../pair_probe $(LDLIBS) $(DNN_LAPACK)
