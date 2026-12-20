# make -C <a copy of latest> -f <this file> SRC=<this directory> OUT=<path of the binary>
include makefile
mnode: $(OBJS) $(DNN_CORE) $(SRC)/mnode.C
	$(CPP) $(CFLAGS) $(INCLUDES) $(SRC)/mnode.C $(OBJS) $(DNN_CORE) -o $(OUT) $(LDLIBS) $(DNN_LAPACK)
