@echo off
cd /d "C:\Users\Admin\Desktop\MATCHVISION AI"
echo Installing MatchVision AI auto-start background service on Windows login...
set "STARTUP_VBS=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\MatchVisionAIBackend.vbs"
copy /Y "C:\Users\Admin\Desktop\MATCHVISION AI\start_hidden.vbs" "%STARTUP_VBS%" >nul
if %ERRORLEVEL% EQU 0 (
    echo Auto-start installed to your Windows Startup folder ^(no admin required^)!
    echo Stopping any stale backend process on Port 8000...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000 " ^| findstr "LISTENING"') do taskkill /PID %%a /F >nul 2>&1
    wscript.exe "C:\Users\Admin\Desktop\MATCHVISION AI\start_hidden.vbs"
    timeout /t 4 /nobreak >nul
    echo Done! MatchVision AI backend is now running in the background on port 8000.
) else (
    echo Could not copy to Startup folder. Starting backend in this window instead...
    call "C:\Users\Admin\Desktop\MATCHVISION AI\start_matchvision.bat"
)
pause
