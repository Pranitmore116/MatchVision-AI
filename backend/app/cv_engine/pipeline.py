"""
Master Computer Vision processing pipeline for MatchVision AI.
Orchestrates frame reading, object detection, multi-object tracking,
team classification, ball tracking, video rendering, and result serialization.
"""
from pathlib import Path
from typing import Dict, Any, Optional, Callable, List
import time
import os
import cv2
import numpy as np

try:
    import torch
    # Maximize CPU core utilization for deep learning inference
    if hasattr(torch, "set_num_threads"):
        torch.set_num_threads(max(1, os.cpu_count() or 4))
except Exception:
    pass

from .config import cv_settings
from .video_reader import VideoReader
from .preprocessing.frame_sampler import FrameSampler
from .preprocessing.field_filter import FieldFilter
from .detection.yolo_detector import YOLOSoccerDetector
from .tracking.bytetrack_tracker import ByteTrackTracker
from .tracking.track_manager import TrackManager
from .tracking.player_reid import PersistentReIDManager
from .tracking.display_identity import DisplayIdentityManager
from .motion.camera_movement_estimator import CameraMovementEstimator
from .classification.team_classifier import TeamClassifier
from .ball.ball_detector import BallDetector
from .ball.ball_tracker import BallTracker
from .rendering.annotation_renderer import AnnotationRenderer
from .rendering.video_writer import AnnotatedVideoWriter
from .results.result_serializer import ResultSerializer
from .utilities.performance_monitor import PerformanceMonitor
from .utilities.logging_utils import get_cv_logger

logger = get_cv_logger("pipeline")


