# scripts/demo_local.ps1 -- local (Windows) demo: sequential vs OpenMP speedup.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\demo_local.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\demo_local.ps1 -Reps 5 -Tol 1e-8 -Threads 1,2,4,8
#
# Runs seq on 20x20 / 40x40 / 80x80 and OpenMP on 80x80 with the requested
# thread counts, keeps the best solve_time of $Reps runs, and prints a table
# with the speedup Sp relative to seq 80x80. VTK files go to %TEMP%.
param(
    [int]$Reps = 3,
    [string]$Tol = "1e-8",
    [int[]]$Threads = @(1, 4, 8)
)

# Native tools (gcc) write warnings to stderr; do not turn those into fatal
# errors -- failures are detected through $LASTEXITCODE below.
$ErrorActionPreference = "Continue"

Push-Location (Join-Path $PSScriptRoot "..")
try {
    $root = (Get-Location).Path
    $exeSeq = Join-Path $root "bin\poisson_seq.exe"
    $exeOmp = Join-Path $root "bin\poisson_omp.exe"
    $tmp = Join-Path $env:TEMP "poisson_demo"
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null

    Write-Host "== build: mingw32-make seq omp ==" -ForegroundColor Cyan
    & mingw32-make seq omp
    if ($LASTEXITCODE -ne 0) { throw "build failed, exit code $LASTEXITCODE" }
    foreach ($p in @($exeSeq, $exeOmp)) {
        if (-not (Test-Path $p)) { throw "missing executable: $p" }
    }

    function Measure-Case {
        param(
            [string]$Exe,
            [int]$M,
            [int]$N,
            [int]$NThreads,   # 0 => sequential program (it takes no thread argument)
            [string]$Tag
        )
        $best = [double]::MaxValue
        $iters = 0
        $residual = 0.0
        for ($r = 1; $r -le $Reps; $r++) {
            $vtk = Join-Path $tmp ("{0}_{1}x{2}_t{3}.vtk" -f $Tag, $M, $N, $NThreads)
            if ($NThreads -gt 0) {
                $lines = & $Exe $M $N $Tol $NThreads $vtk 2>&1
            }
            else {
                $lines = & $Exe $M $N $Tol $vtk 2>&1
            }
            if ($LASTEXITCODE -ne 0) {
                throw ("run failed: {0} {1}x{2} threads={3}" -f $Tag, $M, $N, $NThreads)
            }
            foreach ($line in $lines) {
                $text = [string]$line
                if ($text -match "solve_time=([0-9eE\.\+\-]+)") {
                    $t = [double]$Matches[1]
                    if ($t -lt $best) { $best = $t }
                }
                if ($text -match "iterations=([0-9]+)") { $iters = [int]$Matches[1] }
                if ($text -match "residual=([0-9eE\.\+\-]+)") { $residual = [double]$Matches[1] }
            }
        }
        $nth = 1
        if ($NThreads -gt 0) { $nth = $NThreads }
        return New-Object psobject -Property @{
            Grid       = ("{0}x{1}" -f $M, $N)
            Mode       = $Tag
            Threads    = $nth
            Iterations = $iters
            Residual   = $residual
            SolveTime  = [math]::Round($best, 6)
        }
    }

    # Reads the SCALARS block of a legacy ASCII VTK file written by write_solution_vtk().
    function Get-VtkScalars {
        param([string]$Path)
        $lines = @(Get-Content -Path $Path)
        $start = -1
        for ($k = 0; $k -lt $lines.Count; $k++) {
            if ($lines[$k] -match '^LOOKUP_TABLE\s+default') { $start = $k + 1; break }
        }
        if ($start -lt 0) { throw "unexpected VTK layout (no LOOKUP_TABLE line): $Path" }
        $ci = [System.Globalization.CultureInfo]::InvariantCulture
        $vals = New-Object System.Collections.Generic.List[double]
        for ($k = $start; $k -lt $lines.Count; $k++) {
            $text = ([string]$lines[$k]).Trim()
            if ($text -eq "") { continue }
            $d = 0.0
            if ([double]::TryParse($text, [System.Globalization.NumberStyles]::Float, $ci, [ref]$d)) {
                $vals.Add($d)
            }
        }
        return $vals
    }

    $cores = [Environment]::ProcessorCount
    Write-Host ("== run: best of {0} repetitions (logical cores here: {1}) ==" -f $Reps, $cores) -ForegroundColor Cyan

    $rows = New-Object System.Collections.ArrayList
    [void]$rows.Add((Measure-Case -Exe $exeSeq -M 20 -N 20 -NThreads 0 -Tag "seq"))
    [void]$rows.Add((Measure-Case -Exe $exeSeq -M 40 -N 40 -NThreads 0 -Tag "seq"))
    [void]$rows.Add((Measure-Case -Exe $exeSeq -M 80 -N 80 -NThreads 0 -Tag "seq"))
    foreach ($p in $Threads) {
        [void]$rows.Add((Measure-Case -Exe $exeOmp -M 80 -N 80 -NThreads $p -Tag "omp"))
    }

    $baseRow = $rows | Where-Object { $_.Mode -eq "seq" -and $_.Grid -eq "80x80" } | Select-Object -First 1
    if ($null -eq $baseRow -or $baseRow.SolveTime -le 0) {
        throw "baseline (seq 80x80) solve_time is invalid"
    }
    $base = $baseRow.SolveTime

    $rows |
        Select-Object Grid, Mode, Threads, Iterations,
            @{ Name = "SolveTime_s"; Expression = { $_.SolveTime } },
            @{ Name = "Sp"; Expression = { [math]::Round($base / $_.SolveTime, 2) } } |
        Format-Table -AutoSize | Out-String -Width 200 | Write-Host

    Write-Host ("baseline: seq 80x80 solve_time = {0} s" -f $base) -ForegroundColor DarkGray

    # ---- correctness check: every parallel run must reproduce the sequential solution ----
    # Note: 1 thread is bit-for-bit identical to seq (same order of operations); the
    # meaningful check is 4/8 threads, where the only difference allowed is the
    # round-off accumulated through a different OpenMP reduction order.
    $seqVtk = Join-Path $tmp "seq_80x80_t0.vtk"
    if (Test-Path $seqVtk) {
        $uSeq = Get-VtkScalars $seqVtk
        $uMax = 0.0
        foreach ($v in $uSeq) {
            $a = [math]::Abs($v)
            if ($a -gt $uMax) { $uMax = $a }
        }
        foreach ($p in $Threads) {
            $ompVtk = Join-Path $tmp ("omp_80x80_t{0}.vtk" -f $p)
            if (-not (Test-Path $ompVtk)) { continue }
            $uOmp = Get-VtkScalars $ompVtk
            if ($uOmp.Count -ne $uSeq.Count) {
                throw ("VTK point count differs: seq={0} omp(t={1})={2}" -f $uSeq.Count, $p, $uOmp.Count)
            }
            $maxDiff = 0.0
            for ($k = 0; $k -lt $uSeq.Count; $k++) {
                $d = [math]::Abs($uSeq[$k] - $uOmp[$k])
                if ($d -gt $maxDiff) { $maxDiff = $d }
            }
            $rel = 0.0
            if ($uMax -gt 0) { $rel = $maxDiff / $uMax }
            Write-Host ("consistency: t={0,2}  max|u_seq-u_omp| = {1:e3}  rel = {2:e3}  ({3} points)" -f $p, $maxDiff, $rel, $uSeq.Count) -ForegroundColor Yellow
            if ($rel -gt 1.0e-5) {
                Write-Host ("WARNING: threads={0} solution differs noticeably from sequential" -f $p) -ForegroundColor Red
            }
        }
    }

    Write-Host ""
    Write-Host "NOTE: at 80x80 the CG loop has only 5 parallel regions of ~6600 elements per" -ForegroundColor DarkGray
    Write-Host "iteration, while several vector updates are still serial; on Windows libgomp" -ForegroundColor DarkGray
    Write-Host "the barrier cost per region (~30 us) exceeds the useful work, so Sp < 1 here." -ForegroundColor DarkGray
    Write-Host "Reference stage-1 numbers are the Polus runs in logs/stage1_*.out and" -ForegroundColor DarkGray
    Write-Host "otchet/etap1_openmp_ru.tex (tables are generated from those logs)." -ForegroundColor DarkGray
    Write-Host ("VTK files: {0}" -f $tmp) -ForegroundColor DarkGray
    Write-Host "demo done" -ForegroundColor Green
}
finally {
    Pop-Location
}
