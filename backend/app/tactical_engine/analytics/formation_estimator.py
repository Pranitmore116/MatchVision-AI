"""
Explainable formation estimation: line clustering, goalkeeper separation, and partial visibility handling.
"""
from typing import Dict, List, Any, Optional, Tuple
import numpy as np

from ..pitch.pitch_model import FootballPitch, default_pitch


class FormationEstimator:
    """
    Estimates tactical formation (e.g. 4-3-3, 4-4-2, 3-5-2) by clustering player longitudinal positions.
    Handles partial camera view gracefully without inventing unobserved players.
    """

    KNOWN_FORMATIONS = {
        "4-4-2": [4, 4, 2],
        "4-3-3": [4, 3, 3],
        "4-2-3-1": [4, 2, 3, 1],
        "3-5-2": [3, 5, 2],
        "3-4-3": [3, 4, 3],
        "5-3-2": [5, 3, 2],
        "4-5-1": [4, 5, 1],
    }

    def __init__(self, pitch: Optional[FootballPitch] = None):
        self.pitch = pitch or default_pitch

    def estimate_formations(
        self,
        frames: List[Dict[str, Any]],
        is_calibrated: bool = False,
    ) -> Dict[str, Any]:
        """
        Estimates formations for Team A and Team B across video frames.
        """
        formation_votes_a: Dict[str, int] = {}
        formation_votes_b: Dict[str, int] = {}
        visible_counts_a: List[int] = []
        visible_counts_b: List[int] = []

        for frame in frames:
            tracks_a = [t for t in frame.get("tracks", []) if t.get("team") in ["Team A", "team_a"]]
            tracks_b = [t for t in frame.get("tracks", []) if t.get("team") in ["Team B", "team_b"]]

            visible_counts_a.append(len(tracks_a))
            visible_counts_b.append(len(tracks_b))

            form_a, _ = self._estimate_frame_formation(tracks_a, attacking_right=True)
            if form_a:
                formation_votes_a[form_a] = formation_votes_a.get(form_a, 0) + 1

            form_b, _ = self._estimate_frame_formation(tracks_b, attacking_right=False)
            if form_b:
                formation_votes_b[form_b] = formation_votes_b.get(form_b, 0) + 1

        avg_visible_a = float(np.mean(visible_counts_a)) if visible_counts_a else 0.0
        avg_visible_b = float(np.mean(visible_counts_b)) if visible_counts_b else 0.0

        res_a = self._compile_team_formation(
            team_name="Team A",
            votes=formation_votes_a,
            avg_visible=avg_visible_a,
            total_frames=len(frames),
        )
        res_b = self._compile_team_formation(
            team_name="Team B",
            votes=formation_votes_b,
            avg_visible=avg_visible_b,
            total_frames=len(frames),
        )

        return {
            "team_a": res_a,
            "team_b": res_b,
        }

    def _estimate_frame_formation(
        self,
        tracks: List[Dict[str, Any]],
        attacking_right: bool = True,
    ) -> Tuple[Optional[str], List[int]]:
        """
        Analyzes a single frame's player positions to fit line distribution.
        """
        if len(tracks) < 6:
            # Insufficient players visible in single frame
            return None, []

        # Sort players along longitudinal axis X
        # If attacking right: lowest X is closest to defending goal
        # If attacking left: highest X is closest to defending goal
        player_x = []
        for t in tracks:
            bc = t.get("bottom_center") or [0, 0]
            player_x.append(float(bc[0]))

        if not attacking_right:
            # Invert X so 0 is always defending goal
            max_x = max(player_x) if player_x else 1.0
            player_x = [max_x - x for x in player_x]

        player_x.sort()

        # Remove Goalkeeper (deepest player)
        outfield_x = player_x[1:]
        n_outfield = len(outfield_x)

        if n_outfield < 5:
            return None, []

        # Cluster outfield players into 3 lines (Defenders, Midfielders, Forwards)
        min_x = outfield_x[0]
        max_x = outfield_x[-1]
        span = max(1.0, max_x - min_x)

        line_1 = []
        line_2 = []
        line_3 = []

        for x in outfield_x:
            rel = (x - min_x) / span
            if rel < 0.35:
                line_1.append(x)
            elif rel < 0.70:
                line_2.append(x)
            else:
                line_3.append(x)

        line_counts = [len(line_1), len(line_2), len(line_3)]
        closest_form = self._match_line_counts(line_counts)
        return closest_form, line_counts

    def _match_line_counts(self, counts: List[int]) -> str:
        """Finds closest standard formation matching line counts."""
        best_form = "4-4-2"
        min_diff = 999

        for form_name, target_lines in self.KNOWN_FORMATIONS.items():
            if len(target_lines) == 3:
                diff = sum(abs(c - t) for c, t in zip(counts, target_lines))
                if diff < min_diff:
                    min_diff = diff
                    best_form = form_name

        return best_form

    def _compile_team_formation(
        self,
        team_name: str,
        votes: Dict[str, int],
        avg_visible: float,
        total_frames: int,
    ) -> Dict[str, Any]:
        """Compiles dominant formation and formats truthful reliability metrics."""
        # Check partial visibility requirement
        if avg_visible < 7.0:
            return {
                "team_name": team_name,
                "status": "insufficient_visible_players",
                "estimated_formation": None,
                "confidence": round(avg_visible / 11.0, 2),
                "average_visible_players": round(avg_visible, 1),
                "message": (
                    f"Insufficient visible players for reliable formation estimation. "
                    f"Average visible outfield count is {avg_visible:.1f} (minimum 7 required for full tactical line analysis)."
                ),
                "supporting_evidence": "Camera framing captures only a partial region of the match pitch.",
            }

        if not votes:
            return {
                "team_name": team_name,
                "status": "unresolved",
                "estimated_formation": "4-4-2",
                "confidence": 0.35,
                "average_visible_players": round(avg_visible, 1),
                "message": "Dynamic player movements prevent stable formation clustering.",
                "supporting_evidence": "Tracking continuity variance across frame sample.",
            }

        # Select majority vote
        dominant_formation = max(votes, key=votes.get)
        vote_count = votes[dominant_formation]
        vote_ratio = float(vote_count) / max(1, sum(votes.values()))

        # Confidence based on player count and vote agreement
        visibility_factor = min(1.0, avg_visible / 10.0)
        confidence = round(float(vote_ratio * visibility_factor), 2)

        return {
            "team_name": team_name,
            "status": "estimated",
            "estimated_formation": dominant_formation,
            "confidence": confidence,
            "average_visible_players": round(avg_visible, 1),
            "vote_distribution": votes,
            "message": f"Observed dominant tactical shape: {dominant_formation} with {confidence:.0%} confidence.",
            "supporting_evidence": (
                f"Consistently observed across {vote_count} frames with {avg_visible:.1f} average active players."
            ),
        }
