$dir = $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)
$text = $utf8.GetString([System.IO.File]::ReadAllBytes((Join-Path $dir '_recovered.tex')))
$lines = $text -split "`r`n|`n"

$out = New-Object System.Collections.ArrayList
$n = 0
for ($i = 0; $i -lt $lines.Count; $i++) {
    $l = $lines[$i]
    $bad = $false
    for ($k = 0; $k -lt $l.Length; $k++) {
        $c = [int]$l[$k]
        if ($c -eq 0xFFFD -or $c -eq 0x3F) { $bad = $true }
    }
    if ($bad) { $n++; [void]$out.Add(('{0}: {1}' -f ($i + 1), $l)) }
}
[void]$out.Add("TOTAL_BAD_LINES=" + $n + " / " + $lines.Count)
[System.IO.File]::WriteAllBytes((Join-Path $dir '_holes.txt'), $utf8.GetBytes(($out -join "`r`n")))
