# ---------------------------------------------------------------------------
# Variant 16 -- Poisson equation, task 4: MPI + CUDA
#
#   make                   build poisson_seq, poisson_hybrid, poisson_cuda
#   make seq               sequential reference
#   make hybrid            MPI + OpenMP (task 3)
#   make cuda              MPI + CUDA
#   make clean
#
# The CUDA build uses exactly the variables required by the assignment:
#   ARCH=sm_<N>     GPU architecture (default sm_60 for Tesla P100)
#   HOST_COMP=mpicc host compiler wrapper used by nvcc
# ---------------------------------------------------------------------------
SEQ_CC   ?= gcc
CFLAGS   ?= -O3 -Wall -Wextra -std=c11
OMPFLAGS  = -fopenmp
INCLUDES  = -Iinclude
LIBS      = -lm

ARCH      ?= sm_60
HOST_COMP ?= mpicc
NVCC      ?= nvcc
NVFLAGS   = -O3 -std=c++14 -arch=$(ARCH) -ccbin $(HOST_COMP) $(INCLUDES)
CUDA_LIB  ?= $(dir $(shell command -v $(NVCC)))../lib64

COMMON_SRC = src/geometry.c src/grid.c src/operator.c src/cg.c src/io.c src/timing.c
MPI_SRC    = src/decompose.c src/hybrid_solver.c
SEQ_SRC    = $(COMMON_SRC) src/main_seq.c
HYBRID_SRC = $(COMMON_SRC) $(MPI_SRC) src/main_hybrid.c
CUDA_C_SRC = $(COMMON_SRC) $(MPI_SRC)
CUDA_CU_SRC = src/main_cuda.cu src/cuda_solver.cu

ifeq ($(OS),Windows_NT)
EXE     = .exe
MPICC   ?= $(SEQ_CC)
MPILIBS  = -lmsmpi
else
EXE      =
MPICC   ?= mpicc
MPILIBS  =
endif

CUDA_C_OBJS  = $(patsubst src/%.c,build/cuda/%.o,$(CUDA_C_SRC))
CUDA_CU_OBJS = $(patsubst src/%.cu,build/cuda/%.o,$(CUDA_CU_SRC))
CUDA_OBJS    = $(CUDA_C_OBJS) $(CUDA_CU_OBJS)

SEQ_BIN    = bin/poisson_seq$(EXE)
HYBRID_BIN = bin/poisson_hybrid$(EXE)
CUDA_BIN   = bin/poisson_cuda$(EXE)

.PHONY: all clean seq hybrid cuda

all: seq hybrid cuda

seq: $(SEQ_BIN)
hybrid: $(HYBRID_BIN)
cuda: $(CUDA_BIN)

bin:
	mkdir -p bin

$(SEQ_BIN): $(SEQ_SRC) | bin
	$(SEQ_CC) $(CFLAGS) $(INCLUDES) $(SEQ_SRC) -o $@ $(LIBS)

$(HYBRID_BIN): $(HYBRID_SRC) | bin
	$(MPICC) $(CFLAGS) $(OMPFLAGS) $(INCLUDES) $(HYBRID_SRC) -o $@ $(MPILIBS) $(LIBS)

build/cuda:
	mkdir -p build/cuda

build/cuda/%.o: src/%.c | build/cuda
	$(HOST_COMP) $(CFLAGS) $(INCLUDES) -c $< -o $@

build/cuda/%.o: src/%.cu | build/cuda
	$(NVCC) $(NVFLAGS) -c $< -o $@

$(CUDA_BIN): $(CUDA_OBJS) | bin
	$(HOST_COMP) $(CFLAGS) -o $@ $(CUDA_OBJS) -L$(CUDA_LIB) -lcudart $(MPILIBS) $(LIBS)

clean:
	rm -rf bin build
