export interface Video {
  id: string;
  original_filename: string;
  stored_filename: string;
  file_size: number;
  duration: number | null;
  fps: number | null;
  width: number | null;
  height: number | null;
  frame_count: number | null;
  codec: string | null;
  mime_type: string | null;
  thumbnail_path: string | null;
  validation_status: 'pending' | 'valid' | 'invalid';
  metadata_status: 'pending' | 'extracted' | 'failed';
  status: 'uploaded' | 'ready' | 'analyzing' | 'analyzed' | 'error';
  upload_timestamp: string;
  updated_at: string | null;
}

export interface VideoListResponse {
  videos: Video[];
  total: number;
  skip: number;
  limit: number;
}

export interface VideoUploadResponse {
  video: Video;
  message: string;
  warnings: string[];
}

export interface AnalysisConfig {
  detection_confidence: number;
  frame_sample_rate: number;
  processing_mode: 'standard' | 'fast' | 'detailed';
  model_name?: string;
  max_frames?: number | null;
}

export type JobStatus =
  | 'queued'
  | 'validating'
  | 'preprocessing'
  | 'processing'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface AnalysisJob {
  id: string;
  video_id: string;
  job_type: string;
  status: JobStatus;
  progress: number | null;
  progress_message: string | null;
  config: Record<string, any> | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  video?: Video;
}

export interface JobListResponse {
  jobs: AnalysisJob[];
  total: number;
  skip: number;
  limit: number;
}

export interface DashboardStats {
  total_videos: number;
  total_jobs: number;
  completed_jobs: number;
  failed_jobs: number;
  total_duration: number;
  total_storage_bytes: number;
}

export interface SystemStatus {
  backend_status: string;
  database_status: string;
  storage_status: string;
  storage_used_bytes: number;
  storage_path_accessible: boolean;
  cv_pipeline_available: boolean;
  ffmpeg_available: boolean;
}

export interface NavItem {
  name: string;
  path: string;
  iconName: string;
  description: string;
  badge?: string;
  implemented: boolean;
}

export interface AnalysisMetadata {
  video_filename: string;
  video_width: number;
  video_height: number;
  video_fps: number;
  video_duration_seconds: number;
  model_name: string;
  device_used: string;
  sample_rate: number;
  conf_threshold: number;
  processed_frames: number;
  total_video_frames: number;
  processing_time_seconds: number;
  average_fps: number;
  total_detections: number;
  unique_tracks: number;
  short_term_tracklets?: number;
  ball_detections: number;
  estimated_unique_players?: number;
  team_a_players?: number;
  team_b_players?: number;
  referees?: number;
  goalkeepers?: number;
  unknown_players?: number;
  total_persistent_identities?: number;
  is_calibrated?: boolean;
  telemetry_unit_speed?: string;
  telemetry_unit_distance?: string;
  reid_summary?: Record<string, any>;
  output_video_path?: string;
  results_json_path?: string;
}

export interface TrackSummary {
  unique_tracks: number;
  average_duration_frames: number;
  max_duration_frames: number;
  team_distribution: Record<string, number>;
}

export interface BallSummary {
  total_tracked_points: number;
  detected_points: number;
  interpolated_points: number;
  detection_rate: number;
  player_possession_frame_counts: Record<string, number>;
}

export interface AnalysisSummaryResponse {
  job_id: string;
  video_id: string;
  status: string;
  results_available: boolean;
  metadata: Partial<AnalysisMetadata>;
  tracks_summary?: TrackSummary;
  ball_summary?: BallSummary;
  reid_summary?: Record<string, any>;
  total_frames_analyzed?: number;
}

export interface ModelInfo {
  model_id: string;
  name: string;
  classes: string[];
  size_mb: number;
  speed: string;
  purpose: string;
  is_downloaded: boolean;
  local_path: string | null;
  source_url: string;
  license: string;
}

