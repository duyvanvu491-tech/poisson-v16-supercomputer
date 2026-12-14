CC      ?= gcc
MPICC   ?= mpicc
CFLAGS  ?= -O3 -Wall -Wextra -std=c11
DBGFLAGS = -O0 -g -std=c11
INCLUDES = -Iinclude

COMMON_SRC = src/geometry.c src/grid.c src/operator.c src/cg.c \
             src/io.c src/timing.c
MPI_SRC    = src/decompose.c src/mpi_solver.c

# gcc/mpicc on Windows append .exe automatically, so the target names must
# carry it; otherwise make never matches the artifact and rebuilds every time.
ifeq ($(OS),Windows_NT)
EXE = .exe
else
EXE =
endif

SEQ_BIN = bin/poisson_seq$(EXE)
MPI_BIN = bin/poisson_mpi$(EXE)
MPI_DBG = bin/poisson_mpi_dbg$(EXE)

.PHONY: all clean seq mpi dbg

all: seq mpi

seq: $(SEQ_BIN)
mpi: $(MPI_BIN)
dbg: $(MPI_DBG)

bin:
	mkdir -p bin

$(SEQ_BIN): $(COMMON_SRC) src/main_seq.c | bin
	$(CC) $(CFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_seq.c -o $@ -lm

$(MPI_BIN): $(COMMON_SRC) $(MPI_SRC) src/main_mpi.c | bin
	$(MPICC) $(CFLAGS) $(INCLUDES) $(COMMON_SRC) $(MPI_SRC) src/main_mpi.c -o $@ -lm

$(MPI_DBG): $(COMMON_SRC) $(MPI_SRC) src/main_mpi.c | bin
	$(MPICC) $(DBGFLAGS) $(INCLUDES) $(COMMON_SRC) $(MPI_SRC) src/main_mpi.c -o $@ -lm

clean:
	rm -rf bin
