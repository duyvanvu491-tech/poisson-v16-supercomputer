@echo off
rem ---------------------------------------------------------------------------
rem Windows build without make: MSYS2 gcc + the MS-MPI import library.
rem This is the exact command of the 'hybrid' / 'seq' targets of the Makefile,
rem written out because make is not installed on every machine the report is
rem built on.
rem
rem   scripts\build_win.cmd            build both binaries into bin\
rem
rem The ucrt64 toolchain is added to PATH only when gcc is not already there.
rem ---------------------------------------------------------------------------
setlocal
where gcc >nul 2>nul || set "PATH=D:\DevTools\msys64\ucrt64\bin;%PATH%"

set CFLAGS=-O3 -Wall -Wextra -std=c11
set COMMON=src\geometry.c src\grid.c src\operator.c src\cg.c src\io.c src\timing.c

if not exist bin mkdir bin

echo [1/2] poisson_seq
gcc %CFLAGS% -Iinclude %COMMON% src\main_seq.c -o bin\poisson_seq.exe -lm
if errorlevel 1 goto :fail

echo [2/2] poisson_hybrid
gcc %CFLAGS% -fopenmp -Iinclude %COMMON% src\decompose.c src\hybrid_solver.c ^
    src\main_hybrid.c -o bin\poisson_hybrid.exe -lmsmpi -lm
if errorlevel 1 goto :fail

echo build OK
exit /b 0

:fail
echo build FAILED
exit /b 1
