<#
.SYNOPSIS
    Ожидание серии C (16/32 нити) на Polus и автоматическая сборка отчёта.

.DESCRIPTION
    Задания серии C ставятся через `mpisubmit.pl -p 4 -t 16/32` и стоят в PEND,
    пока в LSF не освободятся 4 узла (`Not enough hosts to meet the job's
    spanning requirement`). Скрипт периодически опрашивает `bjobs -a`, ждёт,
    пока все задания серии C перейдут в DONE (или EXIT) и на кластере появятся
    файлы `logs/stage1_omp_{400_t16,800_t16,800_t32}.{out,err}`, после чего:

      1. скачивает логи по ssh (`fetch_logs_over_ssh.ps1`, без scp/sftp);
      2. проверяет их (`check_logs.py`);
      3. с ключом -AutoBuild пересобирает табл. 1-4, рис. 1, PDF и zip.

    Задания НЕ снимаются (`bkill`): они стартуют сами. Ctrl+C останавливает
    только ожидание — задания остаются в очереди LSF.

.PARAMETER IntervalSeconds
    Пауза между опросами очереди (по умолчанию 180 с).

.PARAMETER MaxHours
    Сколько часов ждать, прежде чем выйти с кодом 2 (по умолчанию 12).

.PARAMETER JobIds
    ID заданий серии C. По умолчанию — оба набора: 1621235-1621237 (первая
    постановка) и 1621259-1621261 (повторная перед сдачей).

.PARAMETER AutoBuild
    После успешной проверки логов пересобрать таблицы, рисунки, PDF и zip.

.PARAMETER LogFile
    Файл журнала ожидания (по умолчанию logs/wait_series_c.log).
    Он не попадает в итоговый zip: туда идут только logs/stage1_*.

.EXAMPLE
    powershell -File scripts/wait_series_c.ps1
    powershell -File scripts/wait_series_c.ps1 -AutoBuild -IntervalSeconds 120

.NOTES
    Вывод ssh на этой машине нестабилен (иногда `Connection closed by ...`),
    поэтому каждый опрос повторяется; ошибки проверяются по $LASTEXITCODE.
#>
[CmdletBinding()]
param(
    [string]$Remote = 'edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru',
    [string]$Key = (Join-Path $env:USERPROFILE '.ssh\id_ed25519_skmodel'),
    [int]$IntervalSeconds = 180,
    # double, а не int: при отладке удобно задавать доли часа (-MaxHours 0.05).
    [double]$MaxHours = 12,
    [string[]]$JobIds = @('1621235', '1621236', '1621237', '1621259', '1621260', '1621261'),
    [int]$Attempts = 2,
    [switch]$AutoBuild,
    [string]$LogFile = ''
)

# Не 'Stop': ssh пишет предупреждения в stderr, PowerShell превращает их в
# прерывающую ошибку NativeCommandError. Ошибки проверяем по $LASTEXITCODE.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not $LogFile) { $LogFile = Join-Path $root 'logs\wait_series_c.log' }
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $LogFile) | Out-Null

function Write-Log {
    param([string]$Message)
    $line = '[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -LiteralPath $LogFile -Value $line -Encoding utf8
}

# Один опрос: состояние нужных заданий + наличие трёх логов серии C на кластере.
$ids = $JobIds -join '|'
# ВАЖНО: в удалённой команде нельзя использовать двойные кавычки — Windows-ssh
# передаёт аргументы через argv и двойные кавычки теряются (bash получает
# `grep -E ^ *(1621...)` и падает с syntax error near unexpected token `(').
# Поэтому только одинарные кавычки (в PowerShell внутри '...' пишутся как ''),
# а секции разделяются маркерами ===HOSTS===/===FILES===/===END===.
$remoteCmd = 'bjobs -a | grep -E ''^ *(' + $ids + ') '' | awk ''{print $1, $3}''; ' +
             'echo ===HOSTS===; bhosts | awk ''$1 ~ /^polus-c[0-9]+$/ {print $1, $2}''; ' +
             'echo ===FILES===; for f in logs/stage1_omp_400_t16.out logs/stage1_omp_800_t16.out ' +
             'logs/stage1_omp_800_t32.out; do [ -f $f ] && echo $f; done; echo ===END==='

