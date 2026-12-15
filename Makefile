CC      ?= gcc
CFLAGS  ?= -O3 -Wall -Wextra -std=c11
DBGFLAGS = -O0 -g -std=c11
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
SEQ_DBG = bin/poisson_seq_dbg$(EXE)

.PHONY: all clean seq dbg

all: seq

seq: $(SEQ_BIN)
dbg: $(SEQ_DBG)

bin:
	mkdir -p bin

$(SEQ_BIN): $(COMMON_SRC) src/main_seq.c | bin
	$(CC) $(CFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_seq.c -o $@ -lm

$(SEQ_DBG): $(COMMON_SRC) src/main_seq.c | bin
	$(CC) $(DBGFLAGS) $(INCLUDES) $(COMMON_SRC) src/main_seq.c -o $@ -lm

clean:
	rm -rf bin
