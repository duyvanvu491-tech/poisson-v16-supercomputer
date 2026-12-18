$ErrorActionPreference = 'Stop'
$dir = $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)
$LOG = Join-Path $dir '_repairlog.txt'
function Log([string]$m) { [System.IO.File]::AppendAllText($LOG, $m + "`r`n", $utf8) }

try {
    $REP = [char]0xFFFD
    $tex = $utf8.GetString([System.IO.File]::ReadAllBytes((Join-Path $dir '_recovered.tex')))
    $pdf = $utf8.GetString([System.IO.File]::ReadAllBytes((Join-Path $dir '_pdfall.txt')))
    $pn = $pdf -replace '\s+', ''
    Log ('normalized pdf=' + $pn.Length)

    $lines = $tex -split "`r`n|`n"
    Log ('lines=' + $lines.Count)

    $strip = New-Object 'System.Collections.Generic.List[string]'
    foreach ($l in $lines) {
        $t = $l -replace '\\[a-zA-Z@]+\*?', ''
        $t = $t -replace '\\[^a-zA-Z]', ''
        $t = $t -replace '[{}\$~&\[\]]', ''
        $strip.Add($t)
    }
    Log 'stripped'

    $report = New-Object System.Collections.ArrayList
    $plan = @{}

    for ($i = 0; $i -lt $lines.Count; $i++) {
        $sl = $strip[$i]
        if ($sl.IndexOf($REP) -lt 0) { continue }

        $prevTail = ''
        if ($i -gt 0) { $p = $strip[$i - 1]; if ($p.Length -gt 8) { $p = $p.Substring($p.Length - 8) }; $prevTail = $p }
        $nextHead = ''
        if ($i -lt $lines.Count - 1) { $n = $strip[$i + 1]; if ($n.Length -gt 8) { $n = $n.Substring(0, 8) }; $nextHead = $n }

        $idx = 0
        $list = New-Object System.Collections.ArrayList
        while ($true) {
            $j = $sl.IndexOf($REP, $idx)
            if ($j -lt 0) { break }
            $k = $j
            while ($k -lt $sl.Length -and $sl[$k] -eq $REP) { $k++ }
            if ($k -le $j) { $k = $j + 1 }
            $left = $prevTail + $sl.Substring(0, $j)
            $left = ($left -replace '\s+', '')
            if ($left.Length -gt 8) { $left = $left.Substring($left.Length - 8) }
            $right = $sl.Substring($k) + $nextHead
            $right = ($right -replace '\s+', '')
            if ($right.Length -gt 8) { $right = $right.Substring(0, 8) }

            $fill = $null
            $how = 'none'
            foreach ($L in @(8, 6, 5)) {
                if ($fill) { break }
                foreach ($R in @(8, 6, 5)) {
                    if ($fill) { break }
                    $lp = $left; if ($lp.Length -gt $L) { $lp = $lp.Substring($lp.Length - $L) }
                    $rp = $right; if ($rp.Length -gt $R) { $rp = $rp.Substring(0, $R) }
                    if ($lp.Length -lt 3 -or $rp.Length -lt 3) { continue }
                    $rx = [regex]::Escape($lp) + '(.{1,4}?)' + [regex]::Escape($rp)
                    $ms = [regex]::Matches($pn, $rx)
                    if ($ms.Count -eq 1) { $fill = $ms[0].Groups[1].Value; $how = 'ctx' }
                    elseif ($ms.Count -gt 1) {
                        $cand = @{}
                        foreach ($m in $ms) { $cand[$m.Groups[1].Value] = 1 }
                        if ($cand.Keys.Count -eq 1) { $fill = @($cand.Keys)[0]; $how = 'ctxU' }
                        else { $how = 'amb' }
                    }
                    else { $how = 'nomatch' }
                }
            }
            if (-not $fill) {
                # fallback: unique left context only, accept a single punctuation char
                $lp = $left
                if ($lp.Length -gt 5) { $lp = $lp.Substring($lp.Length - 5) }
                if ($lp.Length -ge 4) {
                    $q = $pn.IndexOf($lp)
                    if ($q -ge 0 -and $pn.IndexOf($lp, $q + 1) -lt 0) {
                        $nxt = $pn.Substring($q + $lp.Length, [Math]::Min(2, $pn.Length - $q - $lp.Length))
                        if (@(0x3002, 0x3001, 0xFF0C, 0xFF1A, 0xFF1B, 0xFF09, 0x3011, 0x300D, 0x201D, 0xFF01, 0xFF1F, 0x00B7, 0x2026) -contains [int]$nxt[0]) { $fill = $nxt.Substring(0, 1); $how = 'punctL' }
                    }
                }
            }
            if (-not $fill) {
                $rp = $right
                if ($rp.Length -gt 5) { $rp = $rp.Substring(0, 5) }
                if ($rp.Length -ge 4) {
                    $q = $pn.IndexOf($rp)
                    if ($q -ge 1 -and $pn.IndexOf($rp, $q + 1) -lt 0) {
                        $prv = $pn.Substring($q - 1, 1)
                        if (@(0x3002, 0x3001, 0xFF0C, 0xFF1A, 0xFF1B, 0xFF09, 0x3011, 0x300D, 0x201D, 0xFF01, 0xFF1F, 0x00B7, 0x2026) -contains [int]$prv[0]) { $fill = $prv; $how = 'punctR' }
                    }
                }
            }
            $disp = '???'
            if ($fill) { $disp = $fill }
            [void]$list.Add(@{ Fill = $fill })
            [void]$report.Add(('L' + ($i + 1) + ' [' + $how + '] ...' + $left + '<' + $disp + '>' + $right + '...'))
            $idx = $k
        }
        $plan[$i] = $list
    }
    Log ('holes=' + $report.Count)
    [System.IO.File]::WriteAllText((Join-Path $dir '_fillreport.txt'), ($report -join "`r`n"), $utf8)

    $outLines = New-Object System.Collections.Generic.List[string]
    for ($i = 0; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if (-not $plan.ContainsKey($i)) { $outLines.Add($line); continue }
        $list = $plan[$i]
        $sb = New-Object System.Text.StringBuilder
        $pos = 0
        $m = 0
        while ($m -lt $list.Count) {
            $j = $line.IndexOf($REP, $pos)
            if ($j -lt 0) { break }
            $k = $j
            while ($k -lt $line.Length -and $line[$k] -eq $REP) { $k++ }
            if ($k -lt $line.Length -and $line[$k] -eq '?') { $k++ }
            if ($k -le $j) { $k = $j + 1 }
            [void]$sb.Append($line.Substring($pos, $j - $pos))
            $f = $list[$m].Fill
            if ($f) { [void]$sb.Append($f) } else { [void]$sb.Append($REP) }
            $pos = $k
            $m++
        }
        [void]$sb.Append($line.Substring($pos))
        $outLines.Add($sb.ToString())
    }
    $res = ($outLines -join "`r`n")
    [System.IO.File]::WriteAllText((Join-Path $dir '_repaired.tex'), $res, $utf8)
    Log ('done stillmark=' + (($outLines | Where-Object { $_.Contains([char]0xFFFD) }).Count))
}
catch {
    Log ('ERR: ' + ($_ | Out-String))
    Log ($_.ScriptStackTrace)
}
