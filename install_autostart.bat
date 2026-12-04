@echo off
cd /d "C:\Users\Admin\Desktop\MATCHVISION AI"
echo Installing MatchVision AI auto-start background service on Windows login...
schtasks /create /tn "MatchVisionAIBackend" /tr "wscript.exe \"C:\Users\Admin\Desktop\MATCHVISION AI\start_hidden.vbs\"" /sc ONLOGON /rl LIMITED /f
if %ERRORLEVEL% EQU 0 (
    echo Auto-start task registered! Starting backend service right now...
    wscript.exe "C:\Users\Admin\Desktop\MATCHVISION AI\start_hidden.vbs"
    timeout /t 4 /nobreak >nul
    echo Done! MatchVision AI backend is starting in the background on port 8000.
) else (
    echo Could not register scheduled task. Starting backend in this window instead...
    call "C:\Users\Admin\Desktop\MATCHVISION AI\start_matchvision.bat"
)
pause
