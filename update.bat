@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
echo ============================================
echo   Updating EdgeLab (no rebuild needed)
echo ============================================
if not exist "%~dp0edgelab\__init__.py" goto nocode

rem 1) The copy that is RUNNING right now is the one you use: update that one.
set "TARGET="
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "$p = Get-Process EdgeLab -ErrorAction SilentlyContinue | Where-Object { $_.Path } | Select-Object -First 1; if ($p) { Split-Path $p.Path }"`) do set "TARGET=%%P"
if defined TARGET echo Found the running EdgeLab in: !TARGET!

rem 2) Otherwise pick the copy that HAS your data (largest database) among the usual places.
if not defined TARGET (
  set "BEST=" & set "BESTSIZE=0"
  for %%D in ("%~dp0dist\EdgeLab" "%~dp0..\dist\EdgeLab" "%~dp0..\edgelab\dist\EdgeLab" "C:\EdgeLab" "%USERPROFILE%\EdgeLab" "%USERPROFILE%\Downloads\edgelab\dist\EdgeLab") do (
    if exist "%%~fD\EdgeLab.exe" (
      set "SZ=0"
      if exist "%%~fD\data\edgelab.db" for /f %%M in ('powershell -NoProfile -Command "[math]::Round((Get-Item -LiteralPath '%%~fD\data\edgelab.db').Length/1MB)"') do set "SZ=%%M"
      echo   candidate: %%~fD  ^(database !SZ! MB^)
      if !SZ! GEQ !BESTSIZE! ( set "BEST=%%~fD" & set "BESTSIZE=!SZ!" )
    )
  )
  set "TARGET=!BEST!"
)
if not defined TARGET (
  echo Couldn't find an installed EdgeLab.
  set /p "TARGET=Folder where your EdgeLab.exe lives (for example C:\EdgeLab): "
)
if not exist "%TARGET%\EdgeLab.exe" goto notfound
if not exist "%TARGET%\app\edgelab\__init__.py" goto oldbuild

set "MB=0"
if exist "%TARGET%\data\edgelab.db" for /f %%M in ('powershell -NoProfile -Command "[math]::Round((Get-Item -LiteralPath '%TARGET%\data\edgelab.db').Length/1MB)"') do set "MB=%%M"
echo.
echo Will update:  %TARGET%
echo Its database: %TARGET%\data\edgelab.db  (about !MB! MB)
choice /M "Is this the EdgeLab you use"
if errorlevel 2 (
  set /p "TARGET=Then type the folder where your EdgeLab.exe lives: "
  if not exist "!TARGET!\EdgeLab.exe" goto notfound
  if not exist "!TARGET!\app\edgelab\__init__.py" goto oldbuild
)

tasklist /FI "IMAGENAME eq EdgeLab.exe" 2>nul | find /I "EdgeLab.exe" >nul
if not errorlevel 1 (
  echo Stopping EdgeLab...
  taskkill /F /IM EdgeLab.exe >nul 2>nul
  timeout /t 3 /nobreak >nul
)

echo Copying the new code (your data folder is never touched)...
robocopy "%~dp0edgelab" "%TARGET%\app\edgelab" /MIR /XD __pycache__ /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto failed
copy /y "%~dp0README.md" "%TARGET%\" >nul 2>nul
copy /y "%~dp0update.bat" "%TARGET%\" >nul 2>nul

echo Starting EdgeLab...
start "" /D "%TARGET%" "%TARGET%\EdgeLab.exe"
echo.
echo Done. If you use Claude Desktop, restart it so it reconnects.
timeout /t 8 >nul
exit /b 0

:notfound
echo EdgeLab.exe isn't in that folder. Nothing was changed.
pause
exit /b 1

:oldbuild
echo That copy of EdgeLab was built before no-rebuild updates existed.
echo Run build_exe.bat once; after that, update.bat is all you need. Nothing was changed.
pause
exit /b 1

:nocode
echo Run update.bat from the folder where you unzipped the update (it contains an "edgelab" folder).
pause
exit /b 1

:failed
echo Copying failed. Close anything using the EdgeLab folder and try again.
pause
exit /b 1