export interface CVStatusResponse {
  available: boolean;
  status: string;
  message: string;
  hardware: {
    device: string;
    gpu_available: boolean;
    device_name: string;
    torch_version: string;
    cuda_version: string | null;
  };
  device: string;
  gpu_available: boolean;
  supported_operations: string[];
  models_registered: number;
  active_processing_jobs: number;
}

export interface JobProgressResponse {
  job_id: string;
  video_id: string;
  status: JobStatus;
  progress: number;
  progress_message?: string;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
  metrics?: Record<string, any>;
}

export interface FrameDetectionData {
  frame_index: number;
  timestamp_seconds: number;
  detections_count: number;
  objects: Array<{
    track_id: number;
    class_name: string;
    confidence: number;
    box: [number, number, number, number];
    team?: string;
  }>;
  ball: {
    detected: boolean;
    center: [number, number] | null;
    confidence: number;
  } | null;
}

export interface AnalysisDetectionsResponse {
  job_id: string;
  total_frames: number;
  skip: number;
  limit: number;
  frames: FrameDetectionData[];
}

export interface CVEvaluationResponse {
  evaluation_status: string;
  message: string;
  overall_precision?: number | null;
  overall_recall?: number | null;
  map50?: number | null;
  per_class?: Record<string, any>;
  mota?: number | null;
  idf1?: number | null;
  id_switches?: number | null;
}

// Tactical & Calibration Types
export interface PitchCalibrationData {
  job_id: string;
  calibration_id?: string;
  status: 'calibrated' | 'uncalibrated' | 'degraded';
  is_calibrated: boolean;
  quality_score?: number;
  reprojection_error?: number | null;
  homography_matrix?: number[] | null;
  correspondences: Array<{
    image_point: [number, number];
    pitch_point?: [number, number];
    landmark_id?: string;
  }>;
  pitch_dimensions: { length: number; width: number };
  reference_landmarks?: Record<string, { x: number; y: number; name: string; category: string }>;
  presets?: Record<string, {
    id: string;
    name: string;
    description: string;
    resolution: [number, number];
    correspondences: Array<{ landmark_id: string; image_point: [number, number] }>;
  }>;
  message: string;
}

export interface PitchPlayerPoint {
  track_id: number;
  display_id?: number | string | null;
  team: string;
  role: string;
  confidence: number;
  pitch_x: number | null;
  pitch_y: number | null;
  image_u: number;
  image_v: number;
  is_inside: boolean;
  speed_instant?: number | null;
  speed_unit?: string | null;
  distance_cumulative?: number | null;
  distance_unit?: string | null;
}

export interface PitchSnapshotResponse {
  job_id: string;
  frame_idx: number;
  timestamp: number;
  is_calibrated: boolean;
  pitch_dimensions: { length: number; width: number };
  players: PitchPlayerPoint[];
  ball: {
    x: number | null;
    y: number | null;
    image_x: number;
    image_y: number;
    confidence: number;
    closest_player_id?: number | null;
  } | null;
  centroids: {
    team_a: [number, number] | null;
    team_b: [number, number] | null;
  };
}

export interface PlayerProfile {
  track_id: number;
  display_id?: number | null;
  display_label?: string | null;
  persistent_id?: string | null;
  team: string;
  role: string;
  is_calibrated: boolean;
  calibration_status?: string;
  is_reliable?: boolean;
  qualification_status?: 'qualified' | 'insufficient_duration' | 'fragmented_tracking' | 'no_observations';
  reliability_warning?: string | null;
  observed_frames: number;
  tracking_span_frames: number;
  continuity: number;
  first_seen: number;
  last_seen: number;
  duration_seconds: number;
  distance_traveled: number;
  distance_m?: number | null;
  distance_km?: number | null;
  distance_display?: string;
  distance_unit: string;
  average_speed: number;
  max_speed: number;
  average_speed_ms?: number | null;
  max_speed_ms?: number | null;
  average_speed_kmh?: number | null;
  max_speed_kmh?: number | null;
  speed_unit?: string | null;
  average_position: [number, number];
  movement_intensity: {
    stationary: number;
    low_intensity: number;
    moderate: number;
    high_intensity: number;
  } | null;
  movement_intensity_calibrated?: boolean;
  intensity_thresholds_definition?: string;
  diagnostic_image_space?: {
    distance_px: number;
    average_speed_px_s: number;
    max_speed_px_s: number;
    unit_speed: string;
    unit_distance: string;
    movement_intensity_px?: {
      stationary: number;
      low_intensity: number;
      moderate: number;
      high_intensity: number;
    } | null;
    intensity_thresholds_px?: string;
  };
  trajectory_samples_count: number;
  trajectory: Array<{
    frame_idx: number;
    timestamp: number;
    image_u?: number;
    image_v?: number;
    x: number | null;
    y: number | null;
    speed: number;
    speed_ms?: number | null;
    speed_kmh?: number | null;
    speed_px_s?: number;
    intensity: string;
    is_inside: boolean;
  }>;
}

