@echo off
setlocal
title Compilar OdeSetup.exe para Windows

set "SRC_DIR=%~dp0"
cd /d "%SRC_DIR%"

echo ============================================
echo    Compilando Ode.exe + OdeSetup.exe
echo ============================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Necesitas Python 3.10+ en Windows para compilar el instalador.
    pause
    exit /b 1
)

echo [1/3] Instalando dependencias de compilacion...
python -m pip install --upgrade pyinstaller PySide6 Pillow winrt-Windows.Media.Control winrt-Windows.Foundation

echo [2/3] Compilando dist\Ode.exe (standalone, sin consola)...
python -m PyInstaller --noconfirm --onefile --windowed ^
    --name Ode ^
    --icon "assets\ode.ico" ^
    --add-data "assets;assets" ^
    --hidden-import "winrt.windows.media.control" ^
    --hidden-import "winrt.windows.foundation" ^
    lilt\__main__.py

if not exist "dist\Ode.exe" (
    echo [ERROR] No se pudo generar dist\Ode.exe.
    pause
    exit /b 1
)

echo [3/3] Generando instalador dist\OdeSetup.exe ...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if defined ISCC (
    "%ISCC%" "windows\OdeSetup.iss"
    echo.
    echo ============================================
    echo   LISTO! Instalador Inno Setup creado en:
    echo   dist\OdeSetup.exe
    echo ============================================
) else (
    echo [INFO] Inno Setup 6 no detectado. Usando IExpress integrado de Windows...
    (
        echo [Version]
        echo Class=IEXPRESS
        echo SEDVersion=3
        echo [Options]
        echo PackagePurpose=InstallApp
        echo ShowInstallProgramWindow=0
        echo HideExtractAnimation=0
        echo UseLongFileName=1
        echo InsideCompressed=0
        echo CAB_FixedSize=0
        echo CAB_ResvCodeSigning=0
        echo RebootMode=N
        echo InstallPrompt=Deseas instalar Ode?
        echo DisplayLicense=
        echo FinishMessage=Ode se ha instalado correctamente!
        echo TargetName=%SRC_DIR%dist\OdeSetup.exe
        echo FriendlyName=Instalador de Ode
        echo AppLaunched=cmd.exe /c install_exe.bat
        echo PostInstallCmd=^<None^>
        echo AdminQuietInstCmd=
        echo UserQuietInstCmd=
        echo SourceFiles=SourceFiles
        echo [Strings]
        echo FILE0="Ode.exe"
        echo FILE1="ode.ico"
        echo FILE2="install_exe.bat"
        echo [SourceFiles]
        echo SourceFiles0=%SRC_DIR%dist\
        echo SourceFiles1=%SRC_DIR%assets\
        echo SourceFiles2=%SRC_DIR%windows\
        echo [SourceFiles0]
        echo %%FILE0%%=
        echo [SourceFiles1]
        echo %%FILE1%%=
        echo [SourceFiles2]
        echo %%FILE2%%=
    ) > "%SRC_DIR%windows\ode_iexpress.sed"
    iexpress /N "%SRC_DIR%windows\ode_iexpress.sed"
    del /f /q "%SRC_DIR%windows\ode_iexpress.sed" >nul 2>&1
    echo.
    echo ============================================
    echo   LISTO! Instalador creado en:
    echo   dist\OdeSetup.exe
    echo ============================================
)
echo.
pause
