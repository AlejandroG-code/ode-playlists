@echo off
setlocal
title Compilar Ode.exe standalone para Windows

set "SRC_DIR=%~dp0"
cd /d "%SRC_DIR%"

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.10+ requerido.
    pause
    exit /b 1
)

python -m pip install --upgrade pyinstaller PySide6 Pillow winrt-Windows.Media.Control winrt-Windows.Foundation
python -m PyInstaller --noconfirm --onefile --windowed ^
    --name Ode ^
    --icon "assets\ode.ico" ^
    --add-data "assets;assets" ^
    --hidden-import "winrt.windows.media.control" ^
    --hidden-import "winrt.windows.foundation" ^
    lilt\__main__.py

echo.
echo Listo! Tu ejecutable standalone esta en: dist\Ode.exe
pause
