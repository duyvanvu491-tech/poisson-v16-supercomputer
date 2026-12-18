# Local timing helper (Windows + MSYS2 gcc + Microsoft MPI).
#
#   powershell -ExecutionPolicy Bypass -File scripts\bench_local.ps1 -M 256 -N 256 `
#       -Combos "1,1;2,1;4,1;1,2;1,4;1,8;2,2;4,2" -SeqExe bin\poisson_seq.exe `
#       -Out bench256.csv
#
# Every configuration is measured -Repeat times (default 3).  The CSV stores the
# MEDIAN solve_time and wall time, the iteration count / residual / delta of the
# run that produced that median, and `reps` plus `spread` = max/min so that the
# noise of the machine stays visible.  The previous version of this script kept
# the *minimum* of the repetitions, which silently reports the best of N runs
# and cannot be compared with the medians used for the cluster tables.
#
# The MPI process count goes to `mpiexec -n`, the OpenMP thread count is the 4th
# argument of poisson_hybrid.  The VTK output is "/dev/null", so only the solver
# is timed.  Every repetition keeps its own log
# (bench_<M>x<N>_p<p>t<t>_r<r>.log), so a suspicious median can be traced back.
#
# With -SeqExe the sequential reference solver is measured too and written as
# the row procs=0, threads=0 - the same convention as
# scripts/parse_polus_log_stage3.py and the marker scripts/make_tables.py
# understands ("seq", no task count, no parallel efficiency).
param(
    [int]$M = 256,
    [int]$N = 256,
    [int[]]$Procs = @(1, 2, 4),
    [int[]]$Threads = @(1, 2, 4),
    [string]$Combos = "",
    [string]$Tol = "1e-8",
    [string]$Exe = "bin\poisson_hybrid.exe",
    [string]$SeqExe = "",
    [string]$Out = "bench_local.csv",
    [int]$Repeat = 3,
    [int]$SeqRepeat = 1
)

$ErrorActionPreference = "Stop"

# Median of a list of times; for an even count the mean of the two middle runs
# (statistics.median of Python, so the two scripts agree).
function Get-Median([double[]]$v) {
    $s = @($v | Sort-Object)
    $n = $s.Count
    if ($n -eq 0) { return 0.0 }
    if ($n % 2 -eq 1) { return $s[[int](($n - 1) / 2)] }
    return 0.5 * ($s[$n / 2 - 1] + $s[$n / 2])
}

# Configurations to measure: either the cross product of -Procs x -Threads, or
# an explicit "p,t;p,t;..." list from -Combos.  With -Combos the CSV holds
# exactly the rows of the report tables, in the same order.
$pairs = @()
if ($Combos -ne "") {
    foreach ($c in $Combos.Split(";")) {
        $fields = $c.Trim().Split(",")
        if ($fields.Length -ne 2) {
            throw "-Combos: '$c' is not a 'procs,threads' pair"
        }
        $pairs += , @([int]$fields[0], [int]$fields[1])
    }
} else {
    foreach ($p in $Procs) {
        foreach ($t in $Threads) {
            $pairs += , @($p, $t)
        }
    }
}

# The first MS-MPI job of a session pays the start-up of the smpd service, which
# would show up in the round-trip time of the MPI_Allreduce calls, so one tiny
# warm-up job is executed before the measurements.
if ($Exe -like "*hybrid*") {
    & mpiexec -n 1 $Exe 16 16 $Tol 1 "/dev/null" 2>&1 | Out-Null
}

# Runs the program and returns its self-reported timing line.
function Read-Report([string]$path) {
    $r = [pscustomobject]@{ solve = 0.0; build = 0.0; total = 0.0; iter = 0
                            res = ""; delta = "" }
    foreach ($line in Get-Content $path) {
        if ($line -match "build_time=([0-9.eE+-]+)") { $r.build = [double]$matches[1] }
        if ($line -match "solve_time=([0-9.eE+-]+)") { $r.solve = [double]$matches[1] }
        if ($line -match "total_time=([0-9.eE+-]+)") { $r.total = [double]$matches[1] }
        if ($line -match "iterations=(\d+)") { $r.iter = [int]$matches[1] }
        if ($line -match "residual=([0-9.eE+-]+)") { $r.res = $matches[1] }
        if ($line -match "delta=([0-9.eE+-]+)") { $r.delta = $matches[1] }
    }
    # wall_s is the whole *program* run, not the mpiexec round trip (the latter
    # is dominated by the ~60 ms MS-MPI start-up on small grids): total_time for
    # the hybrid, build+solve for poisson_seq, which prints no total_time.
    if ($r.total -le 0.0) { $r.total = $r.build + $r.solve }
    return $r
}

