CPP = g++
CF = -O3 -march=native -ffp-contract=off
CFLAGS = $(CF) -std=gnu++17 -Wno-register -DHAVE_DNN
LATEST = ../../../latest
INCLUDES = -I$(LATEST)

OBJS = $(LATEST)/qpbnd.o $(LATEST)/qpbnd2.o $(LATEST)/dlap.o $(LATEST)/qap.o \
       $(LATEST)/assign.o $(LATEST)/link1.o $(LATEST)/solution.o $(LATEST)/branch.o \
       $(LATEST)/bnb.o $(LATEST)/util.o $(LATEST)/linalg.o $(LATEST)/fw.o \
       $(LATEST)/estimate.o $(LATEST)/mat.o $(LATEST)/stats.o $(LATEST)/state.o \
       $(LATEST)/symeig.o $(LATEST)/settings.o $(LATEST)/params.o \
       $(LATEST)/geo.o $(LATEST)/dnn.o $(LATEST)/dnncut.o $(LATEST)/amx_gemm.o \
       $(LATEST)/rcbound.o

LDLIBS = -lm -l:liblapack.so.3 -l:libblas.so.3

all: cross_cuts_exp

cross_cuts_exp: cross_cuts_exp.C
	$(CPP) $(CFLAGS) $(INCLUDES) cross_cuts_exp.C $(OBJS) -o cross_cuts_exp $(LDLIBS)

clean:
	rm -f cross_cuts_exp
