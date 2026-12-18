# Download the stage-3 LSF logs (.out/.err) and the submit logs from Polus
# into logs\.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\fetch_polus_logs_stage3.ps1
#
# Old logs are moved to logs\prev_stage3_<timestamp>\ only after the new files
# have been downloaded into a staging directory, so a broken connection does
# not leave an empty logs\.
param(
    [string]$Key = "$env:USERPROFILE\.ssh\id_ed25519_skmodel",
    [string]$Remote = "edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru",
    [string]$RemoteDir = "~/poisson_v16_etap3"
)

$ErrorActionPreference = "Continue"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$dest = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $dest | Out-Null

$stage = Join-Path $env:TEMP ("polus_stage3_logs_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$remoteArchive = "/tmp/pv16_stage3_logs_" + [guid]::NewGuid().ToString("N") + ".tgz"
$localArchive = Join-Path $stage "stage3_logs.tgz"

try {
    Write-Host ("download: {0}:{1}/logs/stage3_*" -f $Remote, $RemoteDir) -ForegroundColor Cyan
    # SCP on Windows may use the SFTP protocol, which does not expand remote
    # wildcards.  Pack the files remotely first, then copy one exact path.
    $pack = "cd $RemoteDir && tar -czf $remoteArchive logs/stage3_*.out logs/stage3_*.err logs/submit_stage3_*.log 2>/dev/null || tar -czf $remoteArchive logs/stage3_*.out"
    ssh -i $Key -o BatchMode=yes $Remote "$pack"
    if ($LASTEXITCODE -ne 0) {
        throw ("remote tar failed (exit code {0})" -f $LASTEXITCODE)
    }
    Write-Host "  remote archive created"
    scp -i $Key -o BatchMode=yes "${Remote}:${remoteArchive}" $localArchive
    if ($LASTEXITCODE -ne 0) {
        throw ("scp archive failed (exit code {0})" -f $LASTEXITCODE)
    }
    Write-Host "  archive downloaded"
    ssh -i $Key -o BatchMode=yes $Remote "rm -f $remoteArchive" | Out-Null

    # The archive holds paths like logs/stage3_*.out; drop that prefix so the
    # staging directory contains the files directly.
    tar -xzf $localArchive -C $stage --strip-components=1
    if ($LASTEXITCODE -ne 0) {
        throw ("tar extract failed (exit code {0})" -f $LASTEXITCODE)
    }
    Remove-Item -LiteralPath $localArchive -Force

    $new = @(Get-ChildItem -Path $stage -Filter "stage3_*" -File -ErrorAction SilentlyContinue)
    $new += @(Get-ChildItem -Path $stage -Filter "submit_stage3_*" -File -ErrorAction SilentlyContinue)
    if ($new.Count -eq 0) {
        throw "no stage3_* files were downloaded"
    }
    Write-Host ("downloaded: {0} files" -f $new.Count)

    $old = @(Get-ChildItem -Path $dest -Filter "stage3_*" -File -ErrorAction SilentlyContinue)
    $old += @(Get-ChildItem -Path $dest -Filter "submit_stage3_*" -File -ErrorAction SilentlyContinue)
    if ($old.Count -gt 0) {
        $prev = Join-Path $dest ("prev_stage3_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
        New-Item -ItemType Directory -Force -Path $prev | Out-Null
        $old | Move-Item -Destination $prev
        Write-Host ("old logs -> {0}" -f $prev)
    }

    $new | Move-Item -Destination $dest -Force
    Write-Host ("new logs -> {0}" -f $dest)
}
finally {
    Remove-Item -Path $stage -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "Done. Next: python scripts\parse_polus_log_stage3.py --check"
