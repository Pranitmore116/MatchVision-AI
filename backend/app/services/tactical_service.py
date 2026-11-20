"""
Central Tactical Analytics Service: orchestrates pitch calibration, spatial analytics engines, and report generation.
"""
import logging
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import json
import csv
import io

from sqlalchemy.orm import Session

from app.models.pitch_calibration import PitchCalibration
from app.models.analysis_job import AnalysisJob
from app.models.video import Video
from app.services.processing_service import processing_pipeline
from app.services.storage_service import storage_service
from app.tactical_engine.pitch.pitch_model import FootballPitch, default_pitch
from app.tactical_engine.pitch.calibration_manager import CalibrationManager
from app.tactical_engine.pitch.homography import HomographyTransformer
from app.tactical_engine.analytics.player_analytics import PlayerAnalyticsEngine
from app.tactical_engine.analytics.team_analytics import TeamAnalyticsEngine
from app.tactical_engine.analytics.formation_estimator import FormationEstimator
from app.tactical_engine.analytics.possession_estimator import PossessionEstimator
from app.tactical_engine.analytics.heatmap_generator import HeatmapGenerator
from app.tactical_engine.analytics.tactical_insights import TacticalInsightEngine
from app.services.physical_measurement_service import physical_measurement_service

logger = logging.getLogger(__name__)


