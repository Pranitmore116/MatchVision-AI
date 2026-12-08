# ⚽ MatchVision AI
### AI-Powered Soccer Match Intelligence & Tactical Analytics Platform

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104.1-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0+-3178C6?style=flat&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-CSS_v4-38B2AC?style=flat&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![OpenCV](https://img.shields.io/badge/OpenCV-Headless-5C3EE8?style=flat&logo=opencv&logoColor=white)](https://opencv.org/)
[![SQLite](https://img.shields.io/badge/SQLite-WAL_Mode-003B57?style=flat&logo=sqlite&logoColor=white)](https://www.sqlite.org/)

📄 **[Read the Full 13-Section IEEE Technical Report (PDF)](docs/MatchVision_AI_IEEE_Report.pdf)**

---

## 📌 Executive Summary

**MatchVision AI** is a professional, sports-tech computer vision and tactical analytics system built to process football footage, extract player trajectories, generate 2D pitch radar maps, perform team compactness modeling, and benchmark deep learning object tracking.

This repository represents **Phase 1: Foundation, Architecture, Backend Infrastructure & Premium UI/UX**, engineered to support seamless integration of upcoming computer vision models (YOLOv8, ByteTrack, Planar Homography, KDE Heatmaps) without architectural rewrites.

---

## 🏛️ System Architecture

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                           MatchVision AI UI (React 19)                      │
│  ┌───────────────────────┬────────────────────────────┬──────────────────┐  │
│  │   Overview Dashboard  │  Match Analysis Workspace  │  Settings Panel  │  │
│  └───────────────────────┴────────────────────────────┴──────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │  Future Workspaces: Video Studio, Tactical Radar, Heatmaps, CV Eval   │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ HTTP / REST / Media Stream
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           FastAPI Application Engine                        │
│  ┌──────────────────────┬────────────────────────────┬───────────────────┐  │
│  │   /api/videos        │   /api/jobs                │   /api/dashboard  │  │
│  │   - Ingestion (500MB)│   - Asynchronous Lifecycle │   - Telemetry     │  │
│  │   - Stream & Thumbs  │   - Config Validation      │   - Status Probe  │  │
│  └──────────────────────┴────────────────────────────┴───────────────────┘  │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Core Services: VideoService, JobService, StorageService, Processing   │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└───────────────────────┬─────────────────────────────────┬───────────────────┘
                        │                                 │
                        ▼                                 ▼
┌─────────────────────────────────────┐   ┌───────────────────────────────────┐
│        SQLite Database (WAL)        │   │       Local Sandboxed Storage     │
│  - videos table                     │   │  storage/videos/original/         │
│  - analysis_jobs table              │   │  storage/thumbnails/              │
│  - schema-ready for P2 detections   │   │  storage/processed/               │
└─────────────────────────────────────┘   └───────────────────────────────────┘
```

---

## 🗂️ Project Directory Structure

```text
cv 1/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── dashboard.py       # Metrics and system status endpoints
│   │   │       ├── health.py          # Liveness and version probes
│   │   │       ├── jobs.py            # Analysis job lifecycle management
│   │   │       └── videos.py          # Video ingestion, streaming, thumbnails
│   │   ├── core/
│   │   │   ├── config.py              # Pydantic-Settings & storage paths
│   │   │   └── database.py            # SQLite engine, sessions, WAL pragma
│   │   ├── models/
│   │   │   ├── analysis_job.py        # AnalysisJob SQLAlchemy model
│   │   │   └── video.py               # Video metadata SQLAlchemy model
│   │   ├── schemas/
│   │   │   ├── dashboard.py           # Dashboard stats & telemetry schemas
│   │   │   ├── job.py                 # Job creation & config schemas
│   │   │   └── video.py               # Video response schemas
│   │   ├── services/
│   │   │   ├── job_service.py         # Job state-machine & cancellation logic
│   │   │   ├── processing_service.py  # CV pipeline interface (Phase 2 foundation)
│   │   │   ├── storage_service.py     # Traversal-safe storage & metrics
│   │   │   └── video_service.py       # Chunked upload, OpenCV probe, thumbnails
│   │   ├── utils/
│   │   │   └── file_utils.py          # Filename sanitization, formatting
│   │   └── main.py                    # FastAPI entrypoint & CORS middleware
│   ├── storage/                       # Local media storage vault
│   │   ├── exports/
│   │   ├── processed/
│   │   ├── temporary/
│   │   ├── thumbnails/
│   │   └── videos/original/
│   ├── tests/                         # 59 automated backend tests
│   │   ├── conftest.py
│   │   ├── test_dashboard.py
│   │   ├── test_health.py
│   │   ├── test_jobs.py
│   │   ├── test_utils.py
│   │   └── test_videos.py
│   ├── requirements.txt
│   └── matchvision.db                 # Auto-generated SQLite database
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   └── client.ts              # Axios client with upload progress
│   │   ├── components/
│   │   │   ├── dashboard/             # StatsSection, RecentVideos, QuickActions, SystemStatus
│   │   │   ├── layout/                # AppShell, Collapsible Sidebar, TopBar
│   │   │   ├── shared/                # StatCard, StatusBadge, Toast, Modal, ConfirmDialog
│   │   │   └── video/                 # VideoUploader, VideoPreview, VideoMetadataCard
│   │   ├── hooks/
│   │   │   └── useApi.ts              # TanStack Query custom hooks
│   │   ├── pages/
│   │   │   ├── Dashboard.tsx          # Real-time telemetry dashboard
│   │   │   ├── MatchAnalysis.tsx      # Video ingestion & job configuration workspace
│   │   │   ├── VideoStudio.tsx        # Phase 2 placeholder
│   │   │   ├── TacticalPitch.tsx      # Phase 3 placeholder
│   │   │   ├── PlayerAnalytics.tsx    # Phase 3 placeholder
│   │   │   ├── TeamAnalytics.tsx      # Phase 3 placeholder
│   │   │   ├── Heatmaps.tsx           # Phase 3 placeholder
│   │   │   ├── CVEvaluation.tsx       # Phase 2 placeholder
│   │   │   ├── Experiments.tsx        # Phase 4 placeholder
│   │   │   ├── Reports.tsx            # Phase 4 placeholder
│   │   │   └── SettingsPage.tsx       # Runtime & storage telemetry
│   │   ├── types/
│   │   │   └── index.ts               # Complete TypeScript interfaces
│   │   ├── App.tsx                    # React router & query provider setup
│   │   ├── index.css                  # Dark-first sports-tech design system
│   │   └── main.tsx
│   ├── package.json
│   ├── tsconfig.app.json
│   └── vite.config.ts
└── README.md
```

---

## ⚡ Prerequisites

- **Python**: 3.10 or higher
- **Node.js**: 18.0 or higher (v26+ supported)
- **PowerShell / Terminal**: Windows 10/11 or Linux/macOS

---

## 🚀 Quickstart Guide (Windows PowerShell)

### 1. Backend Setup & Startup

Open a PowerShell terminal:

```powershell
# Navigate to the backend directory
cd "c:\Users\Admin\Desktop\cv 1\backend"

# Create a virtual environment
python -m venv venv

# Activate the virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Start the FastAPI engine on port 8000
uvicorn app.main:app --reload --port 8000
```

The backend is now live at:
- **API Engine**: `http://localhost:8000`
- **Interactive Swagger Docs**: `http://localhost:8000/docs`
- **ReDoc Documentation**: `http://localhost:8000/redoc`

---

### 2. Frontend Setup & Startup

Open a second PowerShell terminal:

```powershell
# Navigate to the frontend directory
cd "c:\Users\Admin\Desktop\cv 1\frontend"

# Install Node dependencies
npm install

# Start the Vite development server on port 5173
npm run dev
```

Open your browser and navigate to:
👉 **`http://localhost:5173`**

---

## 🧪 Testing & Verification

### Backend Pytest Suite (59 Tests)

Execute the full automated backend test suite covering API endpoints, database cascades, path traversal defense, and OpenCV video validation:

```powershell
cd "c:\Users\Admin\Desktop\cv 1\backend"
.\venv\Scripts\pytest -v
```

**Test Coverage Summary:**
- `tests/test_health.py`: Liveness, root, system status, empty database handling.
- `tests/test_videos.py`: Multipart uploads, extension rejections, streaming, deletion cascades.
- `tests/test_jobs.py`: Analysis job lifecycle (`queued`, `processing`, `cancelled`).
- `tests/test_utils.py`: Filename sanitization, path traversal prevention, size & duration formatters.

### Frontend Production Build Verification

```powershell
cd "c:\Users\Admin\Desktop\cv 1\frontend"
npm run build
```

---

## ☁️ Public Cloud Deployment & Mobile Access

MatchVision AI is configured for mobile phones (`< 640px`), tablets, and desktop browsers, and can be deployed publicly using:

### Public URL Structure
- **GitHub Pages (Frontend)**: `https://<username>.github.io/MatchVision-AI/analysis` (live: `https://pranitmore116.github.io/MatchVision-AI/analysis`)
- **Vercel / Netlify (Frontend)**: `https://<project-name>.vercel.app/analysis` or `https://<site-name>.netlify.app/analysis`
- **Full-Stack Docker / Render / Railway**: `https://<service-domain>/analysis` (serves both the React SPA and FastAPI REST endpoints under `/api/*` + `/api/health`)

### Environment Variables
1. **Frontend (`frontend/.env` or hosting dashboard)** — see [`frontend/.env.example`](frontend/.env.example):
   - `VITE_API_URL`: Public HTTPS origin of your deployed FastAPI backend (e.g. `https://matchvision-api.onrender.com`). Leave unset in local dev to use the Vite `/api` proxy (`http://127.0.0.1:8000`).
   - `VITE_BASE_PATH`: Set to `/MatchVision-AI/` for GitHub Pages project sites, or `/` for Vercel, Netlify, and Docker.
2. **Backend CORS**: Configured in `backend/app/core/config.py` and `backend/app/main.py` with `CORS_ORIGINS = ["*"]` so requests from any public frontend domain succeed cleanly.

### Deployment Options
1. **Full-Stack via Docker / Docker Compose** *(recommended for 2+ GB RAM hosts running PyTorch + YOLOv8)*:
   ```bash
   docker compose up --build -d
   ```
   Opens on `http://localhost:8000/analysis` locally, or expose container port `7860` on Render (`render.yaml`), Railway, Fly.io, or a Linux VPS.
2. **Static Frontend on GitHub Pages / Vercel / Netlify**:
   - **GitHub Pages**: Push to `main` (`.github/workflows/deploy.yml`). Optionally set repository variable `VITE_API_URL` under **Settings → Secrets and variables → Actions → Variables**.
   - **Vercel / Netlify**: Import this repository (`vercel.json` / `netlify.toml` auto-detected), add `VITE_API_URL` in Environment Variables, and deploy.

---

## 📡 REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health status and timestamp |
| `GET` | `/api/system/status` | Verified hardware, storage, and CV engine telemetry |
| `GET` | `/api/dashboard/stats` | Aggregated match metrics from database |
| `GET` | `/api/videos` | Paginated list of ingested video footage |
| `POST` | `/api/videos/upload` | Multipart video upload with OpenCV stream probe |
| `GET` | `/api/videos/{video_id}` | Detailed metadata for a single video |
| `DELETE` | `/api/videos/{video_id}` | Safe deletion from disk vault & DB cascade |
| `GET` | `/api/videos/{video_id}/stream` | Direct video file streaming for preview playback |
| `GET` | `/api/videos/{video_id}/thumbnail` | JPEG keyframe thumbnail extraction |
| `GET` | `/api/jobs` | Paginated list of analysis jobs |
| `GET` | `/api/jobs/{job_id}` | Single job progress and configuration |
| `POST` | `/api/videos/{video_id}/analyze` | Enqueue a new CV analysis pipeline run |
| `POST` | `/api/jobs/{job_id}/cancel` | Abort a pending or running job |

---

## 🔒 Security & Data Integrity

1. **Path Traversal Protection**: Video files are renamed to UUIDs upon ingestion (`generate_storage_filename`). Storage paths are validated to ensure they remain inside `storage/videos/original/`.
2. **OpenCV Header Validation**: Uploads are read via `cv2.VideoCapture` to guarantee valid video streams before saving database records.
3. **Upload Size Bounds**: Strict 500 MB file limit enforced during streaming read chunks.
4. **Relational Consistency**: Database foreign keys and `CASCADE` deletes ensure orphaned files and jobs are never left behind.

---

## 🗺️ Development Roadmap

- [x] **Phase 1: Foundation & Architecture (Current)**
  - Dark-first sports-tech UI design system
  - FastAPI backend & SQLite database
  - Video upload, validation, streaming, & OpenCV thumbnail generation
  - Analysis job state-machine & cancellation
  - 11-route responsive navigation with professional placeholders
  - 59 automated test cases passing

- [ ] **Phase 2: Computer Vision Pipeline & Detection**
  - YOLOv8 fine-tuned soccer detector (player, referee, goalkeeper, ball)
  - Multi-Object Tracking with ByteTrack & Kalman Filter
  - Real-time video overlay rendering in Video Studio
  - Quantitative benchmark metrics (mAP, MOTA, IDF1) in CV Evaluation

- [ ] **Phase 3: Spatial Analytics & Tactical Radar**
  - Camera-to-pitch planar homography matrix transformation
  - 2D tactical pitch radar with real-time player dots
  - Individual player sprint speeds, trajectories, & physical load
  - Team compactness, convex hulls, & possession modeling
  - 2D Gaussian KDE pitch heatmaps

- [ ] **Phase 4: Reports, Experiments & Model Optimization**
  - PDF & JSON tactical match dossier export
  - Model checkpoint registry & loss curve tracking
  - TensorRT & ONNX inference acceleration

---

## 📄 License
Academic & Engineering Research — MatchVision AI Platform.