class SoccerCVPipeline:
    """
    Central CV pipeline executing end-to-end soccer video analysis.
    Integrates audience filtering, Layer A/B multi-object tracking, team classification,
    ball tracking, calibrated/image-space velocity metrics, and structured serialization.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        conf_threshold: float = 0.40,
        iou_threshold: float = 0.45,
        img_size: int = 640,
        device: Optional[str] = None,
    ):
        self.model_name = model_name or cv_settings.DEFAULT_MODEL_NAME
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.img_size = img_size
        self.device = device or cv_settings.device

        # Initialize detector
        self.detector = YOLOSoccerDetector(
            model_name_or_path=self.model_name,
            conf_threshold=self.conf_threshold,
            iou_threshold=self.iou_threshold,
            img_size=self.img_size,
            device=self.device,
        )

        # Initialize subcomponents
        self.field_filter = FieldFilter()
        self.tracker = ByteTrackTracker()
        self.track_manager = TrackManager()
        self.reid_manager = PersistentReIDManager()
        self.team_classifier = TeamClassifier()
        self.ball_detector = BallDetector()
        self.ball_tracker = BallTracker()
        self.camera_estimator = CameraMovementEstimator()
        self.display_manager = DisplayIdentityManager()
        self.renderer = AnnotationRenderer()

    def process_video(
        self,
        video_path: Path,
        output_video_path: Path,
        results_json_path: Path,
        config: Optional[Dict[str, Any]] = None,
        progress_callback: Optional[Callable[[float, str, str, float, int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """
        Execute full CV pipeline on a video file.
        
        Args:
            video_path: Path to original uploaded video
            output_video_path: Destination path for annotated MP4
            results_json_path: Destination path for structured JSON results
            config: Optional override dictionary (sample_rate, conf, mode, etc.)
            progress_callback: fn(percent, stage, message, fps, current_frame, total_frames)
            cancel_check: fn() -> bool, returns True if job was cancelled
            
        Returns:
            Dictionary containing processing metadata and analysis summaries.
        """
        config = config or {}
        mode = config.get("processing_mode", "standard").lower()
        sample_rate = FrameSampler.get_sample_rate(
            mode=mode,
            requested_rate=config.get("frame_sample_rate", 1),
        )
        conf_thresh = float(config.get("detection_confidence", self.conf_threshold))
        max_frames_cap = config.get("max_frames", None)

        # Optimize YOLO inference scale according to selected speed mode
        if mode == "fast":
            self.detector.img_size = min(self.img_size, 384)
        elif mode == "detailed":
            self.detector.img_size = max(self.img_size, 640)
        else:
            self.detector.img_size = self.img_size

        logger.info(
            f"Starting CV pipeline for '{video_path.name}' "
            f"(mode={mode}, sample_rate={sample_rate}, conf={conf_thresh}, imgsz={self.detector.img_size}, device={self.device})"
        )

        # Reset states
        self.tracker.reset()
        self.reid_manager.reset()
        self.team_classifier.reset()
        self.field_filter.reset()
        self.ball_tracker.reset()
        self.camera_estimator.reset()
        self.display_manager.reset()

        # Configure renderer based on job configuration
        renderer_kwargs = {
            "show_boxes": config.get("show_boxes", True),
            "show_markers": config.get("show_markers", False),
            "show_trajectories": config.get("show_trajectories", False),
            "show_hud": config.get("show_hud", True),
            "show_ids": config.get("show_ids", True),
            "show_speed": config.get("show_speed", True),
            "show_distance": config.get("show_distance", True),
            "show_possession_card": config.get("show_possession_card", True),
            "show_ball_indicator": config.get("show_ball_indicator", True),
        }
        self.renderer = AnnotationRenderer(**renderer_kwargs)

        reader: Optional[VideoReader] = None
        writer: Optional[AnnotatedVideoWriter] = None

        try:
            # Step 1: Open video stream
            reader = VideoReader(video_path).open()
            metadata = reader.get_metadata()
            total_video_frames = reader.frame_count
            target_process_frames = (
                min(total_video_frames // sample_rate, max_frames_cap)
                if max_frames_cap
                else total_video_frames // sample_rate
            )

            monitor = PerformanceMonitor(total_frames=target_process_frames)
            monitor.start()

            # Calibration state check using central PhysicalMeasurementService
            from ..services.physical_measurement_service import physical_measurement_service
            from ..tactical_engine.pitch.calibration_manager import CalibrationManager

            homography_list = config.get("homography_matrix")
            calib_val = physical_measurement_service.validate_calibration(homography_list)
            is_calibrated = calib_val.is_valid
            H = calib_val.H_matrix if is_calibrated else None

            if not is_calibrated:
                # Automated broadcast camera perspective calibration tailored to video resolution
                calib_mgr = CalibrationManager()
                auto_H = calib_mgr.get_auto_camera_homography(reader.width, reader.height)
                auto_calib_val = physical_measurement_service.validate_calibration(auto_H.flatten().tolist())
                if auto_calib_val.is_valid:
                    is_calibrated = True
                    H = auto_calib_val.H_matrix
                    logger.info(f"Initialized automated broadcast camera perspective calibration ({reader.width}x{reader.height}).")

            # Step 2: Initialize Video Writer
            # Target output frame size matches input video
            writer = AnnotatedVideoWriter(
                output_path=output_video_path,
                fps=reader.fps / sample_rate if sample_rate > 1 else reader.fps,
                frame_size=(reader.width, reader.height),
            ).open()

            frames_data: List[Dict[str, Any]] = []
            total_detections_count = 0
            total_ball_detections_count = 0
            track_motion: Dict[int, Dict[str, Any]] = {}
            cached_jersey_colors: Dict[int, np.ndarray] = {}
            possession_counts: Dict[str, int] = {"team_a": 0, "team_b": 0}
            current_possession: Dict[str, float] = {"team_a": 50.0, "team_b": 50.0}

            # Step 3: Stream & Process Frames
            for frame_idx, timestamp, frame in reader.read_frames(
                sample_rate=sample_rate, max_frames=max_frames_cap
            ):
                # Check for user cancellation request
                if cancel_check and cancel_check():
                    logger.info("Pipeline processing aborted by user cancellation.")
                    raise InterruptedError("Job cancelled by user.")

                # A. Raw Object Detection (lowered confidence floor feeds ByteTrack Stage 2 to prevent missing distant/blurry players)
                det_conf_floor = min(0.12, conf_thresh * 0.35)
                raw_detections = self.detector.detect(
                    frame=frame,
                    frame_idx=frame_idx,
                    timestamp=timestamp,
                    conf_threshold=det_conf_floor,
                )
                total_detections_count += len(raw_detections)

                # B. Background Optical Flow & Camera Cut Detection
                raw_person_bboxes = [d.bbox for d in raw_detections if d.class_name != "ball"]
                cam_dx, cam_dy, is_camera_cut = self.camera_estimator.estimate_frame_movement(frame, raw_person_bboxes)

                # C. Spectator & Audience Filtering (refresh pitch mask on camera cuts)
                valid_detections, spectator_detections = self.field_filter.filter_and_classify_detections(
                    raw_detections, frame, strict_pitch_check=True, force_mask_refresh=is_camera_cut
                )

                # Separate pitch players and ball candidates, suppressing overlapping duplicate/partial boxes
                raw_player_candidates = [d for d in valid_detections if d.class_name in ("player", "goalkeeper", "referee")]
                raw_player_candidates.sort(key=lambda d: d.confidence, reverse=True)
                player_candidates = []
                for cand in raw_player_candidates:
                    cx1, cy1, cx2, cy2 = cand.bbox
                    c_area = max(1.0, (cx2 - cx1) * (cy2 - cy1))
                    is_duplicate_box = False
                    for kept in player_candidates:
                        kx1, ky1, kx2, ky2 = kept.bbox
                        ix1, iy1 = max(cx1, kx1), max(cy1, ky1)
                        ix2, iy2 = min(cx2, kx2), min(cy2, ky2)
                        if ix2 > ix1 and iy2 > iy1:
                            inter = (ix2 - ix1) * (iy2 - iy1)
                            k_area = max(1.0, (kx2 - kx1) * (ky2 - ky1))
                            iou = inter / max(1.0, c_area + k_area - inter)
                            iomin = inter / min(c_area, k_area)
                            if iou > 0.45 or iomin > 0.65:
                                is_duplicate_box = True
                                break
                    if not is_duplicate_box:
                        player_candidates.append(cand)
                predicted_ball_pos = self.ball_tracker.get_predicted_position()
                ball_candidate = self.ball_detector.filter_ball_candidates(
                    valid_detections, predicted_pos=predicted_ball_pos
                )
                if ball_candidate:
                    total_ball_detections_count += 1

                # D. Layer A: Multi-Object Tracking (ByteTrack with pan compensation & cut reset)
                active_tracks = self.tracker.update(
                    detections=player_candidates,
                    frame_idx=frame_idx,
                    timestamp=timestamp,
                    camera_shift=(cam_dx, cam_dy),
                    is_camera_cut=is_camera_cut,
                )

                # Precompute calibrated pitch positions for GK box checks & cross-cut Re-ID
                pitch_positions: Dict[int, tuple] = {}
                if is_calibrated and H is not None and active_tracks:
                    pts = np.array([[[t.bottom_center[0], t.bottom_center[1]]] for t in active_tracks], dtype=np.float32)
                    proj = cv2.perspectiveTransform(pts, H)
                    for idx_t, t in enumerate(active_tracks):
                        pitch_positions[t.track_id] = (float(proj[idx_t, 0, 0]), float(proj[idx_t, 0, 1]))

                # E. Team Classification & Temporal Smoothing
                color_features: Dict[int, np.ndarray] = {}
                try:
                    self.team_classifier.process_frame_tracks(
                        frame=frame,
                        tracks=active_tracks,
                        frame_idx=frame_idx,
                        pitch_positions=pitch_positions,
                    )
                    # Extract 6D jersey + shorts appearance vectors for Re-ID (cached for speed)
                    for t in active_tracks:
                        if t.track_id in cached_jersey_colors and (frame_idx % 12 != 0):
                            color_features[t.track_id] = cached_jersey_colors[t.track_id]
                        else:
                            emb = self.team_classifier.extractor.extract_appearance_embedding(frame, t.bbox)
                            if emb is not None:
                                cached_jersey_colors[t.track_id] = emb
                                color_features[t.track_id] = emb
                except Exception as e:
                    logger.warning(f"Team classification error on frame {frame_idx}: {e}")

                # F. Layer B: Persistent Match Re-Identification
                try:
                    self.reid_manager.update_frame_identities(
                        tracks=active_tracks,
                        frame_idx=frame_idx,
                        timestamp=timestamp,
                        color_features=color_features,
                        is_camera_cut=is_camera_cut,
                        pitch_positions=pitch_positions,
                    )
                except Exception as e:
                    logger.warning(f"Re-ID association error on frame {frame_idx}: {e}")

                # G. Stable Sequential Display Jersey Numbers (1, 2, 3...)
                self.display_manager.assign_display_identities(active_tracks, frame_idx=frame_idx)

                # H. Online Individual Speed and Cumulative Distance Calculation
                for t in active_tracks:
                    u, v = t.bottom_center

                    if is_calibrated and H is not None:
                        src_pt = np.array([[[u, v]]], dtype=np.float32)
                        dst_pt = cv2.perspectiveTransform(src_pt, H)
                        curr_x, curr_y = float(dst_pt[0, 0, 0]), float(dst_pt[0, 0, 1])

                        if t.track_id not in track_motion:
                            track_motion[t.track_id] = {
                                "last_u": u,
                                "last_v": v,
                                "last_pos": (curr_x, curr_y),
                                "last_timestamp": timestamp,
                                "cum_dist": 0.0,
                                "smoothed_speed": 0.0,
                            }
                            t.speed_instant = 0.0
                            t.distance_cumulative = 0.0
                            t.speed_unit = "km/h"
                            t.distance_unit = "m"
                            t.is_calibrated = True
                        else:
                            motion = track_motion[t.track_id]
                            dt = timestamp - motion["last_timestamp"]
                            if 0.0 < dt <= 1.5 and not is_camera_cut:
                                # Compensate for background camera movement:
                                # Where would the player's previous ground contact point be on the current frame
                                # if the player remained stationary on the pitch?
                                u_expected_static = motion.get("last_u", u) + cam_dx
                                v_expected_static = motion.get("last_v", v) + cam_dy

                                static_pt = cv2.perspectiveTransform(
                                    np.array([[[u_expected_static, v_expected_static]]], dtype=np.float32), H
                                )
                                static_x = float(static_pt[0, 0, 0])
                                static_y = float(static_pt[0, 0, 1])

                                # Ground displacement on the metric pitch relative to the grass
                                dx = curr_x - static_x
                                dy = curr_y - static_y
                                disp_m = float(np.hypot(dx, dy))

                                # Bounding box detector jitter deadband: filter out sub-14cm micro-wobble
                                if disp_m < 0.14:
                                    disp_m = 0.0
                                    inst_speed_ms = 0.0
                                else:
                                    inst_speed_ms = disp_m / dt if dt > 0 else 0.0

                                # Physiological sprint speed ceiling (10.5 m/s = 37.8 km/h)
                                # Discard impossible tracking glitches / box jumps
                                if inst_speed_ms <= 10.5:
                                    speed_kmh = inst_speed_ms * 3.6
                                    # Low-speed stationary snap: players walking/stationary (< 1.5 km/h) decay quickly
                                    if speed_kmh < 1.5:
                                        motion["smoothed_speed"] = 0.50 * motion["smoothed_speed"]
                                        if motion["smoothed_speed"] < 0.5:
                                            motion["smoothed_speed"] = 0.0
                                    else:
                                        motion["cum_dist"] += disp_m
                                        motion["smoothed_speed"] = 0.70 * motion["smoothed_speed"] + 0.30 * speed_kmh

                            motion["last_u"] = u
                            motion["last_v"] = v
                            motion["last_pos"] = (curr_x, curr_y)
                            motion["last_timestamp"] = timestamp

                            t.speed_instant = round(motion["smoothed_speed"], 1) if motion.get("smoothed_speed") is not None else 0.0
                            t.distance_cumulative = round(motion["cum_dist"], 1) if motion.get("cum_dist") is not None else 0.0
                            t.speed_unit = "km/h"
                            t.distance_unit = "m"
                            t.is_calibrated = True
                    else:
                        # Uncalibrated: strictly do NOT invent physical km/h or meters
                        curr_x, curr_y = u, v
                        if t.track_id not in track_motion:
                            track_motion[t.track_id] = {
                                "last_pos": (curr_x, curr_y),
                                "last_timestamp": timestamp,
                                "cum_dist_px": 0.0,
                                "smoothed_speed_px": 0.0,
                            }
                        else:
                            motion = track_motion[t.track_id]
                            dt = timestamp - motion["last_timestamp"]
                            if 0.0 < dt <= 1.5 and not is_camera_cut:
                                raw_dx = curr_x - motion["last_pos"][0]
                                raw_dy = curr_y - motion["last_pos"][1]
                                comp_dx = raw_dx - cam_dx
                                comp_dy = raw_dy - cam_dy
                                disp_px = float(np.hypot(comp_dx, comp_dy))
                                if disp_px > 1.3:
                                    motion["cum_dist_px"] += disp_px
                                    inst_speed_px = disp_px / dt if dt > 0 else 0.0
                                    motion["smoothed_speed_px"] = 0.60 * motion["smoothed_speed_px"] + 0.40 * inst_speed_px

                            motion["last_pos"] = (curr_x, curr_y)
                            motion["last_timestamp"] = timestamp

                        t.speed_instant = None
                        t.distance_cumulative = None
                        t.speed_unit = None
                        t.distance_unit = None
                        t.is_calibrated = False

                # Update track manager statistics
                self.track_manager.record_frame_tracks(active_tracks)

                # I. Ball Tracking & Dynamic Possession Accumulation
                ball_point = self.ball_tracker.update(
                    candidate=ball_candidate,
                    frame_idx=frame_idx,
                    timestamp=timestamp,
                    active_players=active_tracks,
                )
                if ball_point and ball_point.closest_player_id is not None:
                    poss_track = next((t for t in active_tracks if t.track_id == ball_point.closest_player_id), None)
                    if poss_track and poss_track.team in ("team_a", "team_b"):
                        possession_counts[poss_track.team] += 1

                total_poss = possession_counts["team_a"] + possession_counts["team_b"]
                if total_poss > 0:
                    pos_a = round(100.0 * possession_counts["team_a"] / total_poss, 1)
                    pos_b = round(100.0 * possession_counts["team_b"] / total_poss, 1)
                else:
                    pos_a, pos_b = 50.0, 50.0
                current_possession = {"team_a": pos_a, "team_b": pos_b}

                # J. Broadcast Annotation Rendering
                annotated_frame = self.renderer.render_frame(
                    frame=frame,
                    tracks=active_tracks,
                    ball_point=ball_point,
                    frame_idx=frame_idx,
                    fps=monitor.current_fps,
                    is_calibrated=is_calibrated,
                    possession_stats=current_possession,
                )

                # K. Write Output Video Frame
                writer.write_frame(annotated_frame)

                # Record frame statistics for JSON serialization
                frame_record = {
                    "frame_idx": frame_idx,
                    "timestamp": round(timestamp, 3) if timestamp is not None else 0.0,
                    "detections_count": len(raw_detections),
                    "active_tracks_count": len(active_tracks),
                    "tracks": [t.to_dict() for t in active_tracks],
                    "ball": ball_point.to_dict() if ball_point else None,
                }
                frames_data.append(frame_record)

                # Step 4: Progress Reporting
                monitor.tick_frame()
                if progress_callback:
                    pct = monitor.progress_percentage
                    stage = "processing"
                    confirmed_now = sum(1 for p in self.reid_manager.players.values() if p.confirmed)
                    msg = (
                        f"Processing frame {monitor.processed_frames}/{target_process_frames} "
                        f"({monitor.overall_fps:.1f} FPS, {len(active_tracks)} active, "
                        f"{confirmed_now} confirmed identities)"
                    )
                    progress_callback(pct, stage, msg, monitor.overall_fps, monitor.processed_frames, target_process_frames)

            # Step 5: Finalize & Consolidate Fragmented Identities
            monitor.finish()
            id_remap = self.reid_manager.consolidate_identities()

            # Sync consolidated persistent IDs, teams, and roles into frame history
            if id_remap:
                for fr in frames_data:
                    for trk in fr.get("tracks", []):
                        tid = trk.get("track_id")
                        new_pid = self.reid_manager.track_to_persistent.get(tid) or id_remap.get(trk.get("persistent_id"))
                        if new_pid and new_pid in self.reid_manager.players:
                            auth_p = self.reid_manager.players[new_pid]
                            trk["persistent_id"] = new_pid
                            trk["display_id"] = new_pid
                            trk["team"] = auth_p.team
                            trk["class_name"] = auth_p.role

            # Compile summaries
            tracks_summary = self.track_manager.get_track_summary()
            ball_summary = self.ball_tracker.get_summary()
            reid_summary = self.reid_manager.get_summary()
            disp_summary = self.display_manager.get_summary()

            estimated_players = reid_summary.get("estimated_unique_players", 0)
            team_a_count = reid_summary.get("team_a_players", 0)
            team_b_count = reid_summary.get("team_b_players", 0)
            ref_count = reid_summary.get("referees", 0)
            gk_count = reid_summary.get("goalkeepers", 0)
            unknown_count = reid_summary.get("unknown_players", 0)
            short_term_tracklets_count = tracks_summary.get("unique_tracks", 0)

            # Reconcile tracks_summary team_distribution directly with authoritative reid_summary
            tracks_summary["team_distribution"] = {
                "Team A": team_a_count,
                "Team B": team_b_count,
            }
            if ref_count > 0:
                tracks_summary["team_distribution"]["Referee"] = ref_count
            if gk_count > 0:
                tracks_summary["team_distribution"]["Goalkeeper"] = gk_count
            if unknown_count > 0:
                tracks_summary["team_distribution"]["Unknown"] = unknown_count

            # Synchronize each track in tracks_summary to authoritative persistent team/role
            for trk_item in tracks_summary.get("tracks", []):
                tid = trk_item.get("track_id")
                pid = self.reid_manager.track_to_persistent.get(tid) or id_remap.get(trk_item.get("persistent_id"))
                if pid and pid in self.reid_manager.players:
                    auth_p = self.reid_manager.players[pid]
                    trk_item["persistent_id"] = pid
                    trk_item["display_id"] = pid
                    trk_item["team"] = auth_p.team
                    trk_item["class_name"] = auth_p.role

            summary_metadata = {
                "video_filename": video_path.name,
                "video_width": reader.width if reader else 1280,
                "video_height": reader.height if reader else 720,
                "video_fps": reader.fps if reader else 25.0,
                "video_duration_seconds": reader.duration if reader else 0.0,
                "model_name": self.model_name,
                "device_used": self.device,
                "sample_rate": sample_rate,
                "conf_threshold": conf_thresh,
                "processed_frames": monitor.processed_frames,
                "total_video_frames": total_video_frames,
                "processing_time_seconds": round(monitor.elapsed_seconds, 2) if monitor.elapsed_seconds is not None else 0.0,
                "average_fps": round(monitor.overall_fps, 2) if monitor.overall_fps is not None else 0.0,
                "total_detections": total_detections_count,
                "short_term_tracklets": short_term_tracklets_count,
                "unique_tracks": short_term_tracklets_count,
                "estimated_unique_players": estimated_players,
                "team_a_players": team_a_count,
                "team_b_players": team_b_count,
                "referees": ref_count,
                "goalkeepers": gk_count,
                "unknown_players": unknown_count,
                "total_persistent_identities": reid_summary.get("total_persistent_identities", estimated_players + ref_count),
                "possession_stats": current_possession,
                "is_calibrated": is_calibrated,
                "homography_matrix": H.flatten().tolist() if H is not None else None,
                "telemetry_unit_speed": "km/h" if is_calibrated else "px/s",
                "telemetry_unit_distance": "m" if is_calibrated else "px",
                "reid_summary": reid_summary,
                "ball_detections": total_ball_detections_count,
                "output_video_path": str(output_video_path.name),
                "results_json_path": str(results_json_path.name),
            }

            # Step 6: Serialize structured results to JSON
            serializer = ResultSerializer(results_json_path)
            serializer.save_analysis_results(
                metadata=summary_metadata,
                frames_data=frames_data,
                tracks_summary=tracks_summary,
                ball_summary=ball_summary,
            )

            logger.info(
                f"CV pipeline finished successfully in {monitor.elapsed_seconds:.1f}s "
                f"({monitor.overall_fps:.1f} avg FPS). Saved: {output_video_path.name}"
            )
            return summary_metadata

        finally:
            # Ensure capture and writer handles are always safely closed
            if reader is not None:
                try:
                    reader.close()
                except Exception:
                    pass
            if writer is not None:
                try:
                    writer.release()
                except Exception:
                    pass
