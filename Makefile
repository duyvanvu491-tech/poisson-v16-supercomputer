# ---------------------------------------------------------------------------
# Variant 16 -- Poisson equation, MPI + OpenMP (task 3)
#
#   make            build bin/poisson_seq and bin/poisson_hybrid
#   make seq        sequential reference solver (one core, no OpenMP)
#   make hybrid     MPI + OpenMP solver
#   make dbg        debug builds (-O0 -g, extra checks)
#   make bench      pure-compute OpenMP scaling benchmark (section 5.5 of the
#                   report: shows that the hardware itself scales)
#   make clean
#
# The hybrid binary is the only one that needs MPI; the sequential reference
# builds without it.  On Windows the MSYS2 gcc already sees the MS-MPI headers
# and libraries (ucrt64/include/mpi.h, ucrt64/lib/libmsmpi.dll.a), so gcc is
# called directly: the exported mpicc.exe wrapper picks its flags differently
# depending on the shell make spawns and then aborts the link with
#   "input file 'bin/poisson_hybrid.exe' is the same as output file".
# On Linux/cluster builds MPICC=mpicc is used (installed by the module).
# ---------------------------------------------------------------------------
SEQ_CC  ?= gcc
CFLAGS  ?= -O3 -Wall -Wextra -std=c11
DBGFLAGS = -O0 -g -std=c11 -Wall -Wextra
OMPFLAGS = -fopenmp
INCLUDES = -Iinclude
LIBS     = -lm

# Geometry, grid and the sequential PCG: shared by both programs.
COMMON_SRC = src/geometry.c src/grid.c src/operator.c src/cg.c src/io.c src/timing.c
# Decomposition, halo exchange and the parallel PCG.
MPI_SRC    = src/decompose.c src/hybrid_solver.c

# Source lists of the two programs.  Each program is compiled and linked in one
# step, on a single recipe line, so no shell has to join a continuation line.
SEQ_OBJS    = $(COMMON_SRC) src/main_seq.c
HYBRID_OBJS = $(COMMON_SRC) $(MPI_SRC) src/main_hybrid.c

# gcc/mpicc on Windows append .exe automatically, so the names must carry it;
# otherwise make never matches the artifact and recompiles on every invocation.
ifeq ($(OS),Windows_NT)
EXE     = .exe
MPICC   ?= $(SEQ_CC)
MPILIBS  = -lmsmpi
else
EXE     =
MPICC   ?= mpicc
MPILIBS  =
endif

SEQ_BIN    = bin/poisson_seq$(EXE)
HYBRID_BIN = bin/poisson_hybrid$(EXE)
SEQ_DBG    = bin/poisson_seq_dbg$(EXE)
HYBRID_DBG = bin/poisson_hybrid_dbg$(EXE)
OMP_BENCH  = bin/omp_scaling_bench$(EXE)

.PHONY: all clean seq hybrid dbg bench

all: seq hybrid

seq: $(SEQ_BIN)
hybrid: $(HYBRID_BIN)
dbg: $(SEQ_DBG) $(HYBRID_DBG)
bench: $(OMP_BENCH)

bin:
	mkdir -p bin

$(SEQ_BIN): $(SEQ_OBJS) | bin
	$(SEQ_CC) $(CFLAGS) $(INCLUDES) $(SEQ_OBJS) -o $@ $(LIBS)

$(HYBRID_BIN): $(HYBRID_OBJS) | bin
	$(MPICC) $(CFLAGS) $(OMPFLAGS) $(INCLUDES) $(HYBRID_OBJS) -o $@ $(MPILIBS) $(LIBS)

$(SEQ_DBG): $(SEQ_OBJS) | bin
	$(SEQ_CC) $(DBGFLAGS) $(INCLUDES) $(SEQ_OBJS) -o $@ $(LIBS)

$(HYBRID_DBG): $(HYBRID_OBJS) | bin
	$(MPICC) $(DBGFLAGS) $(OMPFLAGS) $(INCLUDES) $(HYBRID_OBJS) -o $@ $(MPILIBS) $(LIBS)

# Pure-compute OpenMP scaling micro-benchmark of section 5.5 of the report.
$(OMP_BENCH): scripts/omp_scaling_bench.c | bin
	$(SEQ_CC) $(CFLAGS) $(OMPFLAGS) scripts/omp_scaling_bench.c -o $@ $(LIBS)

clean:
	rm -rf bin
