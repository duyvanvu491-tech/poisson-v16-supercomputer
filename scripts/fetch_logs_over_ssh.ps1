<#
.SYNOPSIS
    Скачивание логов Polus через ssh (без scp/sftp).

.DESCRIPTION
    На части машин scp/sftp «зависает» после аутентификации, а обычный
    `ssh <команда>` работает. Поэтому файлы берутся так: на кластере каждый
    файл кодируется в base64 (`base64 -w0`), вывод одной ssh-сессией
    складывается в буфер, локально декодируется обратно в байты.

    base64 выбран потому, что вывод ssh идёт через консоль Windows: текст
    там может быть перекодирован (CP1251/UTF-8, CRLF), а base64 — чистый
    ASCII, поэтому файл восстанавливается побайтово.

    Соединение нестабильно (иногда ssh возвращает 255), поэтому каждая
    попытка повторяется.

.PARAMETER Remote
    user@host кластера. По умолчанию — учебный аккаунт Polus.

.PARAMETER Key
    Путь к приватному ключу.

.PARAMETER Dir
    Каталог на кластере относительно ~ (по умолчанию poisson_v16/logs).

.PARAMETER Pattern
    Маска файлов внутри каталога (по умолчанию *.out и *.err).

.PARAMETER Local
    Куда писать локально (по умолчанию logs/ или logs_extra/ — по имени Dir).

.PARAMETER Attempts
    Число попыток ssh на один вызов.

.EXAMPLE
    powershell -File scripts/fetch_logs_over_ssh.ps1
    powershell -File scripts/fetch_logs_over_ssh.ps1 -Dir poisson_v16/logs_extra -Local logs_extra
#>
[CmdletBinding()]
param(
    [string]$Remote = 'edu-cmc-skmodel26-601-04@polus.hpc.cs.msu.ru',
    [string]$Key = (Join-Path $env:USERPROFILE '.ssh\id_ed25519_skmodel'),
    [string]$Dir = 'poisson_v16/logs',
    [string[]]$Pattern = @('*.out', '*.err'),
    [string]$Local = '',
    [int]$Attempts = 6
)

# Не 'Stop': ssh пишет предупреждения в stderr, и PowerShell превращает их в
# прерывающую ошибку NativeCommandError. Ошибки проверяем по $LASTEXITCODE.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
if (-not $Local) {
    $Local = if ($Dir -match 'logs_extra') { 'logs_extra' } else { 'logs' }
}
$dest = Join-Path $root $Local
New-Item -ItemType Directory -Force -Path $dest | Out-Null

# Команда для удалённой стороны: печатаем маркер и base64 каждого файла.
# ВАЖНО: строка собирается из ОДИНАРНЫХ кавычек — в двойных PowerShell съел бы
# `$f` как свою (пустую) переменную, и на кластер ушёл бы `base64 -w0` без файла.
$masks = ($Pattern -join ' ')
$remoteCmd = 'cd ' + $Dir + ' && for f in ' + $masks +
             '; do echo ---BEGIN:$f---; base64 -w0 $f; echo; done'

$buffer = $null
for ($i = 1; $i -le $Attempts; $i++) {
    Write-Host ("ssh attempt {0}/{1} ..." -f $i, $Attempts) -NoNewline
    $buffer = & ssh -i $Key -o BatchMode=yes -o ConnectTimeout=25 `
        -o ServerAliveInterval=15 -o ServerAliveCountMax=1 $Remote $remoteCmd 2>$null
    if ($LASTEXITCODE -eq 0 -and $buffer) {
        Write-Host ' ok'
        break
    }
    Write-Host (" fail (exit {0})" -f $LASTEXITCODE)
    $buffer = $null
    Start-Sleep -Seconds 5
}
if (-not $buffer) {
    Write-Error "не удалось получить список файлов из $Dir за $Attempts попыток"
    exit 1
}

# Разбор: строки между маркерами — это base64 одного файла.
$files = [ordered]@{}
$name = $null
$acc = New-Object System.Text.StringBuilder
foreach ($line in $buffer) {
    if ($line -match '^---BEGIN:(.+)---$') {
        if ($name) { $files[$name] = $acc.ToString() }
        $name = $Matches[1]
        $acc = New-Object System.Text.StringBuilder
    } elseif ($name) {
        [void]$acc.Append($line.Trim())
    }
}
if ($name) { $files[$name] = $acc.ToString() }

$ok = 0
foreach ($n in $files.Keys) {
    $b64 = $files[$n]
    if (-not $b64) {
        # Пустой .err — это норма: stderr задания пуст. Пишем ровно 0 байт:
        # Set-Content -Encoding utf8 добавил бы BOM, и проверка logs приняла бы
        # такой файл за «в .err есть текст».
        [System.IO.File]::WriteAllBytes((Join-Path $dest $n), [byte[]]@())
        Write-Host ("     {0,-32} 0 байт (пусто)" -f $n)
        $ok++
        continue
    }
    try {
        $bytes = [System.Convert]::FromBase64String($b64)
    } catch {
        Write-Warning ("{0}: base64 повреждён, файл пропущен" -f $n)
        continue
    }
    [System.IO.File]::WriteAllBytes((Join-Path $dest $n), $bytes)
    Write-Host ("     {0,-32} {1} байт" -f $n, $bytes.Length)
    $ok++
}

Write-Host ("Скачано: {0} из {1} --> {2}" -f $ok, $files.Count, $dest)
if ($ok -eq 0) { exit 1 }
