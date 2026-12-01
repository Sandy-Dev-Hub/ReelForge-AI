@echo off
setlocal
cd /d "%~dp0\..\frontend"

if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
)

echo Starting ReelForge AI Frontend on http://localhost:5173 ...
call npm run dev
