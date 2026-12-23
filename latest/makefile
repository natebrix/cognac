CPP = g++
BNB = bnbdrv

#CF = -pg -O4
#CF = -g -O4
# -march=native lets the compiler use this CPU's instruction set (~2%).
# -ffp-contract=off keeps it from fusing multiply-adds, so the arithmetic, and
# therefore node counts, stay identical across machines (see RUNNING.md).
CF = -O3 -march=native -ffp-contract=off

# -MMD -MP: each .o gets a .d file listing the headers it includes, so make
# rebuilds it when one changes (a stale object after a header change crashes)
# -Wno-register: some loops still declare `register` variables, which C++17
# dropped; g++ only warns, clang++ (make CPP=clang++) stops without this.
# It changes no generated code.
# -std=gnu++17: the code uses C++17 (if-statement initializers, settings.C);
# older g++ defaults to gnu++14 and clang++ warns at every use without this.
CFLAGS = $(CF) -std=gnu++17 -Wno-register -MMD -MP

# The DNN bound (dnn.C; bnbdrv -x) needs LAPACK, found as described at
# the dnntest target below. Build without it: make DNN=0.
DNN ?= 1
DNN_CORE = geo.o dnn.o dnncut.o amx_gemm.o rcbound.o
ifeq ($(DNN),1)
CFLAGS += -DHAVE_DNN
DNN_OBJ = $(DNN_CORE)
DNN_LIBS = $(DNN_LAPACK)
endif

INCLUDES = -I.
 
LDLIBS = -lm

OBJS = qpbnd.o qpbnd2.o dlap.o qap.o assign.o link1.o \
       solution.o branch.o bnb.o util.o linalg.o fw.o estimate.o mat.o \
       stats.o state.o symeig.o settings.o params.o

all:    bnb

clean:
	rm -f *.o *.d .build-cxx .build-cc .build-lapack *~ a.out dnntest dnncontinuation lapack_failure mixed_projection rcbound_test rcbound_packed_test

.C.o:	
	$(CPP) $(CFLAGS) $(INCLUDES) -c $<

bnb:	$(OBJS) $(DNN_OBJ) driver.o
	$(CPP) $(CFLAGS) $(OBJS) $(DNN_OBJ) driver.o -o $(BNB) $(LDLIBS) $(DNN_LIBS)


# ---- DNN bound (dnn.C, dnn.h) and its test driver: make dnntest ----
# dnn.C needs LAPACK/BLAS. On macOS Apple's Accelerate framework is used
# (on an M2 Pro, 1.3x faster per ADMM iteration than OpenBLAS). The solver
# cannot limit Accelerate's threads itself, so export
# VECLIB_MAXIMUM_THREADS=1 when running several solver processes
# (bench/parallel.py does this for its workers). Elsewhere, if the
# scipy-openblas32 wheel is installed (pip install scipy-openblas32), its
# OpenBLAS is used: 32-bit integers, symbols prefixed scipy_, about 7x
# faster than the reference LAPACK. Otherwise the system liblapack.so.3 /
# libblas.so.3 are linked. Override both with e.g.
#   make dnntest DNN_LAPACK="-lopenblas" DNN_LAPACK_DEFS="-DDNN_OPENBLAS"
PYTHON ?= python3
UNAME_S := $(shell uname -s)
OPENBLAS32_DIR = $(shell $(PYTHON) -c "import scipy_openblas32 as o; print(o.get_lib_dir())" 2>/dev/null)
ifeq ($(UNAME_S),Darwin)
DNN_LAPACK = -framework Accelerate
DNN_LAPACK_DEFS = -DDNN_ACCELERATE
else
DNN_LAPACK = $(if $(OPENBLAS32_DIR),-L$(OPENBLAS32_DIR) -lscipy_openblas -Wl$(comma)-rpath$(comma)$(OPENBLAS32_DIR),-l:liblapack.so.3 -l:libblas.so.3)
DNN_LAPACK_DEFS = $(if $(OPENBLAS32_DIR),-DDNN_BLAS_PREFIX=scipy_ -DDNN_OPENBLAS,)
endif
comma := ,

