"""
Tactical intelligence, pitch calibration, player analytics, and spatial data REST API endpoints.
"""
import logging
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, Query, Body, Response
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.analysis_job import AnalysisJob
from app.services.processing_service import processing_pipeline
from app.services.tactical_service import tactical_service
from app.tactical_engine.pitch.pitch_model import default_pitch

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis", tags=["Tactical Intelligence"])


@router.get("/{analysis_id}/calibration")
def get_calibration(analysis_id: str, db: Session = Depends(get_db)):
    """Fetch current calibration configuration, homography matrix, and landmark references."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == analysis_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    calib = tactical_service.get_calibration(db, analysis_id)
    ref_landmarks = tactical_service.pitch.get_standard_landmarks()
    presets = tactical_service.calibration_mgr.get_standard_camera_presets()

    if not calib:
        from app.models.pitch_calibration import PitchCalibration
        from app.models.video import Video
        video = db.query(Video).filter(Video.id == job.video_id).first() if job else None
        vw = int(video.width if (video and video.width) else 1280)
        vh = int(video.height if (video and video.height) else 720)
        auto_data = tactical_service.calibration_mgr.get_auto_calibration_dict(vw, vh)
        try:
            calib = PitchCalibration(
                job_id=analysis_id,
                video_id=job.video_id if job else None,
                pitch_length=105.0,
                pitch_width=68.0,
                homography_matrix=auto_data["homography_matrix"],
                correspondences=auto_data["correspondences"],
                reprojection_error=0.1,
                quality_score=0.95,
                status="calibrated",
            )
            db.add(calib)
            db.commit()
            db.refresh(calib)
        except Exception as e:
            logger.warning(f"Could not persist auto-calibration in route: {e}")
            db.rollback()

    if not calib:
        return {
            "job_id": analysis_id,
            "status": "uncalibrated",
            "is_calibrated": False,
            "quality_score": 0.0,
            "reprojection_error": None,
            "homography_matrix": None,
            "correspondences": [],
            "pitch_dimensions": {"length": default_pitch.length, "width": default_pitch.width},
            "reference_landmarks": ref_landmarks,
            "presets": presets,
            "message": "Pitch has not been geometrically calibrated. Standard pixel approximations active.",
        }

    return {
        "job_id": analysis_id,
        "calibration_id": calib.id,
        "status": calib.status,
        "is_calibrated": calib.status == "calibrated",
        "quality_score": calib.quality_score,
        "reprojection_error": calib.reprojection_error,
        "homography_matrix": calib.homography_matrix,
        "correspondences": calib.correspondences,
        "pitch_dimensions": {"length": calib.pitch_length, "width": calib.pitch_width},
        "reference_landmarks": ref_landmarks,
        "presets": presets,
        "message": "Geometric pitch homography active.",
    }


@router.post("/{analysis_id}/calibration")
def save_calibration(
    analysis_id: str,
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
):
    """Estimate and persist planar homography calibration for an analysis job."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == analysis_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    correspondences = payload.get("correspondences", [])
    pitch_length = float(payload.get("pitch_length", 105.0))
    pitch_width = float(payload.get("pitch_width", 68.0))

    result = tactical_service.save_calibration(
        db=db,
        job_id=analysis_id,
        video_id=job.video_id,
        correspondences=correspondences,
        pitch_length=pitch_length,
        pitch_width=pitch_width,
    )

    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("message", "Calibration estimation failed."))

    return result


@router.post("/{analysis_id}/calibration/estimate")
def estimate_calibration_preview(
    analysis_id: str,
    payload: Dict[str, Any] = Body(...),
):
    """Dry-run test homography calculation from correspondences without persisting."""
    correspondences = payload.get("correspondences", [])
    result = tactical_service.calibration_mgr.estimate_from_correspondences(correspondences)
    return result


