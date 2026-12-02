@echo off
setlocal
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment in .venv...
    python -m venv .venv
)

call ".venv\Scripts\activate.bat"

if not exist ".venv\.deps_installed" (
    echo Installing backend dependencies...
    pip install -r backend\requirements.txt
    if errorlevel 1 (
        echo Failed to install backend dependencies.
        exit /b 1
    )
    type nul > ".venv\.deps_installed"
)

echo Starting ReelForge AI Backend on http://127.0.0.1:8000 ...
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload --reload-include "*.env"
