@echo off
title CineMatch — Status Check
cd /d "%~dp0"
setlocal enabledelayedexpansion

echo.
echo ====================================================
echo         CineMatch Project — Status Check
echo ====================================================
echo.

set PASS=[  OK  ]
set FAIL=[ FAIL ]
set WARN=[ WARN ]
set errors=0
set warnings=0

:: ── 1. Python ────────────────────────────────────────────────────────────────
echo [1] Python
python --version >nul 2>&1
if errorlevel 1 (
    echo    %FAIL% Python not found in PATH
    set /a errors+=1
) else (
    for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo    %PASS% %%v
)
echo.

:: ── 2. Required source files ──────────────────────────────────────────────────
echo [2] Source Files
set files=app.py static\app.js static\styles.css templates\index.html requirements.txt
for %%f in (%files%) do (
    if exist "%%f" (
        echo    %PASS% %%f
    ) else (
        echo    %FAIL% %%f  ^<-- MISSING
        set /a errors+=1
    )
)
echo.

:: ── 3. Environment (.env) ────────────────────────────────────────────────────
echo [3] Environment
if exist ".env" (
    echo    %PASS% .env file exists

    findstr /i "TMDB_API_KEY=" .env >nul 2>&1
    if errorlevel 1 (
        echo    %WARN% TMDB_API_KEY not set in .env
        set /a warnings+=1
    ) else (
        for /f "tokens=2 delims==" %%k in ('findstr /i "TMDB_API_KEY" .env') do (
            if "%%k"=="" (
                echo    %WARN% TMDB_API_KEY is empty
                set /a warnings+=1
            ) else if "%%k"=="your_tmdb_api_key_here" (
                echo    %WARN% TMDB_API_KEY is still the placeholder
                set /a warnings+=1
            ) else (
                echo    %PASS% TMDB_API_KEY is set
            )
        )
    )

    findstr /i "GMAIL_ADDRESS=" .env >nul 2>&1
    if errorlevel 1 (
        echo    %WARN% GMAIL_ADDRESS not set in .env
        set /a warnings+=1
    ) else (
        echo    %PASS% GMAIL_ADDRESS is set
    )
) else (
    echo    %WARN% .env file not found  ^(copy .env.example to .env^)
    set /a warnings+=1
)
echo.

:: ── 4. Python packages ───────────────────────────────────────────────────────
echo [4] Python Packages
set pkgs=flask flask_cors requests sklearn joblib pandas nltk dotenv werkzeug
for %%p in (%pkgs%) do (
    python -c "import %%p" >nul 2>&1
    if errorlevel 1 (
        echo    %FAIL% %%p  ^<-- not installed  ^(run: pip install -r requirements.txt^)
        set /a errors+=1
    ) else (
        echo    %PASS% %%p
    )
)
echo.

:: ── 5. ML Models ─────────────────────────────────────────────────────────────
echo [5] ML Model Artifacts
if exist "sentiment_model.pkl" (
    echo    %PASS% sentiment_model.pkl exists
) else (
    echo    %WARN% sentiment_model.pkl missing  ^(run: python train_model.py^)
    set /a warnings+=1
)
if exist "tfidf_vectorizer.pkl" (
    echo    %PASS% tfidf_vectorizer.pkl exists
) else (
    echo    %WARN% tfidf_vectorizer.pkl missing  ^(run: python train_model.py^)
    set /a warnings+=1
)
echo.

:: ── 6. Database ──────────────────────────────────────────────────────────────
echo [6] Database
if exist "database.db" (
    for %%s in (database.db) do (
        set /a "sizeMB=%%~zs / 1048576"
        echo    %PASS% database.db  ^(!sizeMB! MB^)
    )
    python -c "import sqlite3; c=sqlite3.connect('database.db'); t=[r[0] for r in c.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall()]; print('   Tables: '+', '.join(t))" 2>nul
) else (
    echo    %WARN% database.db not found  ^(will be auto-created on first run^)
    set /a warnings+=1
)
echo.

:: ── 7. Server health ─────────────────────────────────────────────────────────
echo [7] Server Status
python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000', timeout=2)" >nul 2>&1
if errorlevel 1 (
    echo    %WARN% Server not running on http://127.0.0.1:5000
    echo         ^(run start.bat to launch^)
    set /a warnings+=1
) else (
    echo    %PASS% Server is UP at http://127.0.0.1:5000
)
echo.

:: ── Summary ──────────────────────────────────────────────────────────────────
echo ====================================================
if !errors! gtr 0 (
    echo   ERRORS:   !errors! issue^(s^) need attention
)
if !warnings! gtr 0 (
    echo   WARNINGS: !warnings! item^(s^) to review
)
if !errors! equ 0 if !warnings! equ 0 (
    echo   ALL CHECKS PASSED — Ready to launch!
    echo   Run start.bat to start CineMatch.
)
echo ====================================================
echo.
pause