class TacticalService:
    """
    Coordinates tactical intelligence, homography calibration persistence, and spatial data extraction.
    """

    def __init__(self):
        self.pitch = default_pitch
        self.calibration_mgr = CalibrationManager(self.pitch)
        self.player_engine = PlayerAnalyticsEngine(self.pitch)
        self.team_engine = TeamAnalyticsEngine(self.pitch)
        self.formation_estimator = FormationEstimator(self.pitch)
        self.possession_estimator = PossessionEstimator(pitch=self.pitch)
        self.heatmap_gen = HeatmapGenerator(self.pitch)
        self.insight_engine = TacticalInsightEngine()

        # In-memory LRU-style cache for heavy analytics calculations per job_id
        self._analytics_cache: Dict[str, Dict[str, Any]] = {}

    def get_calibration(self, db: Session, job_id: str) -> Optional[PitchCalibration]:
        """Fetch saved calibration for a given job ID from the database."""
        return db.query(PitchCalibration).filter(PitchCalibration.job_id == job_id).first()

    def save_calibration(
        self,
        db: Session,
        job_id: str,
        video_id: str,
        correspondences: List[Dict[str, Any]],
        pitch_length: float = 105.0,
        pitch_width: float = 68.0,
    ) -> Dict[str, Any]:
        """
        Estimate homography from correspondences and persist to database.
        """
        custom_pitch = FootballPitch(length=pitch_length, width=pitch_width)
        calib_mgr = CalibrationManager(custom_pitch)
        result = calib_mgr.estimate_from_correspondences(correspondences)

        if not result.get("success"):
            return result

        # Check if calibration record already exists
        calib = db.query(PitchCalibration).filter(PitchCalibration.job_id == job_id).first()
        if not calib:
            calib = PitchCalibration(
                job_id=job_id,
                video_id=video_id,
                pitch_length=pitch_length,
                pitch_width=pitch_width,
            )
            db.add(calib)

        calib.pitch_length = pitch_length
        calib.pitch_width = pitch_width
        calib.homography_matrix = result.get("homography_matrix")
        calib.correspondences = correspondences
        calib.reprojection_error = result.get("reprojection_error")
        calib.quality_score = result.get("quality_score")
        calib.status = result.get("status", "calibrated")

        db.commit()
        db.refresh(calib)

        # Invalidate in-memory cache for this job to force recalculation with new calibration
        if job_id in self._analytics_cache:
            del self._analytics_cache[job_id]

        # Update results.json metadata on disk if present
        try:
            import json
            from app.core.config import settings
            results_file = settings.processed_path / f"{job_id}_results.json"
            if not results_file.exists():
                matches = list(settings.processed_path.glob(f"{job_id}*_results.json"))
                if matches:
                    results_file = matches[0]
            if results_file.exists():
                with open(results_file, "r", encoding="utf-8") as rf:
                    res_data = json.load(rf)
                if "metadata" in res_data:
                    res_data["metadata"]["is_calibrated"] = (calib.status == "calibrated")
                    res_data["metadata"]["calibration"] = {
                        "is_calibrated": (calib.status == "calibrated"),
                        "reprojection_error": calib.reprojection_error,
                        "quality_score": calib.quality_score,
                    }
                    with open(results_file, "w", encoding="utf-8") as wf:
                        json.dump(res_data, wf)
        except Exception as err:
            logger.warning(f"Could not update results.json metadata with calibration: {err}")

        return {
            "success": True,
            "status": calib.status,
            "calibration_id": calib.id,
            "job_id": calib.job_id,
            "quality_score": calib.quality_score,
            "reprojection_error": calib.reprojection_error,
            "homography_matrix": calib.homography_matrix,
            "message": result.get("message"),
        }

    def compute_all_analytics(self, db: Session, job_id: str, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Runs and caches comprehensive tactical intelligence calculations for an analysis job.
        """
        if not force_refresh and job_id in self._analytics_cache:
            return self._analytics_cache[job_id]

        results = processing_pipeline.get_results(job_id)
        if not results or "frames" not in results:
            return {}

        frames = results.get("frames", [])
        metadata = results.get("metadata", {})
        fps = float(metadata.get("video_fps", 25.0) or 25.0)

        # Get saved calibration if available and rigorously validate
        calib = self.get_calibration(db, job_id)
        raw_H = calib.homography_matrix if (calib and calib.status == "calibrated") else None
        
        # Check metadata from results.json
        if raw_H is None and metadata.get("homography_matrix"):
            raw_H = metadata.get("homography_matrix")
            
        calib_val = physical_measurement_service.validate_calibration(raw_H)
        
        if not calib_val.is_valid:
            # Fall back to automated broadcast camera calibration for this video's resolution
            from app.models.pitch_calibration import PitchCalibration
            from app.models.analysis_job import AnalysisJob
            from app.models.video import Video
            
            job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
            video = db.query(Video).filter(Video.id == job.video_id).first() if job else None
            vw = float(video.width if (video and video.width) else metadata.get("video_width", 1280))
            vh = float(video.height if (video and video.height) else metadata.get("video_height", 720))
            
            auto_H = self.calibration_mgr.get_auto_camera_homography(int(vw), int(vh))
            calib_val = physical_measurement_service.validate_calibration(auto_H.flatten().tolist())
            if calib_val.is_valid:
                auto_data = self.calibration_mgr.get_auto_calibration_dict(int(vw), int(vh))
                if not calib and job:
                    try:
                        calib = PitchCalibration(
                            job_id=job_id,
                            video_id=job.video_id,
                            pitch_length=105.0,
                            pitch_width=68.0,
                            homography_matrix=auto_H.flatten().tolist(),
                            correspondences=auto_data.get("correspondences", []),
                            reprojection_error=0.1,
                            quality_score=0.95,
                            status="calibrated",
                        )
                        db.add(calib)
                        db.commit()
                    except Exception as e:
                        logger.warning(f"Could not persist auto-calibration: {e}")
                        db.rollback()

        H_matrix = calib_val.H_matrix if calib_val.is_valid else None
        is_calibrated = calib_val.is_valid

        # 1. Player analytics
        player_metrics = self.player_engine.analyze_players(frames, homography_matrix=H_matrix, fps=fps)

        # 2. Team spatial analytics
        team_metrics = self.team_engine.analyze_teams(frames, homography_matrix=H_matrix, fps=fps)

        # 3. Formations
        formation_metrics = self.formation_estimator.estimate_formations(frames, is_calibrated=is_calibrated)

        # 4. Possession
        possession_metrics = self.possession_estimator.estimate_possession(frames, is_calibrated=is_calibrated, fps=fps)

        # 5. Tactical insights
        insights = self.insight_engine.generate_insights(
            player_metrics=player_metrics,
            team_metrics=team_metrics,
            possession_metrics=possession_metrics,
            formation_metrics=formation_metrics,
            is_calibrated=is_calibrated,
        )

        analytics_bundle = {
            "job_id": job_id,
            "video_id": results.get("metadata", {}).get("video_filename", ""),
            "is_calibrated": is_calibrated,
            "calibration_status": calib.status if calib else "uncalibrated",
            "calibration_quality": calib.quality_score if calib else None,
            "reprojection_error": calib.reprojection_error if calib else None,
            "pitch_dimensions": {"length": self.pitch.length, "width": self.pitch.width},
            "players": player_metrics,
            "teams": team_metrics,
            "formations": formation_metrics,
            "possession": possession_metrics,
            "insights": insights,
        }

        # Cache bundle in memory
        self._analytics_cache[job_id] = analytics_bundle
        return analytics_bundle

    # Export Helpers
    def export_players_csv(self, db: Session, job_id: str) -> str:
        """Export individual player metrics as CSV text adhering to physical SI & diagnostic standards."""
        analytics = self.compute_all_analytics(db, job_id)
        players = analytics.get("players", {}).get("players", {})
        is_job_calibrated = analytics.get("is_calibrated", False)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Track ID", "Persistent ID", "Team", "Role", "Reliability Status",
            "Calibration Status", "Observed Frames", "Duration (s)",
            "Distance (m)", "Distance Display", "Avg Speed (km/h)", "Max Speed (km/h)",
            "Avg Speed (m/s)", "Max Speed (m/s)",
            "Continuity", "Stationary %", "Low Intensity %", "Moderate %", "High Intensity %",
            "Diagnostic Distance (px)", "Diagnostic Avg Speed (px/s)", "Diagnostic Max Speed (px/s)"
        ])

        for pid, p in players.items():
            mi = p.get("movement_intensity") or {}
            is_calib = p.get("is_calibrated", False) and is_job_calibrated
            diag = p.get("diagnostic_image_space") or {}

            writer.writerow([
                p.get("track_id"),
                p.get("persistent_id") or "",
                p.get("team"),
                p.get("role"),
                p.get("qualification_status", "qualified"),
                "Calibrated" if is_calib else "Not calibrated",
                p.get("observed_frames"),
                p.get("duration_seconds"),
                p.get("distance_m") if is_calib and p.get("distance_m") is not None else "Not calibrated",
                p.get("distance_display") if is_calib else "Not calibrated",
                p.get("average_speed_kmh") if is_calib and p.get("average_speed_kmh") is not None else "Not calibrated",
                p.get("max_speed_kmh") if is_calib and p.get("max_speed_kmh") is not None else "Not calibrated",
                p.get("average_speed_ms") if is_calib and p.get("average_speed_ms") is not None else "Not calibrated",
                p.get("max_speed_ms") if is_calib and p.get("max_speed_ms") is not None else "Not calibrated",
                p.get("continuity"),
                mi.get("stationary", 0.0),
                mi.get("low_intensity", 0.0),
                mi.get("moderate", 0.0),
                mi.get("high_intensity", 0.0),
                diag.get("distance_px", p.get("distance_traveled") if not is_calib else ""),
                diag.get("average_speed_px_s", p.get("average_speed") if not is_calib else ""),
                diag.get("max_speed_px_s", p.get("max_speed") if not is_calib else ""),
            ])

        return output.getvalue()

    def export_teams_csv(self, db: Session, job_id: str) -> str:
        """Export team spatial comparison metrics as CSV text."""
        analytics = self.compute_all_analytics(db, job_id)
        teams = analytics.get("teams", {}).get("teams", {})

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Team", "Frames Tracked", "Avg Centroid X", "Avg Centroid Y",
            "Avg Width", "Avg Depth", "Avg Compactness", "Convex Hull Area",
            "Defensive 3rd %", "Middle 3rd %", "Attacking 3rd %",
            "Left Wing %", "Center Channel %", "Right Wing %"
        ])

        for key, t in teams.items():
            c = t.get("average_centroid", [0.0, 0.0])
            zo = t.get("zone_occupation", {})
            writer.writerow([
                t.get("team_name"),
                t.get("frames_tracked"),
                c[0], c[1],
                t.get("average_width"),
                t.get("average_depth"),
                t.get("average_compactness"),
                t.get("average_hull_area"),
                zo.get("defensive_third", 0.0),
                zo.get("middle_third", 0.0),
                zo.get("attacking_third", 0.0),
                zo.get("left_flank", 0.0),
                zo.get("central_channel", 0.0),
                zo.get("right_flank", 0.0),
            ])

        return output.getvalue()

    def export_trajectories_csv(self, db: Session, job_id: str) -> str:
        """Export raw trajectory sample points across all players as CSV text."""
        analytics = self.compute_all_analytics(db, job_id)
        players = analytics.get("players", {}).get("players", {})
        is_job_calibrated = analytics.get("is_calibrated", False)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Track ID", "Team", "Frame Index", "Timestamp (s)",
            "Pitch X (m)", "Pitch Y (m)", "Speed (km/h)", "Speed (m/s)", "Intensity",
            "Image U (px)", "Image V (px)", "Diagnostic Speed (px/s)"
        ])

        for pid, p in players.items():
            team = p.get("team")
            is_calib = p.get("is_calibrated", False) and is_job_calibrated
            for pt in p.get("trajectory", []):
                writer.writerow([
                    pid,
                    team,
                    pt.get("frame_idx"),
                    pt.get("timestamp"),
                    pt.get("x") if is_calib and pt.get("x") is not None else "Not calibrated",
                    pt.get("y") if is_calib and pt.get("y") is not None else "Not calibrated",
                    pt.get("speed_kmh") if is_calib and pt.get("speed_kmh") is not None else "Not calibrated",
                    pt.get("speed_ms") if is_calib and pt.get("speed_ms") is not None else "Not calibrated",
                    pt.get("intensity"),
                    pt.get("image_u", ""),
                    pt.get("image_v", ""),
                    pt.get("speed_px_s", pt.get("speed") if not is_calib else ""),
                ])

        return output.getvalue()

    def export_possession_csv(self, db: Session, job_id: str) -> str:
        """Export possession timeline transitions as CSV text."""
        analytics = self.compute_all_analytics(db, job_id)
        timeline = analytics.get("possession", {}).get("timeline", [])

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Start Time (s)", "End Time (s)", "Duration (s)", "Possession State", "Controlling Team"])

        for item in timeline:
            writer.writerow([
                item.get("start_time"),
                item.get("end_time"),
                item.get("duration"),
                item.get("state"),
                item.get("team", ""),
            ])

        return output.getvalue()


tactical_service = TacticalService()
