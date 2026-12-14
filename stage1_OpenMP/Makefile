CC      ?= gcc
CFLAGS  ?= -O3 -Wall -Wextra -std=c11
DBGFLAGS = -O0 -g -std=c11
OMPFLAGS = -fopenmp
INCLUDES = -Iinclude

COMMON_SRC = src/geometry.c src/grid.c src/operator.c src/cg.c src/io.c src/timing.c

# gcc on Windows appends .exe automatically, so the target names must carry it;
# otherwise make never matches the artifact and recompiles on every invocation.
ifeq ($(OS),Windows_NT)
EXE = .exe
else
EXE =
endif

SEQ_BIN = bin/poisson_seq$(EXE)
OMP_BIN = bin/poisson_omp$(EXE)
SEQ_DBG = bin/poisson_seq_dbg$(EXE)
OMP_DBG = bin/poisson_omp_dbg$(EXE)

.PHONY: all clean seq omp dbg

all: seq omp

seq: $(SEQ_BIN)
omp: $(OMP_BIN)
dbg: $(SEQ_DBG) $(OMP_DBG)

bin:
	mkdir -p bin

$(SEQ_BIN): $(COMMON_SRC) src/main_seq.c | bin
	$(CC) $(CFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_seq.c -o $@ -lm

$(OMP_BIN): $(COMMON_SRC) src/main_omp.c | bin
	$(CC) $(CFLAGS) $(OMPFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_omp.c -o $@ -lm

$(SEQ_DBG): $(COMMON_SRC) src/main_seq.c | bin
	$(CC) $(DBGFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_seq.c -o $@ -lm

$(OMP_DBG): $(COMMON_SRC) src/main_omp.c | bin
	$(CC) $(DBGFLAGS) $(OMPFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_omp.c -o $@ -lm

clean:
	rm -rf bin
