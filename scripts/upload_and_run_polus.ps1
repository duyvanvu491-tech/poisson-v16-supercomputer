# scripts/upload_and_run_polus.ps1 -- загрузить проект на Polus, поставить полный
# набор LSF-заданий через mpisubmit.pl, скачать логи и пересобрать отчёт.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus.ps1 -WaitMinutes 60
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\upload_and_run_polus.ps1 -WithSmt
#     (-WithSmt: поставить только 3 задания с 16/32 нитями; они требуют 4 узла
#      LSF и на Polus не начнутся, пока доступны лишь три узла -- см. README)
param(
    [int]$WaitMinutes = 45,
    [switch]$WithSmt
)

$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Key = "$env:USERPROFILE\.ssh\id_ed25519_skmodel"
$Remote = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru"
$Rdir = "~/poisson_v16"

# Native tools (tar, scp, ssh) do not throw on a non-zero exit code, so every
# call is followed by an explicit check -- otherwise a broken upload would only
# show up much later as "logs are stale".
function Assert-LastExit {
    param([string]$What)
    if ($LASTEXITCODE -ne 0) { throw ("{0} failed (exit code {1})" -f $What, $LASTEXITCODE) }
}

if (-not (Test-Path $Key)) {
    throw "SSH key not found: $Key"
}

Write-Host "=== Upload (exclude bin, .cache, .vscode, .git, *.vtk, prev_*, __pycache__) ===" -ForegroundColor Cyan
$tar = Join-Path $env:TEMP "poisson_v16_upload.tgz"
if (Test-Path $tar) { Remove-Item $tar -Force }
Push-Location $Root
try {
    # *.vtk (~28 MB of local output) and prev_* log archives are not needed on
    # the cluster: run_stage1_polus_full.sh writes fresh VTK/logs there.
    tar --exclude=bin --exclude=.cache --exclude=.vscode --exclude=.git `
        --exclude=__pycache__ --exclude=*.pyc --exclude=tmp_* --exclude=*.vtk `
        --exclude=prev_* -czf $tar .
    Assert-LastExit "tar"
} finally {
    Pop-Location
}

scp -i $Key $tar "${Remote}:${Rdir}.tgz"
Assert-LastExit "scp (upload)"
ssh -i $Key $Remote "mkdir -p $Rdir && tar -xzf ${Rdir}.tgz -C $Rdir && rm -f ${Rdir}.tgz"
Assert-LastExit "ssh (extract)"

Write-Host "=== Submit jobs on Polus (mpisubmit.pl only -- bsub is not counted) ===" -ForegroundColor Cyan
ssh -i $Key $Remote "cd $Rdir && bash scripts/run_stage1_polus_full.sh$(if ($WithSmt) { ' --with-smt' })"
Assert-LastExit "ssh (submit)"

Write-Host ("=== Wait for LSF (poll bjobs, up to ~{0} min) ===" -f $WaitMinutes) -ForegroundColor Cyan
$deadline = (Get-Date).AddMinutes($WaitMinutes)
while ($true) {
    $busy = (ssh -i $Key $Remote "cd $Rdir && bjobs 2>/dev/null | grep -c poisson || true" | Out-String).Trim()
    if ($busy -notmatch '^\d+$') { throw "bjobs poll failed (unexpected output: '$busy')" }
    Write-Host ("  jobs pending/running: {0}" -f $busy)
    if ($busy -eq "0") { break }
    if ((Get-Date) -gt $deadline) {
        Write-Warning ("still {0} job(s) in the queue after {1} min -- logs will be fetched anyway" -f $busy, $WaitMinutes)
        break
    }
    Start-Sleep -Seconds 20
}

Write-Host "=== Download logs ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "fetch_polus_logs.ps1")
Assert-LastExit "fetch_polus_logs.ps1"

Set-Location $Root
Write-Host "=== Check logs (mpisubmit.pl header, grid, delta, empty .err) ===" -ForegroundColor Cyan
python scripts/check_logs.py
if ($LASTEXITCODE -ne 0) {
    Write-Warning "Комплект логов неполный - таблицы и графики не обновлялись."
    exit 1
}

Write-Host "=== Rebuild report: tables + speedup.pdf/svg + solution plots + PDF ===" -ForegroundColor Cyan
python scripts/build_report_latex.py
Assert-LastExit "build_report_latex.py"

Write-Host "Done. Отчёт: otchet/etap1_openmp_ru.pdf (LaTeX) + etap1_openmp_ru.md (+ *_md.pdf)" -ForegroundColor Green
