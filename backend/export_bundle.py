"""
Export a complete, compact standalone analytics bundle from MatchVision AI backend
into frontend/src/api/mockData.json so every dashboard page works seamlessly on
static hosts (GitHub Pages, Vercel, Netlify) as well as offline fallback.
"""
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

FRONTEND_SRC_API = BASE_DIR / "frontend" / "src" / "api"
FRONTEND_SRC_API.mkdir(parents=True, exist_ok=True)


def compact_players(players_payload: dict, max_traj_points: int = 24) -> dict:
    players = players_payload.get("players", {})
    trimmed = {}
    for pid, info in players.items():
        entry = dict(info)
        traj = entry.get("trajectory") or []
        if len(traj) > max_traj_points:
            step = max(1, len(traj) // max_traj_points)
            entry["trajectory"] = traj[::step][:max_traj_points]
        trimmed[pid] = entry
    out = dict(players_payload)
    out["players"] = trimmed
    return out


def main() -> None:
    client = TestClient(app)

    jobs_resp = client.get("/api/jobs?skip=0&limit=50").json()
    completed = [j for j in jobs_resp.get("jobs", []) if j.get("status") == "completed"]
    if not completed:
        raise RuntimeError("No completed analysis jobs found in database.")

    flagship_job = completed[0]
    jid = flagship_job["id"]
    vid = flagship_job["video_id"]

    videos_resp = client.get("/api/videos?skip=0&limit=50").json()
    # Keep flagship + latest few videos/jobs to keep standalone bundle crisp
    keep_video_ids = {j["video_id"] for j in jobs_resp.get("jobs", [])[:10]}
    filtered_jobs = {"jobs": jobs_resp.get("jobs", [])[:10], "total": len(jobs_resp.get("jobs", []))}
    filtered_videos = {
        "videos": [v for v in videos_resp.get("videos", []) if v["id"] in keep_video_ids][:10],
        "total": len(videos_resp.get("videos", [])),
    }

    summary = client.get(f"/api/analysis/{jid}").json()
    meta = summary.get("metadata", {})
    duration = float(meta.get("video_duration_seconds") or 30.0)
    # Sample ~45 evenly spaced timestamps across the clip for smooth radar scrubbing
    num_samples = 45
    step = duration / max(1, num_samples - 1)
    pitch_timeline = []
    seen_frames = set()
    for i in range(num_samples):
        ts = round(i * step, 2)
        snap = client.get(f"/api/analysis/{jid}/pitch", params={"timestamp": ts}).json()
        fidx = snap.get("frame_idx")
        if fidx not in seen_frames:
            seen_frames.add(fidx)
            pitch_timeline.append(snap)

    players_data = compact_players(client.get(f"/api/analysis/{jid}/players").json())
    first_track_id = next(iter(players_data.get("players", {}).keys()), "1")

    detections_raw = client.get(f"/api/analysis/{jid}/detections?skip=0&limit=15").json()

    bundle = {
        "flagship_job_id": jid,
        "flagship_video_id": vid,
        "health": client.get("/api/health").json(),
        "system_status": client.get("/api/system/status").json(),
        "dashboard_stats": client.get("/api/dashboard/stats").json(),
        "jobs": filtered_jobs,
        "videos": filtered_videos,
        "calibration": client.get(f"/api/analysis/{jid}/calibration").json(),
        "pitch": pitch_timeline[0] if pitch_timeline else client.get(f"/api/analysis/{jid}/pitch").json(),
        "pitch_timeline": pitch_timeline,
        "players": players_data,
        "teams": client.get(f"/api/analysis/{jid}/teams").json(),
        "formation": client.get(f"/api/analysis/{jid}/formation").json(),
        "possession": client.get(f"/api/analysis/{jid}/possession").json(),
        "insights": client.get(f"/api/analysis/{jid}/insights").json(),
        "summary": summary,
        "tracks": client.get(f"/api/analysis/{jid}/tracks").json(),
        "ball": client.get(f"/api/analysis/{jid}/ball").json(),
        "ball_trajectory": client.get(f"/api/analysis/{jid}/ball/trajectory").json(),
        "detections": detections_raw,
        "heatmaps": {
            "team_a": client.get(f"/api/analysis/{jid}/teams/Team A/heatmap").json(),
            "team_b": client.get(f"/api/analysis/{jid}/teams/Team B/heatmap").json(),
            "ball": client.get(f"/api/analysis/{jid}/ball/heatmap").json(),
            "player": client.get(f"/api/analysis/{jid}/players/{first_track_id}/heatmap").json(),
        },
        "cv_status": client.get("/api/cv/status").json(),
        "cv_models": client.get("/api/cv/models").json(),
        "cv_eval": client.post("/api/cv/evaluate/detection", json={"iou_threshold": 0.5}).json(),
    }

    target = FRONTEND_SRC_API / "mockData.json"
    with open(target, "w", encoding="utf-8") as f:
        json.dump(bundle, f, separators=(",", ":"))

    print(f"Exported complete bundle for job {jid} -> {target} ({target.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
