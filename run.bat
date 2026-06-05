@echo off
REM ============================================================
REM  Asana Task Search - just double-click this file.
REM  First run installs what it needs; later runs start instantly.
REM ============================================================
setlocal
cd /d "%~dp0"

REM --- Is Python installed? (the Store stub returns an error, so this also
REM     catches the "not really installed" case) ---
python --version >nul 2>nul
if errorlevel 1 goto no_python

REM --- Install dependencies (quiet; only does real work the first time) ---
echo Checking the app is ready...
python -m pip install --user --quiet --upgrade pip
python -m pip install --user --quiet -r requirements.txt
if errorlevel 1 goto deps_failed

echo Starting Asana Task Search... your browser will open in a moment.
python app.py
goto end

:no_python
echo.
echo  ============================================================
echo   Python is not installed yet (it's needed once).
echo.
echo   1. Go to:  https://www.python.org/downloads/
echo   2. Download and run the installer.
echo   3. IMPORTANT: on the first screen, TICK
echo      "Add python.exe to PATH", then click Install.
echo   4. Double-click this file again.
echo  ============================================================
echo.
pause
goto end

:deps_failed
echo.
echo  Could not download the required components.
echo  Please check your internet connection and try again.
echo.
pause

:end