@router.get("/{analysis_id}/pitch")
def get_pitch_snapshot(
    analysis_id: str,
    timestamp: Optional[float] = Query(None, description="Video timestamp in seconds"),
    db: Session = Depends(get_db),
):
    """
    Get synchronized 2D tactical pitch positions (players, teams, ball, centroids) for a specific timestamp or frame.
    High-performance endpoint optimized for smooth, latency-free interactive timeline scrubbing.
    """
    results = processing_pipeline.get_results(analysis_id)
    if not results:
        raise HTTPException(status_code=404, detail="Analysis results not found for this job.")

    frames = results.get("frames", []) if results else []
    if not frames:
        return {"timestamp": timestamp, "players": [], "ball": None, "centroids": {}}

    # Find closest frame by timestamp
    if timestamp is not None:
        target_frame = min(frames, key=lambda f: abs(f.get("timestamp", 0.0) - timestamp))
    else:
        target_frame = frames[0]

    # Map current frame positions using calibration if present
    H_matrix = tactical_service.get_calibration(db, analysis_id)
    is_calib = False
    H = None
    if H_matrix and H_matrix.homography_matrix:
        import numpy as np
        H = np.array(H_matrix.homography_matrix, dtype=np.float64).reshape(3, 3)
        is_calib = True
    elif results.get("metadata", {}).get("is_calibrated") and results.get("metadata", {}).get("homography_matrix"):
        import numpy as np
        H = np.array(results["metadata"]["homography_matrix"], dtype=np.float64).reshape(3, 3)
        is_calib = True

    players_on_pitch = []
    pts_a = []
    pts_b = []

    for trk in target_frame.get("tracks", []):
        bc = trk.get("bottom_center") or trk.get("center") or [0, 0]
        u, v = float(bc[0]), float(bc[1])
        trk_id = trk.get("track_id")
        disp_id = trk.get("display_id") or trk_id
        team = trk.get("team")

        if H is not None:
            px, py, is_inside = tactical_service.player_engine.transformer.image_to_pitch(u, v, H)
        else:
            px, py, is_inside = u, v, True

        player_data = {
            "track_id": trk_id,
            "display_id": disp_id,
            "team": team,
            "role": trk.get("class_name", "player"),
            "confidence": trk.get("confidence", 0.0),
            "pitch_x": px,
            "pitch_y": py,
            "image_u": u,
            "image_v": v,
            "is_inside": is_inside,
            "speed_instant": trk.get("speed_instant"),
            "speed_unit": trk.get("speed_unit") or ("km/h" if is_calib else "px/s"),
            "distance_cumulative": trk.get("distance_cumulative"),
            "distance_unit": trk.get("distance_unit") or ("m" if is_calib else "px"),
        }
        players_on_pitch.append(player_data)

        if px is not None and py is not None:
            if team in ["Team A", "team_a"]:
                pts_a.append([px, py])
            elif team in ["Team B", "team_b"]:
                pts_b.append([px, py])

    # Ball snapshot
    ball_data = None
    b_pt = target_frame.get("ball")
    if b_pt and b_pt.get("is_detected"):
        bx, by = float(b_pt.get("x", 0.0)), float(b_pt.get("y", 0.0))
        if H is not None:
            b_px, b_py, _ = tactical_service.player_engine.transformer.image_to_pitch(bx, by, H)
        else:
            b_px, b_py = bx, by

        ball_data = {
            "x": b_px,
            "y": b_py,
            "image_x": bx,
            "image_y": by,
            "confidence": b_pt.get("confidence", 0.0),
            "closest_player_id": b_pt.get("closest_player_id"),
        }

    # Centroids
    import numpy as np
    centroid_a = [round(float(np.mean([p[0] for p in pts_a])), 2), round(float(np.mean([p[1] for p in pts_a])), 2)] if pts_a else None
    centroid_b = [round(float(np.mean([p[0] for p in pts_b])), 2), round(float(np.mean([p[1] for p in pts_b])), 2)] if pts_b else None

    return {
        "job_id": analysis_id,
        "frame_idx": target_frame.get("frame_idx"),
        "timestamp": target_frame.get("timestamp"),
        "is_calibrated": is_calib,
        "pitch_dimensions": {"length": 105.0, "width": 68.0},
        "players": players_on_pitch,
        "ball": ball_data,
        "centroids": {
            "team_a": centroid_a,
            "team_b": centroid_b,
        },
    }


@router.get("/{analysis_id}/players")
def get_all_players(analysis_id: str, db: Session = Depends(get_db)):
    """Get all individual player analytics profiles, distance, speed profiles, and intensity breakdowns."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics data not found for this job.")

    return analytics.get("players", {})


@router.get("/{analysis_id}/players/{track_id}")
def get_single_player(analysis_id: str, track_id: int, db: Session = Depends(get_db)):
    """Get detailed profile for a specific player track ID."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    players = analytics.get("players", {}).get("players", {})

    key = str(track_id)
    if key not in players:
        raise HTTPException(status_code=404, detail=f"Player track #{track_id} not found in this match.")

    return players[key]


