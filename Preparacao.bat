@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Preparacao - ParaDeMula Downloader
color F0

set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "APP_MAIN=%PROJECT_DIR%\main.py"
set "SHORTCUT_PATH=%USERPROFILE%\Desktop\ParaDeMula Downloader.lnk"
set "ICON_PATH=%PROJECT_DIR%\docs\images\logo\logo.ico"
set "PY_CMD="
set "PYTHON_EXE="

echo ============================================================
echo        Preparacao automatica do ParaDeMula Downloader
echo ============================================================
echo.
echo Este processo tenta:
echo  - instalar Python se necessario
echo  - instalar FFmpeg se necessario
echo  - instalar as dependencias do projeto
echo  - ajustar o PATH do usuario
echo  - criar um atalho na area de trabalho
echo.

call :ensure_winget
call :ensure_python
if errorlevel 1 goto :fail

call :resolve_python_exe
if errorlevel 1 goto :fail

call :upgrade_pip
if errorlevel 1 goto :fail

call :install_requirements
if errorlevel 1 goto :fail

call :ensure_ffmpeg
if errorlevel 1 goto :fail

call :create_shortcut
if errorlevel 1 goto :fail

echo.
echo ============================================================
echo Preparacao concluida com sucesso.
echo Um atalho foi criado na area de trabalho.
echo Se quiser, voce ja pode abrir o app por la.
echo ============================================================
echo.
pause
exit /b 0

:ensure_winget
where winget >nul 2>&1
if %errorlevel%==0 (
    set "HAS_WINGET=1"
) else (
    set "HAS_WINGET=0"
)
exit /b 0

:ensure_python
echo [1/5] Verificando Python...

where py >nul 2>&1
if %errorlevel%==0 (
    set "PY_CMD=py -3"
    echo Python encontrado via launcher "py".
    exit /b 0
)

where python >nul 2>&1
if %errorlevel%==0 (
    set "PY_CMD=python"
    echo Python encontrado no PATH.
    exit /b 0
)

if "%HAS_WINGET%"=="1" (
    echo Python nao encontrado. Instalando via winget...
    winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements
    where py >nul 2>&1
    if %errorlevel%==0 (
        set "PY_CMD=py -3"
        echo Python instalado com sucesso.
        exit /b 0
    )
    where python >nul 2>&1
    if %errorlevel%==0 (
        set "PY_CMD=python"
        echo Python instalado com sucesso.
        exit /b 0
    )
)

echo ERRO: nao foi possivel localizar ou instalar o Python.
echo Instale o Python manualmente e execute este arquivo novamente.
exit /b 1

:upgrade_pip
echo [3/6] Preparando pip...
call %PY_CMD% -m ensurepip --upgrade >nul 2>&1
call %PY_CMD% -m pip install --upgrade pip
if errorlevel 1 (
    echo ERRO: nao foi possivel preparar o pip.
    exit /b 1
)
exit /b 0

:install_requirements
echo [4/6] Instalando dependencias do projeto...
cd /d "%PROJECT_DIR%"
call %PY_CMD% -m pip install -r requirements.txt
if errorlevel 1 (
    echo ERRO: falha ao instalar as dependencias.
    exit /b 1
)
exit /b 0

:ensure_ffmpeg
echo [5/6] Verificando FFmpeg...
where ffmpeg >nul 2>&1
if %errorlevel%==0 (
    echo FFmpeg ja esta disponivel no PATH.
    exit /b 0
)

if "%HAS_WINGET%"=="1" (
    echo FFmpeg nao encontrado. Instalando via winget...
    winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
)

where ffmpeg >nul 2>&1
if %errorlevel%==0 (
    echo FFmpeg instalado com sucesso.
    exit /b 0
)

for %%D in (
    "C:\ffmpeg\bin"
    "%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg*\bin"
    "%LOCALAPPDATA%\Programs\ffmpeg\bin"
    "%ProgramFiles%\ffmpeg\bin"
    "%ProgramFiles(x86)%\ffmpeg\bin"
) do (
    for /d %%P in (%%~D) do (
        if exist "%%~fP\ffmpeg.exe" (
            call :append_user_path "%%~fP"
            set "PATH=%%~fP;%PATH%"
        )
    )
)

where ffmpeg >nul 2>&1
if %errorlevel%==0 (
    echo FFmpeg encontrado e adicionado ao PATH do usuario.
    exit /b 0
)

echo ERRO: nao foi possivel localizar ou instalar o FFmpeg.
echo Instale manualmente e execute este arquivo novamente.
exit /b 1

:append_user_path
powershell -NoProfile -ExecutionPolicy Bypass -Command "$target='%~1'; $current=[Environment]::GetEnvironmentVariable('Path','User'); if ([string]::IsNullOrWhiteSpace($current)) { [Environment]::SetEnvironmentVariable('Path',$target,'User') } elseif ($current -notlike ('*' + $target + '*')) { [Environment]::SetEnvironmentVariable('Path', ($current + ';' + $target), 'User') }"
exit /b 0

:create_shortcut
echo [6/6] Criando atalho na area de trabalho...
if not exist "%APP_MAIN%" (
    echo ERRO: arquivo principal do aplicativo nao encontrado.
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$pythonExe='%PYTHON_EXE%'; if ([string]::IsNullOrWhiteSpace($pythonExe) -or -not (Test-Path $pythonExe)) { throw 'Python executavel nao encontrado.' }; $pythonw = Join-Path (Split-Path $pythonExe) 'pythonw.exe'; if (Test-Path $pythonw) { $pythonExe = $pythonw }; $iconPath='%ICON_PATH%'; if (-not (Test-Path $iconPath)) { $iconPath='%SystemRoot%\System32\shell32.dll,220' }; $WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%SHORTCUT_PATH%'); $Shortcut.TargetPath = $pythonExe; $Shortcut.Arguments = '\"%APP_MAIN%\"'; $Shortcut.WorkingDirectory = '%PROJECT_DIR%'; $Shortcut.IconLocation = $iconPath; $Shortcut.Save()"
if errorlevel 1 (
    echo ERRO: nao foi possivel criar o atalho na area de trabalho.
    exit /b 1
)
exit /b 0

:resolve_python_exe
for /f "usebackq delims=" %%I in (`call %PY_CMD% -c "import sys; print(sys.executable)"`) do set "PYTHON_EXE=%%I"
if not defined PYTHON_EXE (
    echo ERRO: nao foi possivel descobrir o executavel do Python.
    exit /b 1
)
exit /b 0

:fail
echo.
echo A preparacao nao foi concluida.
echo Corrija o erro mostrado acima e execute este arquivo novamente.
echo.
pause
exit /b 1
