<#
.SYNOPSIS
Instala dependências do motor de edição automatizada de vídeos curtos no Windows.

.DESCRIPTION
1. Verifica/instala Python 3.12 e FFmpeg via winget.
2. Cria um ambiente virtual isolado (.venv) dentro da pasta scripts/.
3. Instala faster-whisper, auto-editor e edge-tts.
4. Executa o diagnóstico `video_pipeline.py doctor`.
#>

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvDir = Join-Path $ScriptDir ".venv"
$ReqFile = Join-Path $ScriptDir "requirements.txt"

function Find-PythonExe {
    $cmd = Get-Command py -ErrorAction SilentlyContinue
    if ($cmd) { return "py" }
    $candidates = @(
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
        "C:\Program Files\Python312\python.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    return $null
}

Write-Host "==> 1/4 Verificando Python..." -ForegroundColor Cyan
$pyExe = Find-PythonExe
if (-not $pyExe) {
    Write-Host "Instalando Python 3.12 via winget..." -ForegroundColor Yellow
    winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
    $pyExe = Find-PythonExe
}

Write-Host "==> 2/4 Verificando FFmpeg..." -ForegroundColor Cyan
$chocoFfmpegBin = "C:\ProgramData\chocolatey\lib\ffmpeg\tools\ffmpeg\bin"
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Test-Path (Join-Path $chocoFfmpegBin "ffmpeg.exe"))) {
    $env:Path = "$chocoFfmpegBin;$env:Path"
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host "Instalando FFmpeg (Gyan.FFmpeg) via winget..." -ForegroundColor Yellow
    winget install --id Gyan.FFmpeg -e --source winget --accept-package-agreements --accept-source-agreements
    Write-Host "Feche e reabra o terminal se o FFmpeg não aparecer no PATH imediatamente." -ForegroundColor Yellow
}

if (-not $pyExe) {
    Write-Host "Python instalado! Feche e reabra o PowerShell e rode este script novamente para concluir a criação do .venv." -ForegroundColor Yellow
    exit 0
}

Write-Host "==> 3/4 Criando ambiente virtual (.venv) e instalando pacotes..." -ForegroundColor Cyan
if (-not (Test-Path $VenvDir)) {
    if ($pyExe -eq "py") {
        & py -3 -m venv $VenvDir
    } else {
        & $pyExe -m venv $VenvDir
    }
}

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r $ReqFile

Write-Host "==> 4/4 Executando diagnóstico e testes..." -ForegroundColor Cyan
& $VenvPython (Join-Path $ScriptDir "video_pipeline.py") doctor
& $VenvPython -m unittest discover -s (Join-Path $ScriptDir "tests") -v
Write-Host "`nSetup concluído! Use '$VenvPython' para executar video_pipeline.py." -ForegroundColor Green