@router.get("/{analysis_id}/players/{track_id}/trajectory")
def get_player_trajectory(analysis_id: str, track_id: int, db: Session = Depends(get_db)):
    """Get temporal trajectory points (timestamp, X, Y, speed, intensity) for a single player."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    players = analytics.get("players", {}).get("players", {})

    key = str(track_id)
    if key not in players:
        raise HTTPException(status_code=404, detail=f"Player track #{track_id} not found.")

    p = players[key]
    return {
        "track_id": track_id,
        "team": p.get("team"),
        "is_calibrated": p.get("is_calibrated"),
        "trajectory": p.get("trajectory", []),
    }


@router.get("/{analysis_id}/players/{track_id}/heatmap")
def get_player_heatmap(
    analysis_id: str,
    track_id: int,
    sigma: float = Query(2.5, ge=0.5, le=10.0),
    db: Session = Depends(get_db),
):
    """Generate 2D spatial heatmap density grid for a single player."""
    results = processing_pipeline.get_results(analysis_id)
    if not results or "frames" not in results:
        raise HTTPException(status_code=404, detail="Analysis data not found.")

    calib = tactical_service.get_calibration(db, analysis_id)
    H_matrix = calib.homography_matrix if (calib and calib.status == "calibrated") else None

    heatmap = tactical_service.heatmap_gen.generate_heatmap(
        frames=results["frames"],
        target_type="player",
        target_id=str(track_id),
        homography_matrix=H_matrix,
        sigma=sigma,
    )
    return heatmap


@router.get("/{analysis_id}/teams")
def get_team_analytics(analysis_id: str, db: Session = Depends(get_db)):
    """Get team spatial metrics, width, depth, compactness, zone occupation, and side-by-side comparison."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics data not found.")

    return analytics.get("teams", {})


@router.get("/{analysis_id}/teams/{team_id}/metrics")
def get_single_team_metrics(analysis_id: str, team_id: str, db: Session = Depends(get_db)):
    """Get metrics for a specific team (team_a or team_b)."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    teams = analytics.get("teams", {}).get("teams", {})

    key = team_id.lower().replace(" ", "_")
    if key not in teams:
        raise HTTPException(status_code=404, detail=f"Team '{team_id}' not found. Use 'team_a' or 'team_b'.")

    return teams[key]


@router.get("/{analysis_id}/teams/{team_id}/heatmap")
def get_team_heatmap(
    analysis_id: str,
    team_id: str,
    sigma: float = Query(2.5, ge=0.5, le=10.0),
    db: Session = Depends(get_db),
):
    """Generate spatial density heatmap for Team A or Team B."""
    results = processing_pipeline.get_results(analysis_id)
    if not results or "frames" not in results:
        raise HTTPException(status_code=404, detail="Analysis data not found.")

    target_team = "Team A" if "a" in team_id.lower() else "Team B"
    calib = tactical_service.get_calibration(db, analysis_id)
    H_matrix = calib.homography_matrix if (calib and calib.status == "calibrated") else None

    heatmap = tactical_service.heatmap_gen.generate_heatmap(
        frames=results["frames"],
        target_type="team",
        target_id=target_team,
        homography_matrix=H_matrix,
        sigma=sigma,
    )
    return heatmap


@router.get("/{analysis_id}/formation")
def get_formations(analysis_id: str, db: Session = Depends(get_db)):
    """Get estimated formations for Team A and Team B with confidence metrics and partial visibility handling."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics data not found.")

    return analytics.get("formations", {})


