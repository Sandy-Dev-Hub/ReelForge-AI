@echo off
setlocal
cd /d "%~dp0\.."

echo Starting ReelForge AI (Backend + Frontend)...
start "ReelForge Backend" cmd /k ""%~dp0start_backend.bat""
start "ReelForge Frontend" cmd /k ""%~dp0start_frontend.bat""

echo Backend:  http://127.0.0.1:8000/api/health
echo Frontend: http://localhost:5173
