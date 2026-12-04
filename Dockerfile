# Stage 1: Build frontend so direct visits to the backend URL also serve the web app
FROM node:20-slim AS frontend-builder
WORKDIR /src/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_BASE_PATH=/
RUN npm run build

# Stage 2: Python 3.10 CV Backend (FastAPI + YOLOv8 + OpenCV)
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/home/user \
    YOLO_CONFIG_DIR=/tmp/Ultralytics \
    PORT=7860

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user required by Hugging Face Spaces (UID 1000)
RUN useradd -m -u 1000 user

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt

# Install CPU-only PyTorch first to avoid multi-GB CUDA downloads on CPU hosts
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu && \
    pip install --no-cache-dir -r ./backend/requirements.txt

COPY backend ./backend
COPY --from=frontend-builder /src/frontend/dist ./frontend/dist

# Pre-download default YOLOv8n weights so first inference starts immediately
RUN python -c "from ultralytics import YOLO; YOLO('/app/backend/yolov8n.pt')"

RUN mkdir -p /app/backend/storage/videos/original \
             /app/backend/storage/thumbnails \
             /app/backend/storage/processed \
             /app/backend/storage/exports \
             /app/backend/storage/temporary \
             /app/backend/models && \
    chown -R user:user /app

USER user

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port ${PORT:-7860}"]
