@echo off
setlocal
cd /d "%~dp0\.."

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment in .venv...
    python -m venv .venv
)

call ".venv\Scripts\activate.bat"
echo Installing/updating backend dependencies...
pip install -r backend\requirements.txt

echo Starting ReelForge AI Backend on http://127.0.0.1:8000 ...
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
