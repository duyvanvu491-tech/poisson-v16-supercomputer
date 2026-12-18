# Upload the stage-2 project to Polus, build it, run the smoke test, submit the
# full MPI matrix through mpisubmit.pl, wait for LSF, download logs, verify
# them and regenerate the tables.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage2.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus_stage2.ps1 -WaitMinutes 90
param(
    [int]$WaitMinutes = 60
)

# Keep native stderr (the Polus SSH banner and compiler diagnostics) from
# aborting the script; every native step is checked through $LASTEXITCODE.
$ErrorActionPreference = "Continue"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Key = "$env:USERPROFILE\.ssh\id_ed25519_skmodel"
$Remote = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru"
$Rdir = "~/poisson_v16_etap2"

function Assert-LastExit {
    param([string]$What)
    if ($LASTEXITCODE -ne 0) {
        throw ("{0} failed (exit code {1})" -f $What, $LASTEXITCODE)
    }
}

if (-not (Test-Path $Key)) {
    throw "SSH key not found: $Key"
}

Write-Host "=== Upload (exclude bin, logs, VTK, caches) ===" -ForegroundColor Cyan
$tar = Join-Path $env:TEMP "poisson_v16_etap2_upload.tgz"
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

Write-Host "=== Submit full matrix through mpisubmit.pl ===" -ForegroundColor Cyan
ssh -i $Key $Remote "cd $Rdir && bash scripts/run_stage2_polus.sh"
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
& (Join-Path $PSScriptRoot "fetch_polus_logs_stage2.ps1")
Assert-LastExit "fetch_polus_logs_stage2.ps1"

Set-Location $Root
Write-Host "=== Check logs ===" -ForegroundColor Cyan
python scripts/check_logs_stage2.py
if ($LASTEXITCODE -ne 0) {
    Write-Warning "The log set is incomplete; tables were not regenerated."
    exit 1
}

Write-Host "=== Regenerate tables and report ===" -ForegroundColor Cyan
python scripts/generate_report_tables.py
Assert-LastExit "generate_report_tables.py"
$buildReport = Join-Path $PSScriptRoot "build_report_stage2.py"
if (Test-Path $buildReport) {
    python $buildReport
    Assert-LastExit "build_report_stage2.py"
}

Write-Host "Done. Report: otchet/etap2_mpi_ru.md / .tex / .pdf" -ForegroundColor Green
