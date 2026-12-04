@echo off
cd /d "C:\Users\Admin\Desktop\MATCHVISION AI"
title MatchVision AI - Local CV Engine (Port 8000)
echo ========================================================
echo Starting MatchVision AI Backend Engine on Port 8000
echo Keep this window open while analyzing videos.
echo Local URL:        http://localhost:8000/analysis
echo GitHub Pages URL: https://pranitmore116.github.io/MatchVision-AI/analysis
echo ========================================================
"backend\venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
pause