function Invoke-Remote {
    # Start-Job здесь не годится: Stop-Job не останавливает дочерний ssh, и
    # Receive-Job продолжает ждать. Проще дать самому ssh оборвать мёртвое
    # соединение: ServerAliveInterval=8 + ServerAliveCountMax=1 → ~8-16 с.
    param([string]$Command)
    return & ssh -i $Key -o BatchMode=yes -o ConnectTimeout=10 `
        -o ServerAliveInterval=8 -o ServerAliveCountMax=1 $Remote $Command 2>$null
}

function Get-QueueSnapshot {
    for ($i = 1; $i -le $Attempts; $i++) {
        $out = Invoke-Remote -Command $remoteCmd
        if ($out) { return $out }
        Start-Sleep -Seconds 5
    }
    return $null
}

$doneStates = @('DONE', 'EXIT')
$deadline = (Get-Date).AddHours($MaxHours)
Write-Log ("ожидание серии C: задания {0}; опрос каждые {1} с, лимит {2} ч; журнал {3}" -f
           ($JobIds -join ', '), $IntervalSeconds, $MaxHours, $LogFile)

$finished = $false
while ((Get-Date) -lt $deadline) {
    $snapshot = Get-QueueSnapshot
    if (-not $snapshot) {
        Write-Log 'ssh недоступен (все попытки неудачны) — продолжаю ждать'
        Start-Sleep -Seconds $IntervalSeconds
        continue
    }

    $stat = @{}
    $hosts = @()
    $files = @()
    # Разбор по секциям: JOB (bjobs) → HOST (bhosts) → FILE (наличие логов).
    $section = 'JOB'
    foreach ($line in $snapshot) {
        $t = ([string]$line).Trim()
        if (-not $t) { continue }
        if ($t -eq '===HOSTS===') { $section = 'HOST'; continue }
        if ($t -eq '===FILES===') { $section = 'FILE'; continue }
        if ($t -eq '===END===') { break }
        switch ($section) {
            'JOB'  { if ($t -match '^(\d+) (\S+)') { $stat[$Matches[1]] = $Matches[2] } }
            'HOST' {
                # Имя узла обрезаем до polus-cN: полное — polus-c2-ib.bmc.hpc.cs.msu.ru.
                if ($t -match '^(\S+) (\S+)') {
                    $hosts += ('{0}:{1}' -f ($Matches[1] -replace '-ib\..*$', ''), $Matches[2])
                }
            }
            'FILE' { $files += $t }
        }
    }

    # Все найденные задания должны быть завершены, и все три лога — на месте:
    # только тогда файлы гарантированно дописаны и их можно качать.
    $alive = @($stat.Keys | Where-Object { $stat[$_] -notin $doneStates })
    $brief = @($stat.Keys | Sort-Object | ForEach-Object { '{0}:{1}' -f $_, $stat[$_] }) -join ' '
    if (-not $brief) { $brief = 'заданий в bjobs нет' }
    # Состояние узлов печатаем рядом: серии C нужны четыре узла в ok и открытыми,
    # по этой строке видно, приблизилась ли очередь к старту.
    $hostLine = ''
    if ($hosts.Count -gt 0) { $hostLine = '; узлы: ' + ($hosts -join ' ') }
    Write-Log ("состояние: {0}; логи на кластере: {1}/3{2}" -f $brief, $files.Count, $hostLine)

    if ($stat.Count -gt 0 -and $alive.Count -eq 0 -and $files.Count -ge 3) {
        $finished = $true
        break
    }
    Start-Sleep -Seconds $IntervalSeconds
}

if (-not $finished) {
    Write-Log 'таймаут: серия C ещё не завершилась. Задания НЕ снимаем (bkill не нужен),'
    Write-Log 'они стартуют сами; просто запустите ожидание ещё раз.'
    exit 2
}

Write-Log 'серия C завершилась — скачиваю логи (ssh + base64)'
# fetch_logs_over_ssh.ps1 сам повторяет попытки; ssh там обрывает мёртвое
# соединение по ServerAliveCountMax, поэтому отдельный таймаут не нужен.
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'fetch_logs_over_ssh.ps1')
$needFiles = @('logs\stage1_omp_400_t16.out', 'logs\stage1_omp_800_t16.out', 'logs\stage1_omp_800_t32.out')
$missing = @($needFiles | Where-Object { -not (Test-Path (Join-Path $root $_)) })
if ($missing.Count -gt 0) {
    Write-Log ("fetch: не скачаны файлы {0} — повторите запуск позже" -f ($missing -join ', '))
    exit 3
}

Write-Log 'проверка зачётного комплекта (check_logs.py)'
& python (Join-Path $PSScriptRoot 'check_logs.py')
$checkCode = $LASTEXITCODE
Write-Log ("check_logs.py: код {0}" -f $checkCode)
if ($checkCode -ne 0) {
    Write-Log 'проверка не прошла: отчёт и zip не трогаю, разберитесь с логами'
    exit 4
}

if ($AutoBuild) {
    Write-Log 'пересборка отчёта: табл. 1-4, рис. 1, PDF'
    & python (Join-Path $PSScriptRoot 'build_report_latex.py')
    Write-Log ("build_report_latex.py: код {0}" -f $LASTEXITCODE)
    Write-Log 'пересборка итогового zip'
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'make_zip.ps1')
    Write-Log ("make_zip.ps1: код {0}" -f $LASTEXITCODE)
}

Write-Log 'готово: серия C вошла в зачётный комплект'
exit 0
