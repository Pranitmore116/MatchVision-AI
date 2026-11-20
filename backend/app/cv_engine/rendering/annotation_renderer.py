"""
OpenCV annotation renderer for MatchVision AI.
High-visibility sports broadcast graphics:
- High-contrast player bounding boxes with team colors and corner accents.
- Telemetry badge with player number, team, speed in km/h, and distance in meters.
- High-visibility ball tracking indicator with floating pointer.
- Bottom-right tactical match possession card.
- Top HUD telemetry banner with real metric indicators (km/h & m).
- Designed for crystal-clear readability across different football video resolutions, lighting, and grass conditions.
"""
from typing import List, Tuple, Optional, Dict, Any
import cv2
import numpy as np

from ..config import cv_settings
from ..tracking.tracker_interface import TrackedObject
from ..ball.ball_tracker import BallPoint
from ..utilities.geometry import box_iou


def draw_text_with_outline(
    img: np.ndarray,
    text: str,
    pos: Tuple[int, int],
    font: int,
    scale: float,
    color: Tuple[int, int, int],
    outline_color: Tuple[int, int, int] = (10, 12, 18),
    thickness: int = 1,
    outline_thickness: int = 3,
) -> None:
    """Renders text with a dark outline for high contrast on pitch surfaces."""
    cv2.putText(img, text, pos, font, scale, outline_color, outline_thickness, cv2.LINE_AA)
    cv2.putText(img, text, pos, font, scale, color, thickness, cv2.LINE_AA)


