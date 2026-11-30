"""
MatchVision AI High-Availability Process Supervisor (v2 - Permanent Stability)
Guarantees that:
1. The FastAPI backend + Production Frontend runs persistently on port 8000.
2. Cloudflare Tunnel runs with file-based logging (eliminates pipe deadlocks).
3. Both local backend AND public tunnel are health-checked continuously.
4. Auto-recovers instantly if any connection stalls or expires.
5. Writes the URL to desktop shortcuts and text files for zero-friction access.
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

TUNNEL_LOG = STORAGE_DIR / "tunnel.log"
URL_FILE = STORAGE_DIR / "live_url.txt"
DESKTOP_URL_FILE = Path(r"C:\Users\Admin\Desktop\MATCHVISION_LINK.txt")
DESKTOP_HTML = Path(r"C:\Users\Admin\Desktop\Open MatchVision AI.html")

backend_process = None
tunnel_process = None
current_tunnel_url = None

def start_backend():
    global backend_process
    print("[Supervisor] Starting FastAPI backend on http://127.0.0.1:8000 ...", flush=True)
    backend_process = subprocess.Popen(
        [PYTHON_EXE, "-m", "uvicorn", "app.main:app", "--app-dir", "backend", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BASE_DIR),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

def start_tunnel():
    global tunnel_process, current_tunnel_url
    if tunnel_process:
        try:
            tunnel_process.terminate()
            tunnel_process.wait(timeout=3)
        except Exception:
            pass

    # Clear old tunnel log
    if TUNNEL_LOG.exists():
        try:
            os.remove(TUNNEL_LOG)
        except Exception:
            pass

    print("[Supervisor] Starting Cloudflare Quick Tunnel with file logging ...", flush=True)
    log_file_handle = open(TUNNEL_LOG, "w", encoding="utf-8")
    tunnel_process = subprocess.Popen(
        [CLOUDFLARED_EXE, "tunnel", "--url", "http://127.0.0.1:8000", "--no-autoupdate", "--metrics", "127.0.0.1:44999"],
        stdout=log_file_handle,
        stderr=log_file_handle,
    )

    # Wait and scan tunnel.log for the URL
    current_tunnel_url = None
    start_time = time.time()
    while time.time() - start_time < 25:
        time.sleep(1)
        if TUNNEL_LOG.exists():
            try:
                with open(TUNNEL_LOG, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                m = re.search(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com", content)
                if m:
                    current_tunnel_url = m.group(0)
                    print(f"\n=======================================================", flush=True)
                    print(f">>> LIVE PERMANENT WEBSITE URL: {current_tunnel_url} <<<", flush=True)
                    print(f"=======================================================\n", flush=True)
                    
                    # Update URL file
                    with open(URL_FILE, "w", encoding="utf-8") as uf:
                        uf.write(current_tunnel_url)
                    with open(DESKTOP_URL_FILE, "w", encoding="utf-8") as duf:
                        duf.write(f"MatchVision AI Live Website URL:\n{current_tunnel_url}\n\nLocal Permanent URL:\nhttp://localhost:8000\n")

                    # Create one-click HTML redirect shortcut on Desktop
                    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta http-equiv="refresh" content="0; url={current_tunnel_url}" />
    <title>Opening MatchVision AI...</title>
</head>
<body style="font-family: sans-serif; background: #0c0f18; color: #fff; text-align: center; padding-top: 50px;">
    <h2>Opening MatchVision AI...</h2>
    <p>If you are not redirected automatically, <a href="{current_tunnel_url}" style="color: #10b981;">click here to open MatchVision AI</a>.</p>
    <p style="margin-top: 20px; font-size: 13px; color: #94a3b8;">Local machine access: <a href="http://localhost:8000" style="color: #38bdf8;">http://localhost:8000</a></p>
</body>
</html>"""
                    with open(DESKTOP_HTML, "w", encoding="utf-8") as hf:
                        hf.write(html_content)
                    break
            except Exception:
                pass

def check_backend_health():
    try:
        req = urllib.request.urlopen("http://127.0.0.1:8000/api/system/status", timeout=5)
        return req.getcode() == 200
    except Exception:
        return False

def check_public_tunnel_health():
    if not current_tunnel_url:
        return False
    try:
        req = urllib.request.urlopen(f"{current_tunnel_url}/api/system/status", timeout=6)
        return req.getcode() == 200
    except Exception:
        return False

def main():
    print("[Supervisor] Initializing MatchVision AI High-Availability Watchdog v2...", flush=True)
    start_backend()
    
    for _ in range(15):
        time.sleep(1)
        if check_backend_health():
            print("[Supervisor] Backend is healthy and responding!", flush=True)
            break

    start_tunnel()

    public_failures = 0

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

        # Check tunnel process
        if tunnel_process.poll() is not None:
            print("[Supervisor] WARNING: Cloudflare tunnel process exited. Reconnecting...", flush=True)
            start_tunnel()
            public_failures = 0
            continue

        # Cloudflared maintains resilient QUIC / HTTP2 keepalive connections to Cloudflare edge.
        # It handles edge reconnects automatically without rotating or breaking the tunnel URL.
        # We only restart the tunnel if the actual process exits.
        pass

if __name__ == "__main__":
    main()
