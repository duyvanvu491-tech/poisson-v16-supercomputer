$root = Split-Path -Path $PSScriptRoot -Parent
Set-Location (Join-Path $root 'docs')

xelatex -interaction=nonstopmode topology_ru_zh.tex | Out-Null
xelatex -interaction=nonstopmode topology_ru_zh.tex | Out-Null

$log = Get-Content 'topology_ru_zh.log'
$out = ($log | Where-Object { $_ -match 'Output written' }) -join ''
$err = ($log | Where-Object { $_ -match '^!' }) -join ' // '
$ovf = ($log | Where-Object { $_ -match 'Overfull' }) -join ' // '
"OUT: $out`nERR: $err`nOVF: $ovf" | Set-Content -LiteralPath '_final.txt' -Encoding utf8

# first 4 lines after each error, for diagnosis
$idx = 0..($log.Count - 1) | Where-Object { $log[$_] -match '^!' }
$detail = @()
foreach ($i in $idx) { $detail += ($log[$i..([Math]::Min($i + 4, $log.Count - 1))] -join ' ~ ') }
$detail | Set-Content -LiteralPath '_errdetail.txt' -Encoding utf8

if (Test-Path '_prev') { } else { New-Item -ItemType Directory -Path '_prev' | Out-Null }
Get-ChildItem '_prev' -File -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
pdftoppm -png -r 110 -f 16 -l 20 topology_ru_zh.pdf '_prev/t'
