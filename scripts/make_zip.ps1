# scripts/make_zip.ps1 -- pack the project for submission, without build,
# editor and local-run artifacts (see 提交说明.txt: bin/, .vscode/, .cache/
# must not be shipped).
#
# Usage:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make_zip.ps1
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make_zip.ps1 -OutPath D:\tmp\poisson.zip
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
# $env:TEMP может быть коротким 8.3-путём (ADMINI~1), а реальный путь длиннее;
# для вырезания относительных имён нужен именно длинный вариант.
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

# 2. caches and local scratch left by scripts (tmp_*.log, python bytecode)
$scratchDir = @(Get-ChildItem -Path $dest -Recurse -Directory -Filter "__pycache__" -ErrorAction SilentlyContinue)
foreach ($d in $scratchDir) { Remove-Item -Path $d.FullName -Recurse -Force }
$scratchFiles = @()
foreach ($pat in @("tmp_*", "*.pyc")) {
    $scratchFiles += @(Get-ChildItem -Path $dest -Recurse -File -Filter $pat -ErrorAction SilentlyContinue)
}
foreach ($f in $scratchFiles) { Remove-Item -Path $f.FullName -Force }
Write-Host ("  exclude: {0} scratch files, {1} cache dirs" -f $scratchFiles.Count, $scratchDir.Count)

# 2b. root-level scratch of our own diagnostics (_zip.log, _build.log, _dry*.log …):
#     such files are created while this very script runs, so they must be dropped
#     from the staged copy, not only from the source tree.
$rootScratch = @(Get-ChildItem -Path $dest -File -Filter "_*" -ErrorAction SilentlyContinue)
foreach ($f in $rootScratch) { Remove-Item -Path $f.FullName -Force }
if ($rootScratch.Count -gt 0) {
    Write-Host ("  exclude: {0} root scratch files (_*)" -f $rootScratch.Count)
}

# 3. compiled objects and local solutions at the repo root
$binaries = @(Get-ChildItem -Path $dest -Recurse -File -Include *.exe, *.o, *.obj -ErrorAction SilentlyContinue)
foreach ($f in $binaries) { Remove-Item -Path $f.FullName -Force }
$rootVtk = @(Get-ChildItem -Path $dest -File -Filter *.vtk -ErrorAction SilentlyContinue)
foreach ($f in $rootVtk) { Remove-Item -Path $f.FullName -Force }
Write-Host ("  exclude files: {0} objects, {1} root-level VTK" -f $binaries.Count, $rootVtk.Count)

# 4. log archives of previous runs, LaTeX/HTML build intermediates, and
#    compile_commands.json (it embeds absolute paths of this machine)
$prevLogs = @()
foreach ($sub in @("logs", "logs_extra")) {
    $prevLogs += @(Get-ChildItem -Path (Join-Path $dest $sub) -Directory -Filter "prev_*" -ErrorAction SilentlyContinue)
}
foreach ($d in $prevLogs) { Remove-Item -Path $d.FullName -Recurse -Force }

# NB: -Include без -Recurse молча ничего не находит, поэтому перебираем шаблоны.
$intermediate = @()
foreach ($pat in @("*.aux", "*.log", "*_md.pdf", "*_md.html")) {
    $intermediate += @(Get-ChildItem -Path (Join-Path $dest "otchet") -File -Filter $pat -ErrorAction SilentlyContinue)
}
foreach ($f in $intermediate) { Remove-Item -Path $f.FullName -Force }
foreach ($f in @("compile_commands.json")) {
    $p = Join-Path $dest $f
    if (Test-Path $p) { Remove-Item -Path $p -Force }
}
Write-Host ("  exclude: {0} prev_* dirs, {1} otchet intermediates" -f $prevLogs.Count, $intermediate.Count)

# 4b. рабочий журнал ожидания серии C: он содержит абсолютные пути этой машины
#     и служебные сообщения скрипта, в комплект не входит
$waitLog = Join-Path (Join-Path $dest "logs") "wait_series_c.log"
if (Test-Path $waitLog) {
    Remove-Item -Path $waitLog -Force
    Write-Host "  exclude file : logs/wait_series_c.log"
}

if (Test-Path $OutPath) { Remove-Item -Path $OutPath -Force }
# Ни Compress-Archive, ни ZipFile::CreateFromDirectory в .NET Framework не
# гарантируют прямой слэш в именах внутри архива, а Windows-разделитель ломает
# распаковку на Linux/macOS. Поэтому архив собирается вручную: имя каждого
# элемента принудительно приводится к виду "poisson/…/file".
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
if (Test-Path $OutPath) { Remove-Item $OutPath -Force }
$zip = [System.IO.Compression.ZipFile]::Open($OutPath, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    $files = Get-ChildItem -Path $dest -Recurse -File
    foreach ($f in $files) {
        # Имя элемента считается от каталога staging (а не от $dest), поэтому
        # первый компонент — всегда имя проекта, а разделители принудительно '/'.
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
Write-Host "kept: src/ include/ scripts/ logs/stage1_* logs_extra/* (не в зачёт) otchet/ (PDF, .tex, .md, table1.md, speedup.svg/pdf, solution_seq_80.vtk), Makefile, README.md, 提交说明.txt, CHECKLIST.md"
