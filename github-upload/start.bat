@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Campus Intelligent QA System

echo ============================================
echo   Campus Intelligent QA System
echo   URL: http://127.0.0.1:8018
echo ============================================
echo.

rem ---------- 1. Pick Python 3.9+ ----------
rem NOTE: keep this batch file ASCII-only. cmd.exe parses batch files
rem using the system code page, so non-ASCII text breaks commands.
set "PYEXE="

rem Prefer an explicitly installed CPython via the py launcher; skip Anaconda 3.7.
for %%V in (3.13 3.12 3.11 3.10 3.9) do (
    if not defined PYEXE (
        py -%%V -c "import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)" >nul 2>nul
        if not errorlevel 1 set "PYEXE=py -%%V"
    )
)

rem Fallback: python on PATH, but only if it is 3.9+.
if not defined PYEXE (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)" >nul 2>nul
    if not errorlevel 1 set "PYEXE=python"
)

if not defined PYEXE (
    echo [ERROR] Python 3.9+ not found.
    echo Install Python 3.12 from https://www.python.org/downloads/
    echo and check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

for /f "delims=" %%v in ('%PYEXE% -c "import sys; print(sys.version.split()[0])"') do set "PYVER=%%v"
echo Using Python %PYVER%  (%PYEXE%)

rem ---------- 2. Virtual environment (rebuild if too old) ----------
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,9) else 1)" >nul 2>nul
    if errorlevel 1 (
        echo Old virtual environment detected ^(Python below 3.9^). Recreating .venv ...
        rd /s /q ".venv"
    )
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment ...
    %PYEXE% -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

rem ---------- 3. Dependencies ----------
echo [2/3] Checking dependencies ...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies. Check network and retry.
    pause
    exit /b 1
)

rem ---------- 4. Start server ----------
echo [3/3] Starting server ...
echo.
echo Open http://127.0.0.1:8018 in your browser.
echo Press Ctrl+C to stop the server.
echo.
".venv\Scripts\python.exe" run.py

pause
