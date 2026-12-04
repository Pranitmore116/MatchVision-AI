@echo off
echo Installing MatchVision AI auto-start background service on Windows login...
schtasks /create /tn "MatchVisionAIBackend" /tr "\"C:\Users\Admin\Desktop\MATCHVISION AI\backend\venv\Scripts\pythonw.exe\" -m uvicorn app.main:app --app-dir \"C:\Users\Admin\Desktop\MATCHVISION AI\backend\" --host 127.0.0.1 --port 8000" /sc ONLOGON /rl LIMITED /f
if %ERRORLEVEL% EQU 0 (
    echo Auto-start task registered! Starting backend service right now...
    schtasks /run /tn "MatchVisionAIBackend"
    echo Done! MatchVision AI backend will now start automatically whenever you log in.
) else (
    echo Could not register scheduled task. You can still run start_matchvision.bat anytime.
)
pause
