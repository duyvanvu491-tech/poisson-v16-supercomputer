$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$src = Join-Path $dir 'topology_ru_zh.tex'
$bak = Join-Path $dir '_corrupt_backup.txt'

if (-not (Test-Path $bak)) { Copy-Item -LiteralPath $src -Destination $bak }

$bytes = [System.IO.File]::ReadAllBytes($bak)

# step 1: the file now holds UTF-8 bytes of the mojibake string
$utf8 = New-Object System.Text.UTF8Encoding($false)
$mojibake = $utf8.GetString($bytes)

# step 2: the mojibake string was produced by decoding cp936 bytes, so encode back
$cp936 = [System.Text.Encoding]::GetEncoding(936)
$orig = $cp936.GetBytes($mojibake)

# step 3: those bytes are the original UTF-8 source
$text = $utf8.GetString($orig)

$out = Join-Path $dir '_recovered.tex'
[System.IO.File]::WriteAllBytes($out, $utf8.GetBytes($text))

$lines = $text -split "`r`n|`n"
$q = 0; $rep = 0
foreach ($l in $lines) {
    foreach ($ch in $l.ToCharArray()) {
        if ($ch -eq '?') { $q++ }
        if ([int]$ch -eq 0xFFFD) { $rep++ }
    }
}
"lines=$($lines.Count) question=$q replacement=$rep outLen=$((Get-Item $out).Length)" |
    Set-Content -LiteralPath (Join-Path $dir '_recover_log.txt') -Encoding utf8
