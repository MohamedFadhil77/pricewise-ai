@echo off
setlocal
title PRICEWISE AI

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [PRICEWISE] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create a virtual environment.
        echo         Make sure Python 3.11+ is installed and on your PATH.
        pause
        exit /b 1
    )
    echo [PRICEWISE] Installing dependencies ^(first run only^)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Dependency installation failed. Check your internet connection.
        pause
        exit /b 1
    )
)

if not exist ".env" (
    if exist ".env.example" (
        copy .env.example .env >nul
        echo [PRICEWISE] Created .env from .env.example - add your API keys there.
    )
)

echo [PRICEWISE] Starting dashboard at http://localhost:8501 ...
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 (
    echo [ERROR] Streamlit failed to start. See logs\pricewise.log for details.
    pause
    exit /b 1
)