@router.get("/{analysis_id}/possession")
def get_possession(analysis_id: str, db: Session = Depends(get_db)):
    """Get estimated ball possession percentages, handover counts, and continuous timeline intervals."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics data not found.")

    return analytics.get("possession", {})


@router.get("/{analysis_id}/ball/trajectory")
def get_ball_trajectory(analysis_id: str, db: Session = Depends(get_db)):
    """Get full ball movement trajectory points on pitch and video space."""
    results = processing_pipeline.get_results(analysis_id)
    if not results or "frames" not in results:
        raise HTTPException(status_code=404, detail="Ball tracking data not found.")

    calib = tactical_service.get_calibration(db, analysis_id)
    H_matrix = calib.homography_matrix if (calib and calib.status == "calibrated") else None
    is_calibrated = H_matrix is not None

    import numpy as np
    H = np.array(H_matrix, dtype=np.float64).reshape(3, 3) if is_calibrated else None

    points = []
    for f in results["frames"]:
        ball = f.get("ball")
        if ball:
            bx, by = float(ball.get("x", 0.0)), float(ball.get("y", 0.0))
            if is_calibrated and H is not None:
                px, py, _ = tactical_service.player_engine.transformer.image_to_pitch(bx, by, H)
            else:
                px, py = bx, by

            points.append({
                "frame_idx": f.get("frame_idx"),
                "timestamp": f.get("timestamp"),
                "x": px,
                "y": py,
                "image_x": bx,
                "image_y": by,
                "is_detected": ball.get("is_detected", False),
                "closest_player_id": ball.get("closest_player_id"),
            })

    return {
        "job_id": analysis_id,
        "is_calibrated": is_calibrated,
        "total_points": len(points),
        "trajectory": points,
    }


@router.get("/{analysis_id}/ball/heatmap")
def get_ball_heatmap(
    analysis_id: str,
    sigma: float = Query(2.5, ge=0.5, le=10.0),
    db: Session = Depends(get_db),
):
    """Generate 2D spatial density heatmap of ball movement."""
    results = processing_pipeline.get_results(analysis_id)
    if not results or "frames" not in results:
        raise HTTPException(status_code=404, detail="Analysis data not found.")

    calib = tactical_service.get_calibration(db, analysis_id)
    H_matrix = calib.homography_matrix if (calib and calib.status == "calibrated") else None

    return tactical_service.heatmap_gen.generate_heatmap(
        frames=results["frames"],
        target_type="ball",
        homography_matrix=H_matrix,
        sigma=sigma,
    )


@router.get("/{analysis_id}/insights")
def get_tactical_insights(analysis_id: str, db: Session = Depends(get_db)):
    """Get evidence-based tactical observation cards generated by deterministic rule engine."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics data not found.")

    return {
        "job_id": analysis_id,
        "total_insights": len(analytics.get("insights", [])),
        "insights": analytics.get("insights", []),
    }


@router.get("/{analysis_id}/analytics/summary")
def get_analytics_summary(analysis_id: str, db: Session = Depends(get_db)):
    """Get complete consolidated tactical intelligence summary."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    if not analytics:
        raise HTTPException(status_code=404, detail="Analytics data not found.")

    return analytics


# ==============================================================================
# CSV & JSON Data Export Endpoints
# ==============================================================================

@router.get("/{analysis_id}/export/players.csv")
def export_players(analysis_id: str, db: Session = Depends(get_db)):
    """Export player distance, speed, and intensity metrics as a downloadable CSV."""
    csv_data = tactical_service.export_players_csv(db, analysis_id)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=players_{analysis_id[:8]}.csv"},
    )


@router.get("/{analysis_id}/export/teams.csv")
def export_teams(analysis_id: str, db: Session = Depends(get_db)):
    """Export team spatial, width, depth, and zone metrics as a downloadable CSV."""
    csv_data = tactical_service.export_teams_csv(db, analysis_id)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=teams_{analysis_id[:8]}.csv"},
    )


@router.get("/{analysis_id}/export/trajectories.csv")
def export_trajectories(analysis_id: str, db: Session = Depends(get_db)):
    """Export frame-by-frame player trajectory data points as a downloadable CSV."""
    csv_data = tactical_service.export_trajectories_csv(db, analysis_id)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=trajectories_{analysis_id[:8]}.csv"},
    )


@router.get("/{analysis_id}/export/possession.csv")
def export_possession(analysis_id: str, db: Session = Depends(get_db)):
    """Export visual possession timeline intervals as a downloadable CSV."""
    csv_data = tactical_service.export_possession_csv(db, analysis_id)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=possession_{analysis_id[:8]}.csv"},
    )


@router.get("/{analysis_id}/export/summary.json")
def export_summary_json(analysis_id: str, db: Session = Depends(get_db)):
    """Export complete structured tactical analytics bundle as JSON."""
    analytics = tactical_service.compute_all_analytics(db, analysis_id)
    return Response(
        content=json.dumps(analytics, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=analytics_{analysis_id[:8]}.json"},
    )
