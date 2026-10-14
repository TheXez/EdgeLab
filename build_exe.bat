@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo   Building EdgeLab.exe
echo ============================================

rem Find a real Python 3.10+: py launcher, PATH, then standard install folders.
rem (Asking Python for its own path also skips the Microsoft Store placeholder.)
set "PYEXE="
for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if not defined PYEXE for /f "delims=" %%P in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
if not defined PYEXE for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PYEXE=%%D\python.exe"
if not defined PYEXE for /d %%D in ("%ProgramFiles%\Python3*") do if exist "%%D\python.exe" set "PYEXE=%%D\python.exe"
if not defined PYEXE goto nopython
"%PYEXE%" -c "import sys;sys.exit(0 if sys.version_info>=(3,10) else 1)"
if errorlevel 1 goto oldpython
echo Using Python: %PYEXE%

rem A running EdgeLab (the app, or the copy Claude Desktop starts) locks its files, and the build
rem can't replace them ("Access is denied ... VCRUNTIME140.dll"). Offer to close it first.
tasklist /FI "IMAGENAME eq EdgeLab.exe" 2>nul | find /I "EdgeLab.exe" >nul
if not errorlevel 1 (
  echo.
  echo EdgeLab is running ^(the app itself, or the copy Claude Desktop keeps open^).
  echo It has to be closed before rebuilding. Your data is safe.
  choice /M "Close EdgeLab now"
  if errorlevel 2 goto failed
  taskkill /F /IM EdgeLab.exe >nul 2>nul
  timeout /t 3 /nobreak >nul
  tasklist /FI "IMAGENAME eq EdgeLab.exe" 2>nul | find /I "EdgeLab.exe" >nul
  if not errorlevel 1 goto stillrunning
  echo Closed. If you use Claude Desktop, restart it after the build so it reconnects.
)

if not exist ".venv-build\Scripts\activate.bat" "%PYEXE%" -m venv .venv-build
if errorlevel 1 goto failed
call ".venv-build\Scripts\activate.bat"
python -m pip install --upgrade pip -q
pip install -r requirements.txt pyinstaller -q
if errorlevel 1 goto failed

echo Running tests...
python -m unittest discover tests
if errorlevel 1 goto failed

rem PyInstaller wipes dist\EdgeLab on rebuild; keep the database and config safe.
if exist "dist\EdgeLab\data" (
  if exist "_data_backup" rmdir /s /q "_data_backup"
  move "dist\EdgeLab\data" "_data_backup" >nul
)
if exist "dist\EdgeLab\config.json" copy /y "dist\EdgeLab\config.json" "_config_backup.json" >nul

echo Packaging (takes a few minutes)...
pyinstaller --noconfirm --onedir --console --name EdgeLab ^
  --hidden-import mcp.server.mcpserver --hidden-import mcp.server.fastmcp ^
  --collect-submodules mcp.server --exclude-module mcp.cli ^
  --collect-submodules websockets --collect-submodules edgelab ^
  --hidden-import pystray._win32 ^
  --exclude-module scipy --exclude-module matplotlib ^
  --exclude-module lxml --exclude-module kiwisolver --exclude-module tkinter ^
  --exclude-module IPython --exclude-module pytest ^
  edgelab_main.py
if errorlevel 1 goto failed

copy /y README.md dist\EdgeLab\ >nul
copy /y update.bat dist\EdgeLab\ >nul 2>nul
rem EdgeLab's code lives next to the exe, so future updates only replace this folder (update.bat).
robocopy edgelab dist\EdgeLab\app\edgelab /MIR /XD __pycache__ /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 goto failed
if exist "_data_backup" move "_data_backup" "dist\EdgeLab\data" >nul
if exist "_config_backup.json" move /y "_config_backup.json" "dist\EdgeLab\config.json" >nul
echo.
echo Done:  %cd%\dist\EdgeLab\EdgeLab.exe
echo Move the whole dist\EdgeLab folder wherever you like and double-click EdgeLab.exe.
pause
exit /b 0

:nopython
echo No Python found. Python 3.10+ is needed to BUILD the exe (not to run it).
echo.
echo  1. Install it from https://www.python.org/downloads/
echo  2. On the FIRST installer screen, tick "Add python.exe to PATH"
echo  3. Close this window and double-click build_exe.bat again
pause
exit /b 1

:oldpython
echo Found Python at %PYEXE% but it is older than 3.10.
echo Install a newer version from https://www.python.org/downloads/ and run this again.
pause
exit /b 1

:stillrunning
echo EdgeLab is still running. Open Task Manager (Ctrl+Shift+Esc), end every "EdgeLab" process,
echo then run build_exe.bat again.
pause
exit /b 1

:failed
if exist "_data_backup" if not exist "dist\EdgeLab\data" (
  if not exist "dist\EdgeLab" mkdir "dist\EdgeLab"
  move "_data_backup" "dist\EdgeLab\data" >nul
)
echo.
echo Build failed. Copy the error above and send it to Claude.
pause
exit /b 1