export interface PlayersAnalyticsResponse {
  is_calibrated: boolean;
  units: string;
  total_players: number;
  players: Record<string, PlayerProfile>;
}

export interface TeamSpatialSummary {
  team_name: string;
  frames_tracked: number;
  active_team_frames?: number;
  player_observations_count?: number;
  total_match_frames?: number;
  team_presence_percentage?: number;
  average_centroid: [number, number];
  average_width: number;
  average_depth: number;
  average_compactness: number;
  average_hull_area: number;
  zone_occupation: Record<string, number>;
  centroid_trajectory: Array<{
    frame_idx: number;
    timestamp: number;
    centroid: [number, number];
  }>;
}

export interface TeamsAnalyticsResponse {
  is_calibrated: boolean;
  units: string;
  teams: {
    team_a: TeamSpatialSummary;
    team_b: TeamSpatialSummary;
  };
  comparison: {
    team_a_name: string;
    team_b_name: string;
    width_ratio: number;
    depth_ratio: number;
    compactness_ratio: number;
  };
}

export interface FormationTeamResult {
  team_name: string;
  status: string;
  estimated_formation: string | null;
  confidence: number;
  average_visible_players: number;
  message: string;
  supporting_evidence: string;
  vote_distribution?: Record<string, number>;
}

export interface FormationsResponse {
  team_a: FormationTeamResult;
  team_b: FormationTeamResult;
}

export interface PossessionResponse {
  disclaimer: string;
  is_calibrated: boolean;
  proximity_threshold_used: number;
  units: string;
  percentages: {
    team_a: number;
    team_b: number;
    contested: number;
    loose_or_unavailable: number;
  };
  transition_count: number;
  timeline: Array<{
    start_time: number;
    end_time: number;
    duration: number;
    state: string;
    team?: string | null;
  }>;
  sample_states?: Array<{
    frame_idx: number;
    timestamp: number;
    state: string;
    team?: string | null;
    player_id?: number | null;
  }>;
}

export interface HeatmapDataResponse {
  target_type: string;
  target_id?: string;
  is_calibrated: boolean;
  point_count: number;
  grid_width: number;
  grid_height: number;
  sigma: number;
  max_density: number;
  density_grid: number[][];
}

export interface TacticalInsightCard {
  id: string;
  type: string;
  title: string;
  observation: string;
  supporting_metrics: Record<string, any>;
  time_interval: string;
  relevant_entity: string;
  reliability: string;
  explanation: string;
  limitations: string;
}

export interface TacticalInsightsResponse {
  job_id: string;
  total_insights: number;
  insights: TacticalInsightCard[];
}

export interface ExperimentRecord {
  id: string;
  name: string;
  model_id: string;
  model_name: string;
  dataset_name: string;
  confidence_threshold: number;
  inference_resolution: string;
  device: string;
  average_fps: number;
  inference_latency_ms: number;
  mAP50?: number | null;
  mota?: number | null;
  status: 'completed' | 'running' | 'queued' | 'failed';
  created_at: string;
}


