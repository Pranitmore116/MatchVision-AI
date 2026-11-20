"""
MatchVision AI High-Availability Process Supervisor
Guarantees that:
1. The FastAPI backend + Production Frontend runs persistently on port 8000.
2. The Cloudflare Quick Tunnel runs persistently and reconnects if dropped.
3. Health checks run continuously to verify 100% uptime.
4. The live public URL is written to backend/storage/live_url.txt and printed.
"""
import sys
import os
import subprocess
import time
import re
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
STORAGE_DIR = BACKEND_DIR / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)

PYTHON_EXE = str(BACKEND_DIR / "venv" / "Scripts" / "python.exe")
CLOUDFLARED_EXE = str(BACKEND_DIR / "tools" / "cloudflared.exe")
URL_FILE = STORAGE_DIR / "live_url.txt"

backend_process = None
tunnel_process = None
current_tunnel_url = None

def start_backend():
    global backend_process
    print("[Supervisor] Starting FastAPI backend on http://127.0.0.1:8000 ...", flush=True)
    backend_process = subprocess.Popen(
        [PYTHON_EXE, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BASE_DIR)
    )

def start_tunnel():
    global tunnel_process, current_tunnel_url
    print("[Supervisor] Starting Cloudflare Quick Tunnel ...", flush=True)
    tunnel_process = subprocess.Popen(
        [CLOUDFLARED_EXE, "tunnel", "--url", "http://127.0.0.1:8000", "--no-autoupdate"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1
    )
    start_time = time.time()
    while time.time() - start_time < 20:
        line = tunnel_process.stderr.readline()
        if not line:
            break
        print(f"[Cloudflare] {line.strip()}", flush=True)
        m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", line)
        if m:
            current_tunnel_url = m.group(0)
            print(f"\n=======================================================", flush=True)
            print(f">>> LIVE PUBLIC WEBSITE URL: {current_tunnel_url} <<<", flush=True)
            print(f"=======================================================\n", flush=True)
            with open(URL_FILE, "w", encoding="utf-8") as f:
                f.write(current_tunnel_url)
            break

def check_backend_health():
    try:
        req = urllib.request.urlopen("http://127.0.0.1:8000/api/system/status", timeout=5)
        return req.getcode() == 200
    except Exception:
        return False

def main():
    print("[Supervisor] Initializing MatchVision AI High-Availability Watchdog...", flush=True)
    start_backend()
    
    for _ in range(15):
        time.sleep(1)
        if check_backend_health():
            print("[Supervisor] Backend is healthy and responding!", flush=True)
            break

    start_tunnel()

    while True:
        time.sleep(5)
        # Check backend
        if backend_process.poll() is not None or not check_backend_health():
            print("[Supervisor] WARNING: Backend died or became unresponsive. Restarting...", flush=True)
            try:
                backend_process.terminate()
            except Exception:
                pass
            start_backend()

        # Check tunnel
        if tunnel_process.poll() is not None:
            print("[Supervisor] WARNING: Cloudflare tunnel disconnected. Reconnecting...", flush=True)
            start_tunnel()

if __name__ == "__main__":
    main()