def get_contrast_text_color(bgr: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """Returns dark or light text depending on background luminance."""
    b, g, r = bgr
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    return (15, 15, 15) if lum > 135 else (245, 245, 245)


class AnnotationRenderer:
    """
    Renders clean sports broadcast overlays onto video frames.
    Renders crisp player bounding boxes with real physical speed (km/h) and distance (m).
    """

    def __init__(
        self,
        show_boxes: bool = True,
        show_markers: bool = False,
        show_trajectories: bool = False,
        show_hud: bool = True,
        show_ids: bool = True,
        show_speed: bool = True,
        show_distance: bool = True,
        show_possession_card: bool = True,
        show_ball_indicator: bool = True,
        show_ball_trail: bool = False,
        trail_length: int = 20,
    ):
        self.show_boxes = show_boxes
        self.show_markers = show_markers
        self.show_trajectories = show_trajectories
        self.show_hud = show_hud
        self.show_ids = show_ids
        self.show_speed = show_speed
        self.show_distance = show_distance
        self.show_possession_card = show_possession_card
        self.show_ball_indicator = show_ball_indicator
        self.show_ball_trail = show_ball_trail
        self.trail_length = trail_length

    def get_team_color(self, team: Optional[str], class_name: str) -> Tuple[int, int, int]:
        """Resolve BGR color for rendering."""
        if class_name == "ball":
            return cv_settings.COLOR_BALL
        if class_name == "referee" or team in ("referee", "Referee", "REF"):
            return cv_settings.COLOR_REFEREE
        if class_name == "goalkeeper" or team in ("goalkeeper", "Goalkeeper", "GK"):
            return cv_settings.COLOR_GOALKEEPER

        if team in ("team_a", "Team A"):
            return cv_settings.COLOR_TEAM_A
        elif team in ("team_b", "Team B"):
            return cv_settings.COLOR_TEAM_B
        return cv_settings.COLOR_UNCLASSIFIED

    def get_team_display_name(self, team: Optional[str], class_name: str = "player") -> str:
        """Resolve clean broadcast team identity."""
        if class_name == "referee" or team in ("referee", "Referee", "REF"):
            return "REFEREE"
        if team in ("team_a", "Team A"):
            return "TEAM A"
        if team in ("team_b", "Team B"):
            return "TEAM B"
        return "UNKNOWN"

    def get_player_identity_string(self, t: TrackedObject) -> str:
        """Format player identity: P01 | TEAM A, R01 | REFEREE, P03 | TEAM A | GK, U01 | UNKNOWN."""
        disp_num = str(t.display_label or t.display_id or f"P{t.track_id:02d}")
        if not (disp_num.startswith("P") or disp_num.startswith("R") or disp_num.startswith("U")):
            if t.class_name == "referee" or t.team in ("referee", "Referee"):
                disp_num = f"R{disp_num}"
            else:
                disp_num = f"P{disp_num}"

        if t.class_name == "referee" or t.team in ("referee", "Referee"):
            return f"{disp_num} | REFEREE"
        elif t.class_name == "goalkeeper" or t.team in ("goalkeeper", "Goalkeeper"):
            team_str = "TEAM A" if t.team in ("team_a", "Team A") else ("TEAM B" if t.team in ("team_b", "Team B") else "TEAM UNKNOWN")
            return f"{disp_num} | {team_str} | GK"
        elif t.team in ("team_a", "Team A"):
            return f"{disp_num} | TEAM A"
        elif t.team in ("team_b", "Team B"):
            return f"{disp_num} | TEAM B"
        return f"{disp_num} | UNKNOWN"

    def get_player_badge_strings(self, t: TrackedObject) -> Tuple[str, str]:
        """
        Extract formatted telemetry strings for a player track adhering to physical SI standards.
        Returns: (speed_str, dist_str)
        """
        # Speed string (always clearly visible in km/h)
        if t.speed_instant is not None:
            unit = t.speed_unit or "km/h"
            speed_str = f"{t.speed_instant:.1f} {unit}" if self.show_speed else ""
        else:
            speed_str = "0.0 km/h" if self.show_speed else ""

        # Distance string (always clearly visible in meters)
        if t.distance_cumulative is not None:
            unit = t.distance_unit or "m"
            dist_str = f"{t.distance_cumulative:.1f} {unit}" if self.show_distance else ""
        else:
            dist_str = "0.0 m" if self.show_distance else ""

        return speed_str, dist_str

    def render_frame(
        self,
        frame: np.ndarray,
        tracks: List[TrackedObject],
        ball_point: Optional[BallPoint] = None,
        ball_trajectory: Optional[List[Any]] = None,
        frame_idx: int = 0,
        fps: float = 0.0,
        is_calibrated: bool = True,
        possession_stats: Optional[Dict[str, float]] = None,
        extra_hud_info: Optional[Dict[str, str]] = None,
    ) -> np.ndarray:
        """
        Draw high-visibility sports broadcast overlays:
        1. Ground trajectories (if toggled)
        2. High-contrast player bounding boxes with corner accents
        3. Telemetry badge: [ #ID Team ] and [ XX.X km/h | XX m ]
        4. Floating ball pointer and ring
        5. Tactical match possession card (bottom-right)
        6. Top HUD telemetry banner
        """
        out = frame.copy()
        font = cv2.FONT_HERSHEY_SIMPLEX

        # 1. Player Trajectory Trails (if enabled)
        if self.show_trajectories:
            for t in tracks:
                if t.class_name == "unknown":
                    continue
                color = self.get_team_color(t.team, t.class_name)
                pts = t.history[-self.trail_length:]
                if len(pts) >= 2:
                    for i in range(1, len(pts)):
                        p1 = (int(pts[i - 1][0]), int(pts[i - 1][1]))
                        p2 = (int(pts[i][0]), int(pts[i][1]))
                        thickness = max(1, int(1 + (i / len(pts)) * 2))
                        cv2.line(out, p1, p2, color, thickness, cv2.LINE_AA)

        # 2. Player Deduplication, Bounding Boxes, Ground-Contact Markers, and Telemetry Badges
        # Suppress overlapping duplicate bounding boxes (IoU > 0.70)
        confirmed_tracks = [t for t in tracks if t.class_name != "unknown"]
        confirmed_tracks.sort(key=lambda trk: (trk.hits, trk.confidence), reverse=True)
        unique_tracks: List[TrackedObject] = []
        for t in confirmed_tracks:
            is_dup = False
            for prev in unique_tracks:
                if box_iou(t.bbox, prev.bbox) > 0.70:
                    is_dup = True
                    break
            if not is_dup:
                unique_tracks.append(t)

        for t in unique_tracks:
            color = self.get_team_color(t.team, t.class_name)
            x1, y1, x2, y2 = [int(v) for v in t.bbox]
            w = max(1, x2 - x1)
            h = max(1, y2 - y1)
            cx = int((x1 + x2) / 2.0)

            # A. Small Circular Ground-Contact Marker beneath player's feet
            cv2.circle(out, (cx, y2), 4, (10, 14, 22), -1, cv2.LINE_AA)
            cv2.circle(out, (cx, y2), 3, color, -1, cv2.LINE_AA)
            cv2.circle(out, (cx, y2), 1, (255, 255, 255), -1, cv2.LINE_AA)

            # B. Primary: Clean Bounding Box with contrast borders
            if self.show_boxes:
                cv2.rectangle(out, (x1 - 1, y1 - 1), (x2 + 1, y2 + 1), (10, 12, 18), 1, cv2.LINE_AA)
                cv2.rectangle(out, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)
                if w >= 16 and h >= 24:
                    cv2.rectangle(out, (x1 + 1, y1 + 1), (x2 - 1, y2 - 1), (10, 12, 18), 1, cv2.LINE_AA)

                # Corner accent brackets
                c_len = max(4, min(14, int(w * 0.24)))
                cv2.line(out, (x1, y1), (x1 + c_len, y1), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x1, y1), (x1, y1 + c_len), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x2, y1), (x2 - c_len, y1), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x2, y1), (x2, y1 + c_len), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x1, y2), (x1 + c_len, y2), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x1, y2), (x1, y2 - c_len), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x2, y2), (x2 - c_len, y2), (255, 255, 255), 2, cv2.LINE_AA)
                cv2.line(out, (x2, y2), (x2, y2 - c_len), (255, 255, 255), 2, cv2.LINE_AA)

            # C. Structured Telemetry Badge positioned near player's feet
            # Format:
            # Line 1: #14 | TEAM A (or #14 | TEAM UNKNOWN)
            # Line 2: 8.4 km/h     (or Speed: N/A)
            # Line 3: 12.6 m       (or Distance: N/A)
            id_line = self.get_player_identity_string(t)
            speed_str, dist_str = self.get_player_badge_strings(t)

            lines = [id_line]
            if self.show_speed and speed_str:
                lines.append(speed_str)
            if self.show_distance and dist_str:
                lines.append(dist_str)

            # Responsive font scale for crisp text visibility across 720p / 1080p
            font_scale = max(0.38, min(0.50, out.shape[1] / 2800.0))
            text_sizes = [cv2.getTextSize(line, font, font_scale, 1)[0] for line in lines]
            max_line_w = max(sz[0] for sz in text_sizes)
            max_line_h = max(sz[1] for sz in text_sizes)

            badge_w = max_line_w + 16
            badge_h = len(lines) * (max_line_h + 5) + 8

            # Edge-aware vertical placement: default below ground-contact marker (y2 + 6)
            if y2 + 6 + badge_h <= out.shape[0] - 4:
                by1 = y2 + 6
                by2 = by1 + badge_h
            else:
                # Flip above head if near the bottom frame border
                by1 = max(4, y1 - badge_h - 6)
                by2 = by1 + badge_h

            # Edge-aware horizontal placement
            bx1 = int(cx - badge_w / 2.0)
            bx1 = max(4, min(out.shape[1] - badge_w - 4, bx1))
            bx2 = bx1 + badge_w

            # Dark obsidian container + team accent border (solid contrast)
            cv2.rectangle(out, (bx1, by1), (bx2, by2), (8, 12, 18), -1)
            cv2.rectangle(out, (bx1, by1), (bx2, by2), color, 1, cv2.LINE_AA)
            cv2.line(out, (bx1, by1), (bx2, by1), color, 2)

            # Render text lines with high-visibility colors
            curr_y = by1 + max_line_h + 4
            # Line 1: Identity (#14 | TEAM A) in crisp white
            cv2.putText(out, lines[0], (bx1 + 8, curr_y), font, font_scale, (255, 255, 255), 1, cv2.LINE_AA)

            # Line 2: Speed in electric cyan
            if len(lines) > 1:
                curr_y += max_line_h + 5
                cv2.putText(out, lines[1], (bx1 + 8, curr_y), font, font_scale, (50, 245, 255), 1, cv2.LINE_AA)

            # Line 3: Distance in bright mint green
            if len(lines) > 2:
                curr_y += max_line_h + 5
                cv2.putText(out, lines[2], (bx1 + 8, curr_y), font, font_scale, (100, 255, 160), 1, cv2.LINE_AA)

        # 3. High-Visibility Ball Indicator (No trailing lines after movement)
        if self.show_ball_indicator:
            # Ball Motion Trail (Disabled by default to prevent trailing line artifacts)
            if self.show_ball_trail and ball_trajectory and len(ball_trajectory) >= 2:
                pts: List[Tuple[int, int]] = []
                for pt in ball_trajectory:
                    if isinstance(pt, dict) and pt.get("x") is not None and pt.get("y") is not None:
                        pts.append((int(round(pt["x"])), int(round(pt["y"]))))
                    elif isinstance(pt, (tuple, list)) and len(pt) >= 2 and pt[0] is not None and pt[1] is not None:
                        pts.append((int(round(pt[0])), int(round(pt[1]))))

                num_pts = len(pts)
                for i in range(1, num_pts):
                    p1 = pts[i - 1]
                    p2 = pts[i]
                    seg_dist = float(np.hypot(p2[0] - p1[0], p2[1] - p1[1]))
                    if seg_dist > 140.0:
                        continue

                    alpha = i / num_pts
                    thickness = max(1, int(1 + alpha * 2.5))
                    cv2.line(out, p1, p2, (10, 14, 20), thickness + 2, cv2.LINE_AA)
                    cv2.line(out, p1, p2, cv_settings.COLOR_BALL, thickness, cv2.LINE_AA)

            # Ball Indicator at Current Position
            if ball_point is not None and ball_point.x is not None and ball_point.y is not None:
                bx, by = int(round(ball_point.x)), int(round(ball_point.y))
                ball_color = cv_settings.COLOR_BALL

                # Crisp outer ring + center white core
                ring_thickness = 2 if ball_point.is_detected else 1
                cv2.circle(out, (bx, by), 9, (10, 12, 18), ring_thickness + 2, cv2.LINE_AA)
                cv2.circle(out, (bx, by), 9, ball_color, ring_thickness, cv2.LINE_AA)
                cv2.circle(out, (bx, by), 3, (255, 255, 255), -1, cv2.LINE_AA)

                # Floating pointer above ball (or inverted below if near top border)
                if by >= 45:
                    pt1 = (bx, by - 12)
                    pt2 = (bx - 7, by - 24)
                    pt3 = (bx + 7, by - 24)
                    badge_y1 = by - 36
                    badge_y2 = by - 24
                    text_y = by - 27
                else:
                    pt1 = (bx, by + 12)
                    pt2 = (bx - 7, by + 24)
                    pt3 = (bx + 7, by + 24)
                    badge_y1 = by + 24
                    badge_y2 = by + 36
                    text_y = by + 33

                triangle = np.array([pt1, pt2, pt3], np.int32)
                cv2.drawContours(out, [triangle], 0, (10, 12, 18), 3, cv2.LINE_AA)
                cv2.drawContours(out, [triangle], 0, ball_color, -1, cv2.LINE_AA)

                # Floating BALL badge
                badge_text = "BALL" if ball_point.is_detected else "BALL [P]"
                (bw, _), _ = cv2.getTextSize(badge_text, font, 0.30, 1)
                b_half = max(16, (bw + 8) // 2)

                cv2.rectangle(out, (bx - b_half, badge_y1), (bx + b_half, badge_y2), (12, 16, 26), -1)
                cv2.rectangle(out, (bx - b_half, badge_y1), (bx + b_half, badge_y2), ball_color, 1, cv2.LINE_AA)
                cv2.putText(out, badge_text, (bx - bw // 2, text_y), font, 0.30, (255, 255, 255), 1, cv2.LINE_AA)

        # 4. Tactical Match Possession Card (Bottom-Right Corner)
        if self.show_possession_card and possession_stats:
            pos_a = possession_stats.get("team_a", 50.0)
            pos_b = possession_stats.get("team_b", 50.0)
            h_frame, w_frame = out.shape[:2]

            card_w, card_h = 200, 52
            cx1 = w_frame - card_w - 18
            cy1 = h_frame - card_h - 18
            cx2 = cx1 + card_w
            cy2 = cy1 + card_h

            # Semi-transparent dark container
            overlay = out.copy()
            cv2.rectangle(overlay, (cx1, cy1), (cx2, cy2), (14, 18, 28), -1)
            cv2.addWeighted(overlay, 0.82, out, 0.18, 0, out)
            cv2.rectangle(out, (cx1, cy1), (cx2, cy2), (40, 50, 70), 1, cv2.LINE_AA)

            # Header
            cv2.putText(out, "MATCH POSSESSION", (cx1 + 10, cy1 + 16), font, 0.36, (180, 190, 210), 1, cv2.LINE_AA)

            # Team A indicator
            color_a = cv_settings.COLOR_TEAM_A
            cv2.circle(out, (cx1 + 14, cy1 + 34), 5, color_a, -1, cv2.LINE_AA)
            cv2.putText(out, f"Team A: {pos_a:.0f}%", (cx1 + 24, cy1 + 38), font, 0.38, (240, 240, 240), 1, cv2.LINE_AA)

            # Team B indicator
            color_b = cv_settings.COLOR_TEAM_B
            cv2.circle(out, (cx1 + 110, cy1 + 34), 5, color_b, -1, cv2.LINE_AA)
            cv2.putText(out, f"Team B: {pos_b:.0f}%", (cx1 + 120, cy1 + 38), font, 0.38, (240, 240, 240), 1, cv2.LINE_AA)

        # 5. Top HUD Telemetry Bar
        if self.show_hud:
            h_frame, w_frame = out.shape[:2]
            hud_h = 30
            overlay = out.copy()
            cv2.rectangle(overlay, (0, 0), (w_frame, hud_h), (11, 14, 22), -1)
            cv2.addWeighted(overlay, 0.78, out, 0.22, 0, out)
            cv2.line(out, (0, hud_h), (w_frame, hud_h), (35, 42, 60), 1)

            players_count = sum(1 for t in tracks if t.class_name in ("player", "goalkeeper"))
            ball_status = "Observed" if (ball_point and ball_point.is_detected) else "Interpolated" if ball_point else "Lost"

            hud_text = (
                f"MatchVision AI | Frame: {frame_idx:04d} | "
                f"FPS: {fps:.1f} | "
                f"Players: {players_count} | "
                f"Ball: {ball_status} | "
                f"Physical Telemetry (km/h & m)"
            )
            if extra_hud_info:
                for k, v in extra_hud_info.items():
                    hud_text += f" | {k}: {v}"

            cv2.putText(
                out,
                hud_text,
                (14, 20),
                font,
                0.42,
                (220, 225, 235),
                1,
                cv2.LINE_AA,
            )

        return out
