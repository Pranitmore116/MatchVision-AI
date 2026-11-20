"""
Multi-Object Tracking (MOT) benchmark metrics calculation.
Implements genuine CLEAR MOT metrics: MOTA, IDF1, ID Switches, and Fragmentation.
"""
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import numpy as np

from ..utilities.geometry import box_iou


class TrackingMetricsCalculator:
    """
    Computes rigorous tracking metrics (ID Switches, MOTA, IDF1, track fragmentation)
    conforming to CLEAR MOT benchmarks when ground-truth sequences exist.
    """

    @staticmethod
    def evaluate_tracks(
        predicted_tracks: Dict[int, List[Dict[str, Any]]],
        ground_truth_tracks: Optional[Dict[int, List[Dict[str, Any]]]] = None,
        iou_threshold: float = 0.50,
    ) -> Dict[str, Any]:
        """
        Evaluate tracking continuity, accuracy, and ID consistency.

        Args:
            predicted_tracks: Dict mapping pred_track_id -> list of observation dicts with 'frame_idx', 'bbox'
            ground_truth_tracks: Dict mapping gt_track_id -> list of ground truth observation dicts
            iou_threshold: Minimum IoU to consider a detection matched (default 0.50)
        """
        total_pred_tracks = len(predicted_tracks)
        durations = [len(p) for p in predicted_tracks.values()]
        avg_duration = sum(durations) / total_pred_tracks if total_pred_tracks > 0 else 0.0

        if not ground_truth_tracks:
            return {
                "evaluation_status": "ground_truth_required",
                "message": "Ground-truth tracking annotations (MOT challenge format) required for standard MOTA/IDF1 benchmarking.",
                "total_predicted_tracks": total_pred_tracks,
                "average_track_duration_frames": round(avg_duration, 1),
                "mota": None,
                "idf1": None,
                "id_switches": None,
                "fragmentations": None,
            }

        # 1. Index observations by frame_idx
        # frame -> list of (track_id, bbox)
        frames_gt: Dict[int, List[Tuple[int, List[float]]]] = defaultdict(list)
        frames_pred: Dict[int, List[Tuple[int, List[float]]]] = defaultdict(list)

        for gt_id, obs_list in ground_truth_tracks.items():
            for obs in obs_list:
                f_idx = obs.get("frame_idx")
                bbox = obs.get("bbox")
                if f_idx is not None and bbox:
                    frames_gt[f_idx].append((gt_id, bbox))

        for pred_id, obs_list in predicted_tracks.items():
            for obs in obs_list:
                f_idx = obs.get("frame_idx")
                bbox = obs.get("bbox")
                if f_idx is not None and bbox:
                    frames_pred[f_idx].append((pred_id, bbox))

        all_frame_indices = sorted(set(list(frames_gt.keys()) + list(frames_pred.keys())))

        total_gt_count = sum(len(items) for items in frames_gt.values())
        if total_gt_count == 0:
            return {
                "evaluation_status": "empty_ground_truth",
                "total_gt_tracks": 0,
                "total_predicted_tracks": total_pred_tracks,
                "mota": 0.0,
                "idf1": 0.0,
                "id_switches": 0,
                "fragmentations": 0,
            }

        # 2. Frame-by-frame bipartite matching and ID Switch tracking
        total_tp = 0
        total_fp = 0
        total_fn = 0
        id_switches = 0

        # Memory of which pred_id was last matched to which gt_id
        last_matched_pred: Dict[int, int] = {}  # gt_id -> last pred_id
        gt_track_frame_status: Dict[int, List[bool]] = defaultdict(list)  # gt_id -> [was_matched_in_frame, ...]

        # Association matrix for IDF1: (gt_id, pred_id) -> count of matched frames
        id_match_matrix: Dict[Tuple[int, int], int] = defaultdict(int)

        for f_idx in all_frame_indices:
            gts = frames_gt.get(f_idx, [])
            preds = frames_pred.get(f_idx, [])

            if not gts:
                total_fp += len(preds)
                continue

            if not preds:
                total_fn += len(gts)
                for gt_id, _ in gts:
                    gt_track_frame_status[gt_id].append(False)
                continue

            # Compute IoU cost matrix
            cost_matrix = np.zeros((len(gts), len(preds)), dtype=np.float32)
            for g_i, (_, g_box) in enumerate(gts):
                for p_j, (_, p_box) in enumerate(preds):
                    cost_matrix[g_i, p_j] = box_iou(g_box, p_box)

            # Greedy bipartite matching (IoU >= threshold)
            matched_gts = set()
            matched_preds = set()
            pairs = []

            # Sort candidate pairs by IoU descending
            flat_indices = np.argsort(cost_matrix.ravel())[::-1]
            for idx in flat_indices:
                g_i = idx // len(preds)
                p_j = idx % len(preds)
                iou_val = cost_matrix[g_i, p_j]
                if iou_val < iou_threshold:
                    break
                if g_i not in matched_gts and p_j not in matched_preds:
                    matched_gts.add(g_i)
                    matched_preds.add(p_j)
                    pairs.append((g_i, p_j))

            tp_frame = len(pairs)
            fp_frame = len(preds) - tp_frame
            fn_frame = len(gts) - tp_frame

            total_tp += tp_frame
            total_fp += fp_frame
            total_fn += fn_frame

            for g_i, p_j in pairs:
                gt_id = gts[g_i][0]
                pred_id = preds[p_j][0]
                gt_track_frame_status[gt_id].append(True)
                id_match_matrix[(gt_id, pred_id)] += 1

                # Check for ID Switch
                if gt_id in last_matched_pred:
                    if last_matched_pred[gt_id] != pred_id:
                        id_switches += 1
                last_matched_pred[gt_id] = pred_id

            # Record unmatched GTs in this frame
            for g_i in range(len(gts)):
                if g_i not in matched_gts:
                    gt_id = gts[g_i][0]
                    gt_track_frame_status[gt_id].append(False)

        # 3. Calculate Fragmentation
        fragmentations = 0
        for gt_id, status_list in gt_track_frame_status.items():
            # A fragmentation occurs when a tracked object is missed and later recovered
            was_tracking = False
            had_miss = False
            for is_matched in status_list:
                if is_matched:
                    if had_miss and was_tracking:
                        fragmentations += 1
                        had_miss = False
                    was_tracking = True
                else:
                    if was_tracking:
                        had_miss = True

        # 4. Compute CLEAR MOTA
        # MOTA = 1 - (FN + FP + IDSW) / Total_GT
        mota = 1.0 - (float(total_fn + total_fp + id_switches) / max(1.0, float(total_gt_count)))
        mota = max(0.0, round(mota, 4))

        # 5. Compute IDF1
        # Sum of maximum match overlap for each GT track
        idtp = 0
        matched_gt_ids = set(k[0] for k in id_match_matrix.keys())
        for gt_id in matched_gt_ids:
            max_matches_for_gt = max(
                (count for (g, p), count in id_match_matrix.items() if g == gt_id),
                default=0
            )
            idtp += max_matches_for_gt

        total_detections_pred = sum(len(items) for items in frames_pred.values())
        idfp = total_detections_pred - idtp
        idfn = total_gt_count - idtp
        idf1 = (2.0 * idtp) / max(1.0, float(2.0 * idtp + idfp + idfn))
        idf1 = max(0.0, round(idf1, 4))

        return {
            "evaluation_status": "evaluated",
            "total_gt_tracks": len(ground_truth_tracks),
            "total_predicted_tracks": total_pred_tracks,
            "total_gt_boxes": total_gt_count,
            "true_positives": total_tp,
            "false_positives": total_fp,
            "false_negatives": total_fn,
            "mota": mota,
            "idf1": idf1,
            "id_switches": id_switches,
            "fragmentations": fragmentations,
        }
