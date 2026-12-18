Set-Location (Split-Path -Path $PSScriptRoot -Parent)
$mpi = 'C:\Program Files\Microsoft MPI\Bin\mpiexec.exe'
$out = @()
$out += (& $mpi -n 4 .\bin\poisson_mpi.exe 80 80 1e-8 solution_mpi_80_p4.vtk 2>&1 | Out-String)
$out += '=== vtk ==='
$out += ((Get-ChildItem -File -Filter '*.vtk' | ForEach-Object { $_.Name + ' ' + $_.Length }) -join ' | ')

function FirstNums($p) {
    $r = New-Object System.Collections.ArrayList
    foreach ($line in (Get-Content -LiteralPath $p)) {
        $t = ($line -split '\s+') | Where-Object { $_ -ne '' } | Select-Object -First 1
        $v = 0.0
        if ($null -ne $t -and [double]::TryParse($t, [System.Globalization.NumberStyles]::Float,
                [System.Globalization.CultureInfo]::InvariantCulture, [ref]$v)) {
            [void]$r.Add($v)
        } else { [void]$r.Add(0.0) }
    }
    return $r
}

$a = FirstNums 'solution_seq_80.vtk'
$b = FirstNums 'solution_mpi_80_p4.vtk'
$out += 'lines seq=' + $a.Count + ' mpi=' + $b.Count
$m = 0.0
$n = [Math]::Min($a.Count, $b.Count)
for ($i = 0; $i -lt $n; $i++) {
    $d = [Math]::Abs($a[$i] - $b[$i])
    if ($d -gt $m) { $m = $d }
}
$out += 'maxdiff=' + $m.ToString('E6')
$out | Set-Content -LiteralPath 'docs\_diff.txt' -Encoding utf8
