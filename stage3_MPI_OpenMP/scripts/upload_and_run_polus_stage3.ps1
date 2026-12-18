# Upload the stage-3 project to Polus, build it, run the Linux smoke test,
# submit the MPI+OpenMP matrix through mpisubmit.pl, wait for LSF, download the
# logs, verify them and rebuild the report tables from the cluster numbers.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage3.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage3.ps1 -WaitMinutes 120
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage3.ps1 -SubmitOnly
#
# -SubmitOnly skips the upload and the build: useful when only the matrix has
# to be resubmitted (the previous logs are moved to logs/prev_stage3_* by the
# remote driver).
param(
    [int]$WaitMinutes = 90,
    [switch]$SubmitOnly,
    [string]$Key = "$env:USERPROFILE\.ssh\id_ed25519_skmodel",
    [string]$Remote = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru",
    [string]$Rdir = "~/poisson_v16_etap3"
)

# Keep native stderr (the Polus SSH banner, compiler diagnostics) from aborting
# the script; every native step is checked through $LASTEXITCODE.
$ErrorActionPreference = "Continue"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

function Assert-LastExit {
    param([string]$What)
    if ($LASTEXITCODE -ne 0) {
        throw ("{0} failed (exit code {1})" -f $What, $LASTEXITCODE)
    }
}

if (-not (Test-Path $Key)) {
    throw "SSH key not found: $Key"
}

if (-not $SubmitOnly) {
    Write-Host "=== Upload (exclude bin, logs, VTK, caches) ===" -ForegroundColor Cyan
    $tar = Join-Path $env:TEMP "poisson_v16_etap3_upload.tgz"
    if (Test-Path $tar) { Remove-Item $tar -Force }
    Push-Location $Root
    try {
        tar --exclude=bin --exclude=logs --exclude=.cache --exclude=.vscode `
            --exclude=.git --exclude=__pycache__ --exclude=*.pyc --exclude=tmp_* `
            --exclude=*.vtk --exclude=*.exe --exclude=*.o --exclude=*.obj `
            -czf $tar .
        Assert-LastExit "tar"
    } finally {
        Pop-Location
    }

    scp -i $Key $tar "${Remote}:${Rdir}.tgz"
    Assert-LastExit "scp (upload)"
    ssh -i $Key $Remote "mkdir -p $Rdir && tar -xzf ${Rdir}.tgz -C $Rdir && rm -f ${Rdir}.tgz"
    Assert-LastExit "ssh (extract)"

    Write-Host "=== Build and smoke test on Polus ===" -ForegroundColor Cyan
    ssh -i $Key $Remote "cd $Rdir && bash scripts/build_polus.sh && bash scripts/smoke_test_linux.sh"
    Assert-LastExit "build/smoke"
}

Write-Host "=== Submit the MPI+OpenMP matrix through mpisubmit.pl ===" -ForegroundColor Cyan
ssh -i $Key $Remote "cd $Rdir && bash scripts/run_stage3_polus.sh"
Assert-LastExit "submit"

Write-Host ("=== Wait for LSF (up to ~{0} min) ===" -f $WaitMinutes) -ForegroundColor Cyan
$deadline = (Get-Date).AddMinutes($WaitMinutes)
while ($true) {
    $busy = (ssh -i $Key $Remote "cd $Rdir && bjobs 2>/dev/null | grep -c poisson || true" | Out-String).Trim()
    if ($busy -notmatch '^\d+$') {
        throw "bjobs poll failed (unexpected output: '$busy')"
    }
    Write-Host ("  jobs pending/running: {0}" -f $busy)
    if ($busy -eq "0") { break }
    if ((Get-Date) -gt $deadline) {
        Write-Warning ("still {0} job(s) in the queue after {1} min; logs will be fetched anyway" -f $busy, $WaitMinutes)
        break
    }
    Start-Sleep -Seconds 20
}

Write-Host "=== Download logs ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "fetch_polus_logs_stage3.ps1") -Key $Key -Remote $Remote -RemoteDir $Rdir
Assert-LastExit "fetch_polus_logs_stage3.ps1"

Set-Location $Root
Write-Host "=== Check the logs ===" -ForegroundColor Cyan
python scripts/parse_polus_log_stage3.py --check
if ($LASTEXITCODE -ne 0) {
    Write-Warning "The log set is incomplete; the CSV was not rebuilt."
    exit 1
}

Write-Host "=== Rebuild the cluster table ===" -ForegroundColor Cyan
python scripts/parse_polus_log_stage3.py
Assert-LastExit "parse_polus_log_stage3.py"
python scripts/make_tables.py timings_linux.csv --tex tables_polus.tex > tables_polus.md
Assert-LastExit "make_tables.py"

Write-Host "Done. Cluster numbers: timings_linux.csv, tables_polus.md/.tex" -ForegroundColor Green
Write-Host "The Windows tables in tables.md are not touched." -ForegroundColor Green
