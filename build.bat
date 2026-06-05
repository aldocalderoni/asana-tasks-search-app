@echo off
REM ============================================================
REM  Builds AsanaSearch.exe  (run this ONCE, on a Windows PC
REM  that has Python installed). Produces dist\AsanaSearch.exe,
REM  a single file you can copy to any Windows computer.
REM ============================================================
echo Installing build tools and dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto fail

echo Building AsanaSearch.exe ...
python -m PyInstaller --noconfirm --onefile --name AsanaSearch ^
    --add-data "templates;templates" ^
    app.py
if errorlevel 1 goto fail

echo.
echo ============================================================
echo  Done! Your app is here:  dist\AsanaSearch.exe
echo  Double-click it to run. (A "config" folder with the
echo  encrypted token will be created next to it.)
echo ============================================================
pause
exit /b 0

:fail
echo.
echo Build failed. Make sure Python is installed and on your PATH.
pause
exit /b 1
