@echo off
setlocal EnableExtensions
REM Scripts live in scripts\; build from the repo root.
cd /d "%~dp0.."

REM Build BingoXDraw as a single-file dist\BingoXDraw.exe.
REM Prerequisite: Python 3.12 (with pip and venv). Python is NOT auto-installed.
REM CI uses the same command via .github/workflows/build.yml.

REM Prefer the Python Launcher's 3.12 (a Microsoft Store stub can shadow
REM `python` on PATH even when a real interpreter is installed).
set "PY=python"
where py >nul 2>nul
if not errorlevel 1 (
    py -3.12 -c "import sys" >nul 2>nul
    if not errorlevel 1 set "PY=py -3.12"
)
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python 3.12 was not found. Install Python 3.12 first, then re-run this script.
    exit /b 1
)

if not exist ".build-venv\Scripts\python.exe" (
    echo Creating build virtual environment...
    %PY% -m venv .build-venv
    if errorlevel 1 exit /b 1
)

echo Installing dependencies...
.build-venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 exit /b 1
.build-venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
if errorlevel 1 exit /b 1

echo Building single-file executable...
.build-venv\Scripts\python.exe -m PyInstaller --noconfirm --clean BingoXDraw.spec
if errorlevel 1 exit /b 1

echo Done: dist\BingoXDraw.exe
endlocal
