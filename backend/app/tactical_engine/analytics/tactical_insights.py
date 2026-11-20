"""
Rule-based tactical observation engine: evidence-backed insights derived from calculated spatial metrics.
"""
from typing import Dict, List, Any, Optional


class TacticalInsightEngine:
    """
    Generates explainable, deterministic tactical insights from computed analytical metrics.
    Never relies on fabricated commentary or ungrounded generative assertions.
    """

    def generate_insights(
        self,
        player_metrics: Dict[str, Any],
        team_metrics: Dict[str, Any],
        possession_metrics: Dict[str, Any],
        formation_metrics: Dict[str, Any],
        is_calibrated: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Applies expert football tactical rules to structured metrics.
        """
        insights: List[Dict[str, Any]] = []

        # 1. Calibration & Data Reliability Indicator
        insights.append(self._generate_calibration_insight(is_calibrated))

        # 2. Team Compactness and Defensive Shape
        comp_insight = self._generate_compactness_insight(team_metrics, is_calibrated)
        if comp_insight:
            insights.append(comp_insight)

        # 3. Flank / Channel Dominance
        flank_insight = self._generate_channel_dominance_insight(team_metrics)
        if flank_insight:
            insights.append(flank_insight)

        # 4. Individual Workrate & Distance Leader
        workrate_insight = self._generate_workrate_leader_insight(player_metrics, is_calibrated)
        if workrate_insight:
            insights.append(workrate_insight)

        # 5. Possession & Control Flow
        poss_insight = self._generate_possession_insight(possession_metrics)
        if poss_insight:
            insights.append(poss_insight)

        # 6. Formation & Tactical Structure
        form_insight = self._generate_formation_insight(formation_metrics)
        if form_insight:
            insights.append(form_insight)

        return insights

    def _generate_calibration_insight(self, is_calibrated: bool) -> Dict[str, Any]:
        """Provides transparent metadata on whether physical metric calibration was active."""
        if is_calibrated:
            return {
                "id": "insight_calib_active",
                "type": "data_quality",
                "title": "Metric Pitch Calibration Active",
                "observation": "Physical homography transformation applied using standard 105m x 68m pitch coordinates.",
                "supporting_metrics": {"calibration_active": True, "units": "meters / km/h"},
                "time_interval": "Full Match Sample",
                "relevant_entity": "Pitch Calibration Engine",
                "reliability": "high",
                "explanation": "Player ground-contact points were mapped via planar homography with verified reprojection error.",
                "limitations": "Camera panning and zooming can introduce minor perspective drift during broadcast cuts.",
            }
        else:
            return {
                "id": "insight_calib_uncalibrated",
                "type": "data_quality",
                "title": "Image-Space Analytics (Uncalibrated)",
                "observation": "Displaying broadcast pixel displacement and normalized spatial distributions.",
                "supporting_metrics": {"calibration_active": False, "units": "pixels / px/s"},
                "time_interval": "Full Match Sample",
                "relevant_entity": "Pitch Calibration Engine",
                "reliability": "heuristic",
                "explanation": (
                    "No geometric pitch homography has been calibrated for this match footage yet. "
                    "Use the Tactical Pitch Calibration tab to specify pitch landmarks for real-world metric distances."
                ),
                "limitations": "Physical meters and km/h speeds cannot be definitively verified without homography.",
            }

    def _generate_compactness_insight(
        self,
        team_metrics: Dict[str, Any],
        is_calibrated: bool,
    ) -> Optional[Dict[str, Any]]:
        """Analyzes spatial dispersion and defensive compactness."""
        teams = team_metrics.get("teams", {})
        team_a = teams.get("team_a")
        team_b = teams.get("team_b")

        if not team_a or not team_b or team_a.get("frames_tracked", 0) == 0:
            return None

        comp_a = team_a.get("average_compactness", 0.0)
        comp_b = team_b.get("average_compactness", 0.0)

        if comp_a == 0.0 or comp_b == 0.0:
            return None

        # Compare which team is more compact (lower pairwise distance)
        more_compact_team = "Team A" if comp_a < comp_b else "Team B"
        comp_diff = abs(comp_a - comp_b)
        unit = "meters" if is_calibrated else "pixels"

        return {
            "id": "insight_team_compactness",
            "type": "compactness",
            "title": f"{more_compact_team} Maintained Tighter Spatial Compactness",
            "observation": (
                f"{more_compact_team} maintained a significantly more compact defensive block "
                f"({min(comp_a, comp_b):.1f} {unit} mean pairwise distance vs {max(comp_a, comp_b):.1f} {unit})."
            ),
            "supporting_metrics": {
                "team_a_compactness": comp_a,
                "team_b_compactness": comp_b,
                "difference": round(comp_diff, 1),
            },
            "time_interval": "Full Match Sample",
            "relevant_entity": more_compact_team,
            "reliability": "high" if is_calibrated else "moderate",
            "explanation": "A lower mean pairwise distance indicates players stayed closer together to restrict passing lanes.",
            "limitations": "Measured over tracked visible players; partial frame framing can affect observed team perimeter.",
        }

    def _generate_channel_dominance_insight(self, team_metrics: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Detects whether team build-up was skewed toward left wing, center, or right wing."""
        team_a = team_metrics.get("teams", {}).get("team_a", {})
        zones = team_a.get("zone_occupation", {})

        left = zones.get("left_flank", 0.0)
        center = zones.get("central_channel", 0.0)
        right = zones.get("right_flank", 0.0)

        if left == 0.0 and center == 0.0 and right == 0.0:
            return None

        max_channel = "Right Wing" if right > max(left, center) else ("Left Wing" if left > center else "Center Channel")
        max_pct = max(left, center, right)

        if max_pct < 40.0:
            return None

        return {
            "id": "insight_channel_dominance",
            "type": "territory",
            "title": f"Team A Concentrated Build-Up in {max_channel}",
            "observation": f"Team A had {max_pct:.1f}% of their total outfield positioning in the {max_channel}.",
            "supporting_metrics": {
                "left_wing_pct": left,
                "center_channel_pct": center,
                "right_wing_pct": right,
            },
            "time_interval": "Full Match Sample",
            "relevant_entity": "Team A",
            "reliability": "moderate",
            "explanation": f"Players spent disproportionate time occupying the lateral corridor of the {max_channel.lower()}.",
            "limitations": "Broadcast camera following the ball creates a natural bias toward the active play channel.",
        }

    def _generate_workrate_leader_insight(
        self,
        player_metrics: Dict[str, Any],
        is_calibrated: bool,
    ) -> Optional[Dict[str, Any]]:
        """Identifies top individual player by distance covered."""
        players = player_metrics.get("players", {})
        if not players:
            return None

        # Find player with max distance
        best_pid = None
        max_dist = -1.0
        best_p = None

        for pid, p in players.items():
            d = p.get("distance_traveled", 0.0)
            if d > max_dist and p.get("observed_frames", 0) > 10:
                max_dist = d
                best_pid = pid
                best_p = p

        if not best_p or max_dist <= 0.0:
            return None

        unit = "meters" if is_calibrated else "pixels"
        speed_val = best_p.get('max_speed_kmh') if is_calibrated else best_p.get('max_speed', 0.0)
        speed_str = f"{speed_val:.1f} km/h" if (is_calibrated and speed_val is not None) else f"{best_p.get('max_speed', 0.0):.1f} px/s"
        mov_intensity = best_p.get("movement_intensity") or {}
        high_intensity_pct = mov_intensity.get("high_intensity", 0.0) if isinstance(mov_intensity, dict) else 0.0

        return {
            "id": "insight_workrate_leader",
            "type": "player_workrate",
            "title": f"Track #{best_pid} Registered Peak Movement Volume",
            "observation": (
                f"Track #{best_pid} ({best_p.get('team', 'Player')}) accumulated the highest continuous tracking displacement "
                f"({max_dist:.1f} {unit}) with a peak speed of {speed_str}."
            ),
            "supporting_metrics": {
                "track_id": int(best_pid),
                "distance": max_dist,
                "average_speed": best_p.get("average_speed_kmh") if is_calibrated else best_p.get("average_speed"),
                "high_intensity_pct": high_intensity_pct,
            },
            "time_interval": f"{best_p.get('first_seen', 0.0):.1f}s - {best_p.get('last_seen', 0.0):.1f}s",
            "relevant_entity": f"Track #{best_pid}",
            "reliability": "high" if is_calibrated else "heuristic",
            "explanation": "Calculated by accumulating Euclidean displacements across consecutively tracked video frames.",
            "limitations": "Tracking interruptions or ID reassignments can truncate or artificially extend track duration.",
        }

    def _generate_possession_insight(self, possession_metrics: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Summarizes dominant ball possession share."""
        pcts = possession_metrics.get("percentages", {})
        pa = pcts.get("team_a", 0.0)
        pb = pcts.get("team_b", 0.0)

        if pa == 0.0 and pb == 0.0:
            return None

        dominant_team = "Team A" if pa > pb else "Team B"
        dominant_pct = max(pa, pb)
        transitions = possession_metrics.get("transition_count", 0)

        return {
            "id": "insight_possession_share",
            "type": "possession",
            "title": f"{dominant_team} Controlled Possession ({dominant_pct:.1f}%)",
            "observation": (
                f"{dominant_team} held estimated visual ball control for {dominant_pct:.1f}% of active play duration "
                f"across {transitions} recorded possession transitions."
            ),
            "supporting_metrics": {
                "team_a_pct": pa,
                "team_b_pct": pb,
                "contested_pct": pcts.get("contested", 0.0),
                "turnovers_count": transitions,
            },
            "time_interval": "Full Match Sample",
            "relevant_entity": dominant_team,
            "reliability": "moderate",
            "explanation": "Estimated by proximity radius between the ball and nearest tracked players with temporal smoothing.",
            "limitations": "Visual proximity does not guarantee physical boot contact or intentional ball control.",
        }

    def _generate_formation_insight(self, formation_metrics: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Observes tactical formation shape if reliable."""
        form_a = formation_metrics.get("team_a", {})
        if form_a.get("status") == "estimated" and form_a.get("estimated_formation"):
            return {
                "id": "insight_formation_shape",
                "type": "tactical_shape",
                "title": f"Team A Organized in {form_a.get('estimated_formation')} Shape",
                "observation": (
                    f"Team A's average outfield player positions best fit a {form_a.get('estimated_formation')} tactical structure "
                    f"with {form_a.get('confidence', 0.0):.0%} statistical agreement."
                ),
                "supporting_metrics": {
                    "formation": form_a.get("estimated_formation"),
                    "confidence": form_a.get("confidence"),
                    "avg_visible_players": form_a.get("average_visible_players"),
                },
                "time_interval": "Full Match Sample",
                "relevant_entity": "Team A",
                "reliability": "moderate",
                "explanation": "Derived by clustering outfield players into defensive, midfield, and forward longitudinal lines.",
                "limitations": "Broadcasting angles only capture players in camera frustum; far-side players may be absent.",
            }
        return None
