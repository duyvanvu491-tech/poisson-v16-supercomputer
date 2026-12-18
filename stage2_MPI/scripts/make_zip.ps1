# Pack the stage-2 MPI project for submission, without build products,
# editor state and local-run artifacts.
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make_zip.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make_zip.ps1 -OutPath D:\tmp\poisson_mpi.zip
param(
    [string]$OutPath = ""
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$name = Split-Path $root -Leaf
if ($OutPath -eq "") {
    $OutPath = Join-Path (Split-Path $root -Parent) ("{0}.zip" -f $name)
}

$stage = Join-Path $env:TEMP ("submission_stage_" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$stage = (Get-Item -LiteralPath $stage).FullName
$dest = Join-Path $stage $name

Write-Host ("staging: {0}" -f $dest) -ForegroundColor Cyan
Copy-Item -Path $root -Destination $dest -Recurse -Force

# 1. whole directories that must never ship
foreach ($d in @("bin", ".vscode", ".cache", ".git")) {
    $p = Join-Path $dest $d
    if (Test-Path $p) {
        Write-Host ("  exclude dir  : {0}" -f $d)
        Remove-Item -Path $p -Recurse -Force
    }
}

# 2. caches and local scratch
$scratchDir = @(Get-ChildItem -Path $dest -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue)
foreach ($d in $scratchDir) { Remove-Item -Path $d.FullName -Recurse -Force }
$scratchFiles = @()
foreach ($pat in @("tmp_*", "*.pyc")) {
    $scratchFiles += @(Get-ChildItem -Path $dest -Recurse -File -Filter $pat -ErrorAction SilentlyContinue)
}
foreach ($f in $scratchFiles) { Remove-Item -Path $f.FullName -Force }
$rootScratch = @(Get-ChildItem -Path $dest -File -Filter "_*" -ErrorAction SilentlyContinue)
foreach ($f in $rootScratch) { Remove-Item -Path $f.FullName -Force }
Write-Host ("  exclude: {0} scratch files, {1} cache dirs, {2} root _* files" -f `
    $scratchFiles.Count, $scratchDir.Count, $rootScratch.Count)

# 3. compiled objects and local solutions at the repo root
$binaries = @(Get-ChildItem -Path $dest -Recurse -File -Include *.exe, *.o, *.obj -ErrorAction SilentlyContinue)
foreach ($f in $binaries) { Remove-Item -Path $f.FullName -Force }
$rootVtk = @(Get-ChildItem -Path $dest -File -Filter *.vtk -ErrorAction SilentlyContinue)
foreach ($f in $rootVtk) { Remove-Item -Path $f.FullName -Force }
Write-Host ("  exclude files: {0} objects, {1} root-level VTK" -f $binaries.Count, $rootVtk.Count)

# 4. previous log archives, submit scratch and LaTeX intermediates
$prevLogs = @(Get-ChildItem -Path (Join-Path $dest "logs") -Directory -Filter "prev_*" -ErrorAction SilentlyContinue)
foreach ($d in $prevLogs) { Remove-Item -Path $d.FullName -Recurse -Force }
$submitLogs = @(Get-ChildItem -Path (Join-Path $dest "logs") -File -Filter "submit_*.log" -ErrorAction SilentlyContinue)
foreach ($f in $submitLogs) { Remove-Item -Path $f.FullName -Force }

$intermediate = @()
foreach ($pat in @("*.aux", "*.log", "*_md.pdf", "*_md.html")) {
    $intermediate += @(Get-ChildItem -Path (Join-Path $dest "otchet") -File -Filter $pat -ErrorAction SilentlyContinue)
}
foreach ($f in $intermediate) { Remove-Item -Path $f.FullName -Force }
$compileDb = Join-Path $dest "compile_commands.json"
if (Test-Path $compileDb) { Remove-Item -Path $compileDb -Force }
Write-Host ("  exclude: {0} prev_* dirs, {1} submit logs, {2} otchet intermediates" -f `
    $prevLogs.Count, $submitLogs.Count, $intermediate.Count)

if (Test-Path $OutPath) { Remove-Item -Path $OutPath -Force }
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::Open($OutPath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    $files = Get-ChildItem -Path $dest -Recurse -File
    foreach ($f in $files) {
        # Always use '/' in archive entry names; Linux unpackers reject '\'.
        $rel = $f.FullName.Substring($stage.Length + 1).Replace("\", "/")
        [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
            $zip, $f.FullName, $rel,
            [System.IO.Compression.CompressionLevel]::Optimal)
    }
    Write-Host ("  archive entries: {0}" -f $files.Count)
}
finally {
    $zip.Dispose()
}
Remove-Item -Path $stage -Recurse -Force

$size = [math]::Round((Get-Item $OutPath).Length / 1MB, 1)
Write-Host ("zip: {0}  ({1} MB)" -f $OutPath, $size) -ForegroundColor Green
Write-Host "kept: src/ include/ scripts/ logs/stage2_* otchet/ (md, tex, pdf, speedup figure, tables, solution VTK), Makefile"
