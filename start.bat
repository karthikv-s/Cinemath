@echo off
title CineMatch — Starting...
cd /d "%~dp0"
setlocal enabledelayedexpansion

echo.
echo ====================================================
echo            CineMatch — Launcher
echo ====================================================
echo.

:: ── Step 1: Find Python ──────────────────────────────────────────────────────
echo [1/5] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ERROR: Python not found in PATH.
    echo  Please install Python 3.10+ from https://python.org
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo       Found: %%v
echo.

:: ── Step 2: Activate virtual environment (if any) ───────────────────────────
echo [2/5] Virtual Environment...
if exist ".venv\Scripts\activate.bat" (
    echo       Activating .venv...
    call .venv\Scripts\activate.bat
) else if exist "venv\Scripts\activate.bat" (
    echo       Activating venv...
    call venv\Scripts\activate.bat
) else (
    echo       No venv found — using system Python.
)
echo.

:: ── Step 3: Install / verify dependencies ───────────────────────────────────
echo [3/5] Checking dependencies...
pip show flask >nul 2>&1
if errorlevel 1 (
    echo       Flask not found — installing from requirements.txt...
    pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo.
        echo  ERROR: Failed to install dependencies.
        echo  Try running manually: pip install -r requirements.txt
        echo.
        pause
        exit /b 1
    )
    echo       Dependencies installed successfully.
) else (
    echo       All dependencies are present.
)
echo.

:: ── Step 4: Check .env ───────────────────────────────────────────────────────
echo [4/5] Environment config...
if not exist ".env" (
    if exist ".env.example" (
        echo       .env not found — copying from .env.example...
        copy ".env.example" ".env" >nul
        echo       Created .env — please open it and fill in your TMDB_API_KEY.
    ) else (
        echo       WARNING: No .env file found. TMDB features may not work.
    )
) else (
    echo       .env loaded.
)
echo.

:: ── Step 5: Launch app ───────────────────────────────────────────────────────
echo [5/5] Starting CineMatch server...
echo.
echo  ====================================================
echo   App will open at: http://127.0.0.1:5000
echo   Press Ctrl+C in this window to stop the server.
echo  ====================================================
echo.

:: Open the browser after a 2-second delay
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:5000"

:: Launch Flask
python app.py

:: ── If Flask exits ────────────────────────────────────────────────────────────
echo.
echo  Server stopped.
if errorlevel 1 (
    echo.
    echo  ERROR: The server crashed or failed to start.
    echo  Common fixes:
    echo    - Run status.bat to check for missing packages or config
    echo    - Make sure port 5000 is not already in use
    echo    - Check that database.db is not locked by another process
    echo.
)
pause
