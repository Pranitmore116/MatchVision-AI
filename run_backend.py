"""
Root launcher for MatchVision AI FastAPI backend.
Allows running the backend directly from the workspace root directory:
    backend\venv\Scripts\python.exe run_backend.py
"""
import sys
from pathlib import Path

# Add backend directory to sys.path so app modules are discoverable from root
backend_dir = Path(__file__).resolve().parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
