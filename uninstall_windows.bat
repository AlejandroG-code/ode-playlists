@echo off
title Desinstalador de Ode para Windows

echo Eliminando Ode y sus accesos directos...
if exist "%LOCALAPPDATA%\Ode" rmdir /s /q "%LOCALAPPDATA%\Ode"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Ode.lnk'; " ^
  "if (Test-Path $desk) { Remove-Item -Force $desk }; " ^
  "$start = Join-Path ([Environment]::GetFolderPath('Programs')) 'Ode'; " ^
  "if (Test-Path $start) { Remove-Item -Recurse -Force $start };"

echo Listo! Ode ha sido desinstalado.
pause
