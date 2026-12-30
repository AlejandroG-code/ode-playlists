@echo off
setlocal
set "DST=%LOCALAPPDATA%\Ode"
if not exist "%DST%\assets" mkdir "%DST%\assets"
copy /y "Ode.exe" "%DST%\Ode.exe" >nul
copy /y "ode.ico" "%DST%\assets\ode.ico" >nul

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desk = [Environment]::GetFolderPath('Desktop'); " ^
  "$start = Join-Path ([Environment]::GetFolderPath('Programs')) 'Ode'; " ^
  "New-Item -ItemType Directory -Force -Path $start | Out-Null; " ^
  "$exe = '%DST%\Ode.exe'; $icon = '%DST%\assets\ode.ico'; " ^
  "$s1 = $ws.CreateShortcut((Join-Path $desk 'Ode.lnk')); $s1.TargetPath = $exe; $s1.IconLocation = $icon; $s1.Save(); " ^
  "$s2 = $ws.CreateShortcut((Join-Path $start 'Ode.lnk')); $s2.TargetPath = $exe; $s2.IconLocation = $icon; $s2.Save(); " ^
  "$s3 = $ws.CreateShortcut((Join-Path $start 'Ode (Isla Flotante).lnk')); $s3.TargetPath = $exe; $s3.Arguments = '--island'; $s3.IconLocation = $icon; $s3.Save();"
