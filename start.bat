@echo off
title MatchVision AI Launcher
echo ========================================================
echo   Starting MatchVision AI (Backend Engine + Frontend UI)
echo ========================================================
echo.

cd /d "%~dp0"

echo [1/2] Starting FastAPI Backend Engine on http://127.0.0.1:8000 ...
start "MatchVision AI - Backend" cmd /k "cd /d "%~dp0" && backend\venv\Scripts\python.exe run_backend.py"

echo [2/2] Starting React Frontend UI on http://localhost:5173 ...
start "MatchVision AI - Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo ========================================================
echo   MatchVision AI launched successfully!
echo   - Backend API: http://127.0.0.1:8000/docs
echo   - Web Studio:  http://localhost:5173
echo ========================================================
