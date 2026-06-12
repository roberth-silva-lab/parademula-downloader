param(
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "..")
$AppName = "ParaDeMula Downloader"
$DistAppDir = Join-Path $ProjectRoot "dist\$AppName"
$IconPath = Join-Path $ProjectRoot "docs\images\logo\logo.ico"
$MainPath = Join-Path $ProjectRoot "main.py"
$InstallerScript = Join-Path $ProjectRoot "installer\ParaDeMulaDownloader.iss"

function Resolve-CommandPath {
    param([string]$Name)

    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }
    return $null
}

Set-Location $ProjectRoot

Write-Host "==> Verificando PyInstaller..."
python -m PyInstaller --version | Out-Null

Write-Host "==> Limpando build anterior..."
if (Test-Path -LiteralPath (Join-Path $ProjectRoot "build")) {
    Remove-Item -LiteralPath (Join-Path $ProjectRoot "build") -Recurse -Force
}
if (Test-Path -LiteralPath (Join-Path $ProjectRoot "dist")) {
    Remove-Item -LiteralPath (Join-Path $ProjectRoot "dist") -Recurse -Force
}

Write-Host "==> Gerando executavel..."
python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name "$AppName" `
    --icon "$IconPath" `
    --add-data "docs;docs" `
    --hidden-import "PIL._tkinter_finder" `
    "$MainPath"

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller falhou com codigo $LASTEXITCODE."
}

if (-not (Test-Path -LiteralPath $DistAppDir)) {
    throw "Diretorio do aplicativo nao foi gerado: $DistAppDir"
}

Write-Host "==> Copiando FFmpeg para o pacote..."
$ffmpeg = Resolve-CommandPath "ffmpeg.exe"
$ffprobe = Resolve-CommandPath "ffprobe.exe"
if ($ffmpeg -and $ffprobe) {
    Copy-Item -LiteralPath $ffmpeg -Destination (Join-Path $DistAppDir "ffmpeg.exe") -Force
    Copy-Item -LiteralPath $ffprobe -Destination (Join-Path $DistAppDir "ffprobe.exe") -Force
    Write-Host "FFmpeg incluido no dist."
} else {
    Write-Warning "FFmpeg/FFprobe nao encontrados no PATH. O app ainda pode depender de FFmpeg instalado na maquina."
}

if ($SkipInstaller) {
    Write-Host "==> Build do executavel concluido: $DistAppDir"
    exit 0
}

Write-Host "==> Procurando Inno Setup..."
$iscc = Resolve-CommandPath "iscc.exe"
if (-not $iscc) {
    $commonPaths = @(
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
    )
    foreach ($path in $commonPaths) {
        if (Test-Path -LiteralPath $path) {
            $iscc = $path
            break
        }
    }
}

if (-not $iscc) {
    Write-Warning "Inno Setup nao encontrado. Instale o Inno Setup 6 para gerar o instalador .exe."
    Write-Host "Executavel gerado em: $DistAppDir"
    exit 0
}

Write-Host "==> Gerando instalador..."
& $iscc $InstallerScript

Write-Host "==> Release concluida."
Write-Host "Dist: $DistAppDir"
Write-Host "Installer: $(Join-Path $ProjectRoot 'release')"
