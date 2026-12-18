# Rebuild every artifact of the two reports, in the order the data flows.
#
#   powershell -ExecutionPolicy Bypass -File scripts\rebuild_all.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\rebuild_all.ps1 -SkipBench
#   powershell -ExecutionPolicy Bypass -File scripts\rebuild_all.ps1 -SkipBench -SkipPdf
#
# Steps
#   1  scripts\build_win.cmd                  bin\poisson_seq.exe, bin\poisson_hybrid.exe
#   2  scripts\bench_local.ps1 (3 grids)      bench64/256/512.csv   (-SkipBench keeps them)
#   3  scripts\make_tables.py                 tables.md, tables.tex, tables_polus.md/.tex
#   4  scripts\plot_speedup.py (zh + ru)      docs\fig\speedup.png, speedup_ru.png
#   5  scripts\plot_solution.py               docs\fig\solution_256.png (-SkipPdf skips)
#   6  scripts\md_to_tex.py + xelatex         docs\report_zh.pdf, docs\report_ru.pdf
#   7  scripts\check_report.py (zh + ru)      must print PASS
#
# The cluster half (timings_linux.csv, Table 1) is NOT submitted from here: it
# needs Polus.  Re-parse the logs that are already in logs\ with
#   python scripts\parse_polus_log_stage3.py
# see docs/reproduce_commands.md (A.8) for the full cluster chain.
param(
    [switch]$SkipBench,
    [switch]$SkipPdf
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$sw = [Diagnostics.Stopwatch]::StartNew()

function Invoke-Step([string]$label, [scriptblock]$block) {
    Write-Host ""
    Write-Host "=== $label ===" -ForegroundColor Cyan
    & $block
    if ($LASTEXITCODE -ne 0) {
        throw "$label failed with exit code $LASTEXITCODE"
    }
}

Invoke-Step "1/7 build" { & "$PSScriptRoot\build_win.cmd" | Write-Host }

if (-not $SkipBench) {
    # repetitions: 21 for the 3 ms window of 64^2, 5 for 256^2, 2 for 512^2
    # (one 512^2 run takes ~110 s); see docs/data_provenance.md
    Invoke-Step "2/7 bench 64x64" {
        & "$PSScriptRoot\bench_local.ps1" -M 64 -N 64 -Repeat 21 -SeqRepeat 5 `
            -Combos "1,1;2,1;4,1;1,2;1,4;2,2;4,2" `
            -SeqExe bin\poisson_seq.exe -Out bench64.csv | Write-Host
    }
    Invoke-Step "2/7 bench 256x256" {
        & "$PSScriptRoot\bench_local.ps1" -M 256 -N 256 -Repeat 5 -SeqRepeat 3 `
            -Combos "1,1;2,1;4,1;1,2;1,4;1,8;2,2;4,2" `
            -SeqExe bin\poisson_seq.exe -Out bench256.csv | Write-Host
    }
    Invoke-Step "2/7 bench 512x512" {
        & "$PSScriptRoot\bench_local.ps1" -M 512 -N 512 -Repeat 2 -SeqRepeat 1 `
            -Combos "1,1;2,1;4,1" `
            -SeqExe bin\poisson_seq.exe -Out bench512.csv | Write-Host
    }
}

Invoke-Step "3/7 tables" {
    python scripts\make_tables.py bench64.csv bench256.csv bench512.csv `
        --tex tables.tex | Out-File tables.md -Encoding utf8
    python scripts\make_tables.py timings_linux.csv `
        --tex tables_polus.tex | Out-File tables_polus.md -Encoding utf8
    python scripts\make_tables.py timings_linux_solo.csv | Write-Host
}

Invoke-Step "4/7 figure 1 (speedup)" {
    python scripts\plot_speedup.py docs\fig\speedup.png
    python scripts\plot_speedup.py --lang=ru docs\fig\speedup_ru.png
}

if (-not $SkipPdf) {
    Invoke-Step "5/7 figure 2 (solution)" {
        New-Item -ItemType Directory -Force results | Out-Null
        & mpiexec -n 1 bin\poisson_hybrid.exe 256 256 1e-8 1 results\hyb_256_1t.vtk
        if ($LASTEXITCODE -ne 0) { throw "poisson_hybrid failed" }
        python scripts\plot_solution.py results\hyb_256_1t.vtk `
            docs\fig\solution_256.png --title 256x256
    }

    Invoke-Step "6/7 LaTeX (zh + ru, two passes each)" {
        python scripts\md_to_tex.py docs\report_zh.md docs\report_zh.tex
        python scripts\md_to_tex.py --lang=ru docs\report_ru.md docs\report_ru.tex
        Push-Location docs
        try {
            xelatex -interaction=nonstopmode report_zh.tex | Out-Null
            xelatex -interaction=nonstopmode report_zh.tex | Out-Null
            xelatex -interaction=nonstopmode report_ru.tex | Out-Null
            xelatex -interaction=nonstopmode report_ru.tex | Out-Null
        } finally {
            Pop-Location
        }
    }

    Invoke-Step "7/7 report check" {
        python scripts\check_report.py
        if ($LASTEXITCODE -ne 0) { throw "check_report.py (zh) failed" }
        python scripts\check_report.py --lang ru
    }
}

$sw.Stop()
Write-Host ""
Write-Host ("rebuilt in {0:N1} s" -f $sw.Elapsed.TotalSeconds) -ForegroundColor Green
