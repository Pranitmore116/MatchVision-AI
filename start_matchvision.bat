@echo off
cd /d "C:\Users\Admin\Desktop\MATCHVISION AI"
title MatchVision AI - Engine & Cloudflare Tunnel
echo ========================================================
echo Starting MatchVision AI Engine & High-Availability Tunnel
echo ========================================================
"backend\venv\Scripts\python.exe" "backend\supervisor.py"
pause
