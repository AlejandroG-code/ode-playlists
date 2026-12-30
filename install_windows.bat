@echo off
setlocal enabledelayedexpansion
title Instalador de Ode para Windows

echo ============================================
echo        Instalando Ode para Windows
echo ============================================
echo.

set "SRC_DIR=%~dp0"
set "INSTALL_DIR=%LOCALAPPDATA%\Ode"
set "APP_DIR=%INSTALL_DIR%\app"
set "VENV_DIR=%INSTALL_DIR%\venv"

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se encontro Python en tu PATH.
    echo Descargalo desde https://www.python.org/downloads/ y marca "Add Python to PATH".
    pause
    exit /b 1
)

echo [1/5] Copiando archivos a %APP_DIR% ...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if exist "%APP_DIR%" rmdir /s /q "%APP_DIR%"
mkdir "%APP_DIR%\lilt"
mkdir "%APP_DIR%\assets"
xcopy /e /i /y /q "%SRC_DIR%lilt" "%APP_DIR%\lilt" >nul
xcopy /e /i /y /q "%SRC_DIR%assets" "%APP_DIR%\assets" >nul

echo [2/5] Creando entorno virtual de Python...
if not exist "%VENV_DIR%\Scripts\pythonw.exe" (
    python -m venv "%VENV_DIR%"
)

echo [3/5] Instalando dependencias (PySide6, Pillow, Windows Media Control, Browser STT)...
"%VENV_DIR%\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
"%VENV_DIR%\Scripts\python.exe" -m pip install PySide6 Pillow winrt-Windows.Media.Control winrt-Windows.Foundation faster-whisper soundcard
if errorlevel 1 (
    echo [AVISO] Reintentando dependencias principales...
    "%VENV_DIR%\Scripts\python.exe" -m pip install PySide6 Pillow winrt-Windows.Media.Control winrt-Windows.Foundation
)

echo [4/5] Creando lanzador silencioso (sin ventana de consola)...
(
    echo Set WshShell = CreateObject^("WScript.Shell"^)
    echo WshShell.CurrentDirectory = "%APP_DIR%"
    echo args = ""
    echo For Each a In WScript.Arguments
    echo     args = args ^& " " ^& a
    echo Next
    echo WshShell.Run """%VENV_DIR%\Scripts\pythonw.exe"" -m lilt" ^& args, 0, False
) > "%INSTALL_DIR%\Ode.vbs"

echo [5/5] Creando accesos directos en Escritorio y Menu Inicio...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desk = [Environment]::GetFolderPath('Desktop'); " ^
  "$start = Join-Path ([Environment]::GetFolderPath('Programs')) 'Ode'; " ^
  "New-Item -ItemType Directory -Force -Path $start | Out-Null; " ^
  "$icon = '%APP_DIR%\assets\ode.ico'; " ^
  "$s1 = $ws.CreateShortcut((Join-Path $desk 'Ode.lnk')); " ^
  "$s1.TargetPath = 'wscript.exe'; $s1.Arguments = '\"%INSTALL_DIR%\Ode.vbs\"'; $s1.IconLocation = $icon; $s1.Description = 'Ode - Word-by-word lyrics'; $s1.Save(); " ^
  "$s2 = $ws.CreateShortcut((Join-Path $start 'Ode.lnk')); " ^
  "$s2.TargetPath = 'wscript.exe'; $s2.Arguments = '\"%INSTALL_DIR%\Ode.vbs\"'; $s2.IconLocation = $icon; $s2.Description = 'Ode - Word-by-word lyrics'; $s2.Save(); " ^
  "$s3 = $ws.CreateShortcut((Join-Path $start 'Ode (Isla Flotante).lnk')); " ^
  "$s3.TargetPath = 'wscript.exe'; $s3.Arguments = '\"%INSTALL_DIR%\Ode.vbs\" --island'; $s3.IconLocation = $icon; $s3.Description = 'Ode en modo Isla Flotante'; $s3.Save();"

echo.
echo ============================================
echo   Ode instalado correctamente en Windows!
echo   Ya tienes el icono en tu Escritorio y
echo   en el Menu Inicio (sin ventana de consola).
echo ============================================
echo.
pause
