import subprocess
import time
import re
import os
from pathlib import Path

bore_exe = r"C:\Users\Admin\AppData\Local\npm-cache\_npx\672a10a4508cee26\node_modules\bore-cli\bin\bore.exe"
url_file = Path(r"C:\Users\Admin\Desktop\cv 1\backend\storage\bore_url.txt")

while True:
    try:
        print("Starting persistent Bore tunnel...")
        process = subprocess.Popen(
            [bore_exe, "-u", "http://127.0.0.1:8000", "-inspect=false"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1
        )
        for line in iter(process.stdout.readline, ''):
            print(line, end="", flush=True)
            match = re.search(r"https://[a-zA-Z0-9-]+\.trybore\.com", line)
            if match:
                url = match.group(0)
                print(f"\n>>> CAPTURED LIVE BORE URL: {url} <<<\n", flush=True)
                with open(url_file, "w") as f:
                    f.write(url)
        process.wait()
    except Exception as e:
        print(f"Tunnel process exception: {e}", flush=True)
    
    print("Bore tunnel disconnected. Reconnecting in 2 seconds...", flush=True)
    time.sleep(2)