$rows = @()

foreach ($pair in $pairs) {
    $p = $pair[0]
    $t = $pair[1]
    # -n must always be given: without it MS-MPI starts one rank per core,
    # which would silently benchmark a completely different configuration.
    $mpiArgs = @("-n", "$p", $Exe, "$M", "$N", $Tol, "$t", "/dev/null")

    $runs = @()
    for ($r = 1; $r -le $Repeat; ++$r) {
        $log = "bench_${M}x${N}_p${p}t${t}_r${r}.log"
        $sw = [Diagnostics.Stopwatch]::StartNew()
        & mpiexec @mpiArgs 2>&1 | Out-File -FilePath $log -Encoding ascii
        $sw.Stop()

        $rep = Read-Report $log
        if ($rep.solve -le 0.0) {
            throw "p=$p t=$t repetition $r produced no solve_time (see $log)"
        }
        $rep | Add-Member -NotePropertyName wall -NotePropertyValue $rep.total
        $runs += $rep
    }

    $solveVals = @($runs | ForEach-Object { $_.solve })
    $solve = Get-Median $solveVals
    $wall = Get-Median @($runs | ForEach-Object { $_.wall })
    $spread = ($solveVals | Measure-Object -Maximum).Maximum /
              ($solveVals | Measure-Object -Minimum).Minimum

    # iteration count / residual / delta of the run whose time is the median, so
    # that one CSV row never mixes two different runs
    $ordered = @($runs | Sort-Object solve)
    $mid = $ordered[[int](($ordered.Count - 1) / 2)]
    $iters = @($runs | ForEach-Object { $_.iter } | Sort-Object -Unique)
    if ($iters.Count -gt 1) {
        Write-Warning (("p={0} t={1}: iteration counts {2} differ between the " +
            "repetitions, the times are not directly comparable") -f
            $p, $t, ($iters -join ","))
    }

    $usIter = 0.0
    if ($mid.iter -gt 0 -and $solve -gt 0) {
        $usIter = [math]::Round(1.0e6 * $solve / $mid.iter, 2)
    }

    $rows += [pscustomobject][ordered]@{
        M          = $M
        N          = $N
        procs      = $p
        threads    = $t
        iterations = $mid.iter
        solve_s    = [math]::Round($solve, 6)
        wall_s     = [math]::Round($wall, 6)
        residual   = $mid.res
        delta      = $mid.delta
        reps       = $Repeat
        spread     = [math]::Round($spread, 4)
    }
    Write-Host (("p={0} t={1} iters={2} solve={3:N4}s spread={4:N3} " +
        "us/iter={5:N1} residual={6}") -f
        $p, $t, $mid.iter, $solve, $spread, $usIter, $mid.res)
}

# The sequential reference, if requested: procs=0 / threads=0 marks it for
# scripts/make_tables.py, exactly as the cluster CSV does.
if ($SeqExe -ne "") {
    $runs = @()
    for ($r = 1; $r -le $SeqRepeat; ++$r) {
        $log = "bench_${M}x${N}_seq_r${r}.log"
        $sw = [Diagnostics.Stopwatch]::StartNew()
        & $SeqExe $M $N $Tol "/dev/null" 2>&1 | Out-File -FilePath $log -Encoding ascii
        $sw.Stop()
        $rep = Read-Report $log
        if ($rep.solve -le 0.0) { throw "$SeqExe produced no solve_time (see $log)" }
        $rep | Add-Member -NotePropertyName wall -NotePropertyValue $rep.total
        $runs += $rep
    }
    $solveVals = @($runs | ForEach-Object { $_.solve })
    $ordered = @($runs | Sort-Object solve)
    $mid = $ordered[[int](($ordered.Count - 1) / 2)]
    $rows += [pscustomobject][ordered]@{
        M          = $M
        N          = $N
        procs      = 0
        threads    = 0
        iterations = $mid.iter
        solve_s    = [math]::Round((Get-Median $solveVals), 6)
        wall_s     = [math]::Round((Get-Median @($runs | ForEach-Object { $_.wall })), 6)
        residual   = $mid.res
        delta      = $mid.delta
        reps       = $SeqRepeat
        spread     = [math]::Round((($solveVals | Measure-Object -Maximum).Maximum /
                     ($solveVals | Measure-Object -Minimum).Minimum), 4)
    }
    Write-Host (("seq      iters={0} solve={1:N4}s") -f $mid.iter, $rows[-1].solve_s)
}

$rows | Export-Csv -Path $Out -NoTypeInformation -Encoding ASCII
Write-Host ""
$rows | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
Write-Host ("{0} row(s) written to {1}" -f $rows.Count, $Out)