# The eigensolver reuses inactive double workspace for single precision.
dnn.o: dnn.C dnn.h makefile
	$(CPP) $(CFLAGS) -fno-strict-aliasing $(DNN_LAPACK_DEFS) $(INCLUDES) -c dnn.C

# amx_gemm.c: the fused split-bf16 W*Y kernel for Intel AMX (dnn.C, DNN_AMX=1).
# Plain C, compiled with the AMX and AVX-512 BF16 flags on x86-64 so the kernel
# is present in every Linux build and chosen at run time only when the CPU has
# AMX; on other architectures the file compiles to stubs.
CC ?= gcc
AMX_FLAGS = $(if $(filter x86_64,$(shell uname -m)),-mamx-tile -mamx-bf16 -mavx512f -mavx512bw -mavx512bf16 -mavx512vl,)
amx_gemm.o: amx_gemm.c amx_gemm.h
	$(CC) -O3 -march=native $(AMX_FLAGS) -MMD -MP -c amx_gemm.c

dnncut.o: dnncut.C dnncut.h dnn.h
	$(CPP) $(CFLAGS) $(INCLUDES) -c dnncut.C

dnntest.o: dnntest.C dnn.h
	$(CPP) $(CFLAGS) $(INCLUDES) -c dnntest.C

dnntest: $(OBJS) $(DNN_CORE) dnntest.o
	$(CPP) $(CFLAGS) $(OBJS) $(DNN_CORE) dnntest.o -o dnntest $(LDLIBS) $(DNN_LAPACK)

# The .d files track headers, but changes to HAVE_DNN and the LAPACK
# symbol prefix also affect existing objects. Keep their names unchanged
# for experiments that link them. Touch a stamp only when its value changes.
.PHONY: FORCE
.build-cxx: config = $(CPP) $(CFLAGS) $(INCLUDES)
.build-cc: config = $(CC) $(AMX_FLAGS)
.build-lapack: config = $(DNN_LAPACK_DEFS) $(DNN_LAPACK)
.build-cxx .build-cc .build-lapack: FORCE
	@value='$(subst ','"'"',$(config))'; \
	test -f $@ && test "$$(cat $@)" = "$$value" || printf '%s\n' "$$value" > $@

$(OBJS) driver.o dnntest.o $(filter-out amx_gemm.o,$(DNN_CORE)): .build-cxx
amx_gemm.o: .build-cc
dnn.o: .build-lapack

-include $(wildcard *.d)

# Match the BLAS symbol prefix to intercept the refinement in this test only.
lapack_failure: $(OBJS) $(DNN_CORE) ../tests/lapack_failure.C
	$(CPP) $(CFLAGS) $(DNN_LAPACK_DEFS) $(INCLUDES) ../tests/lapack_failure.C $(OBJS) $(DNN_CORE) -o $@ $(LDLIBS) $(DNN_LAPACK)

# Same-node continuation identity, rescaling, and exact-bound checks.
dnncontinuation: $(OBJS) $(DNN_CORE) ../tests/dnn_continuation.C
	$(CPP) $(CFLAGS) $(INCLUDES) ../tests/dnn_continuation.C $(OBJS) $(DNN_CORE) -o dnncontinuation $(LDLIBS) $(DNN_LAPACK)

# Two-level reduced costs, independently of the DNN solver and BLAS.
rcbound_test: rcbound.o dnn.h ../tests/rcbound_test.C
	$(CPP) $(CFLAGS) $(INCLUDES) ../tests/rcbound_test.C rcbound.o -o $@ $(LDLIBS)

rcbound_packed_test: rcbound.o ../tests/rcbound_packed_test.C
	$(CPP) $(CFLAGS) $(INCLUDES) ../tests/rcbound_packed_test.C rcbound.o -o $@ $(LDLIBS)

# The dense oracle includes dnncut.C so its internal projector stays private.
mixed_projection: $(OBJS) $(filter-out dnncut.o,$(DNN_CORE)) ../tests/mixed_projection.C dnncut.C
	$(CPP) $(CFLAGS) $(INCLUDES) ../tests/mixed_projection.C $(OBJS) $(filter-out dnncut.o,$(DNN_CORE)) -o $@ $(LDLIBS) $(DNN_LAPACK)
