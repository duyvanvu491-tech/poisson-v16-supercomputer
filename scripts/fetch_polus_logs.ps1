# scripts/fetch_polus_logs.ps1 -- скачать LSF-логи этапа 1 с Polus в logs\.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\fetch_polus_logs.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\fetch_polus_logs.ps1 -Extra
#     (-Extra: скачать доп. эксперимент logs_extra/stage1_bsub_* -- задания,
#      поставленные через bsub на одном узле; курсом они не засчитываются)
#
# Прежние логи не теряются: они уезжают в logs\prev_<время>\, но только ПОСЛЕ
# того, как новые уже скачаны во временный каталог. Так обрыв связи или пустой
# каталог logs\ на кластере не оставляют нас с пустым logs\.
param(
    [string]$Key = "$env:USERPROFILE\.ssh\id_ed25519_skmodel",
    [string]$Remote = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru",
    [string]$RemoteDir = "~/poisson_v16",
    [switch]$Extra
)

$ErrorActionPreference = "Stop"

$pattern = if ($Extra) { "stage1_bsub_*" } else { "stage1_*" }
$subdir = if ($Extra) { "logs_extra" } else { "logs" }
$Dest = Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..")).Path $subdir
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$stage = Join-Path $env:TEMP ("polus_logs_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $stage | Out-Null

try {
    foreach ($ext in @("out", "err")) {
        Write-Host ("download: {0}:{1}/{2}/{3}.{4}" -f $Remote, $RemoteDir, $subdir, $pattern, $ext) -ForegroundColor Cyan
        scp -i $Key "${Remote}:${RemoteDir}/${subdir}/${pattern}.${ext}" $stage
        if ($LASTEXITCODE -ne 0) { throw ("scp *.${ext} failed (exit code {0})" -f $LASTEXITCODE) }
    }

    $new = @(Get-ChildItem -Path $stage -Filter "stage1_*" -File)
    if ($new.Count -eq 0) { throw "no stage1_* files were downloaded" }
    Write-Host ("downloaded: {0} files" -f $new.Count)

    $old = @(Get-ChildItem -Path $Dest -Filter "stage1_*" -File -ErrorAction SilentlyContinue)
    if ($old.Count -gt 0) {
        $prev = Join-Path $Dest ("prev_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
        New-Item -ItemType Directory -Force -Path $prev | Out-Null
        $old | Move-Item -Destination $prev
        Write-Host ("old logs -> {0}" -f $prev)
    }

    $new | Move-Item -Destination $Dest -Force
    Write-Host ("new logs -> {0}" -f $Dest)
}
finally {
    Remove-Item -Path $stage -Recurse -Force -ErrorAction SilentlyContinue
}

if ($Extra) {
    Write-Host "Done. Next: python scripts/check_logs.py --extra"
} else {
    Write-Host "Done. Next: python scripts/check_logs.py ; then python scripts/build_report_latex.py"
}
