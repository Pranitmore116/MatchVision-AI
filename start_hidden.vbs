Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd /c cd /d ""C:\Users\Admin\Desktop\MATCHVISION AI"" && ""backend\venv\Scripts\python.exe"" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 > ""backend\storage\server.log"" 2>&1", 0, False
