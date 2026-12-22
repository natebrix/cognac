# make -C <copy of latest> -f <this file> swap_probe SRC=<dir of swap_probe.C> [OUT=../swap_probe]
# The copy needs ladd.patch (patch dnncut.C ladd.patch) for requests that pass LADD.
include makefile
OUT ?= ../swap_probe
swap_probe: $(OBJS) $(DNN_CORE) $(SRC)/swap_probe.C
	$(CPP) $(CFLAGS) $(INCLUDES) $(SRC)/swap_probe.C $(OBJS) $(DNN_CORE) -o $(OUT) $(LDLIBS) $(DNN_LAPACK)

# the driver of the interchange rows (cut.swap): the copy needs swaprows.patch
ROWS_OUT ?= ../rows_probe
rows_probe: $(OBJS) $(DNN_CORE) $(SRC)/rows_probe.C
	$(CPP) $(CFLAGS) $(INCLUDES) $(SRC)/rows_probe.C $(OBJS) $(DNN_CORE) -o $(ROWS_OUT) $(LDLIBS) $(DNN_LAPACK)
