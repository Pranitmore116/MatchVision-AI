import axios, { AxiosProgressEvent } from 'axios';
import {
  Video,
  VideoListResponse,
  VideoUploadResponse,
  AnalysisJob,
  JobListResponse,
  DashboardStats,
  SystemStatus,
  AnalysisConfig,
  JobProgressResponse,
  AnalysisSummaryResponse,
  AnalysisDetectionsResponse,
  CVStatusResponse,
  ModelInfo,
  CVEvaluationResponse,
  PitchCalibrationData,
  PitchSnapshotResponse,
  PlayersAnalyticsResponse,
  PlayerProfile,
  TeamsAnalyticsResponse,
  FormationsResponse,
  PossessionResponse,
  HeatmapDataResponse,
  TacticalInsightsResponse,
} from '../types';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

export const apiClient = {
  // Health
  getHealth: async () => {
    const res = await api.get('/health');
    return res.data;
  },

  // Dashboard & System
  getDashboardStats: async (): Promise<DashboardStats> => {
    const res = await api.get<DashboardStats>('/dashboard/stats');
    return res.data;
  },

  getSystemStatus: async (): Promise<SystemStatus> => {
    const res = await api.get<SystemStatus>('/system/status');
    return res.data;
  },

  // Videos
  getVideos: async (skip = 0, limit = 50): Promise<VideoListResponse> => {
    const res = await api.get<VideoListResponse>('/videos', {
      params: { skip, limit },
    });
    return res.data;
  },

  getVideo: async (id: string): Promise<Video> => {
    const res = await api.get<Video>(`/videos/${id}`);
    return res.data;
  },

  uploadVideo: async (
    file: File,
    onProgress?: (percent: number) => void
  ): Promise<VideoUploadResponse> => {
    // 2.5MB chunk size guarantees safety under any tunnel / reverse proxy limits (Cloudflare, Bore, Nginx)
    const CHUNK_SIZE = 2.5 * 1024 * 1024;

    // For very small files (<= 2.5MB), direct single upload
    if (file.size <= CHUNK_SIZE) {
      const formData = new FormData();
      formData.append('file', file);

      const res = await api.post<VideoUploadResponse>('/videos/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        onUploadProgress: (progressEvent: AxiosProgressEvent) => {
          if (progressEvent.total && onProgress) {
            const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total);
            onProgress(percent);
          }
        },
        timeout: 300000,
      });
      return res.data;
    }

    // For larger files (> 2.5MB), chunked multipart streaming to bypass proxy 413 limits
    const totalChunks = Math.ceil(file.size / CHUNK_SIZE);
    const uploadId = `${Date.now()}_${Math.random().toString(36).substring(2, 9)}`;
    let finalResponse: VideoUploadResponse | null = null;

    for (let chunkIndex = 0; chunkIndex < totalChunks; chunkIndex++) {
      const start = chunkIndex * CHUNK_SIZE;
      const end = Math.min(start + CHUNK_SIZE, file.size);
      const chunkBlob = file.slice(start, end);

      const formData = new FormData();
      formData.append('upload_id', uploadId);
      formData.append('chunk_index', chunkIndex.toString());
      formData.append('total_chunks', totalChunks.toString());
      formData.append('original_filename', file.name);
      formData.append('chunk', chunkBlob, file.name);

      const res = await api.post('/videos/upload-chunk', formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        timeout: 120000,
      });

      const percent = Math.round(((chunkIndex + 1) / totalChunks) * 100);
      if (onProgress) {
        onProgress(Math.min(99, percent));
      }

      if (res.data.status === 'complete' || res.data.video) {
        finalResponse = res.data as VideoUploadResponse;
      }
    }

    if (onProgress) {
      onProgress(100);
    }

    if (!finalResponse) {
      throw new Error('Video chunks uploaded but server did not complete registration.');
    }
    return finalResponse;
  },

  deleteVideo: async (id: string): Promise<void> => {
    await api.delete(`/videos/${id}`);
  },

  getVideoStreamUrl: (id: string): string => {
    return `/api/videos/${id}/stream`;
  },

  getVideoThumbnailUrl: (id: string): string => {
    return `/api/videos/${id}/thumbnail`;
  },

  // Jobs
  getJobs: async (skip = 0, limit = 50, status?: string): Promise<JobListResponse> => {
    const res = await api.get<JobListResponse>('/jobs', {
      params: { skip, limit, status },
    });
    return res.data;
  },

  getJob: async (id: string): Promise<AnalysisJob> => {
    const res = await api.get<AnalysisJob>(`/jobs/${id}`);
    return res.data;
  },

  createAnalysisJob: async (
    videoId: string,
    config?: Partial<AnalysisConfig>
  ): Promise<AnalysisJob> => {
    const res = await api.post<AnalysisJob>(`/videos/${videoId}/analyze`, {
      config: config
        ? {
            detection_confidence: config.detection_confidence ?? 0.5,
            frame_sample_rate: config.frame_sample_rate ?? 1,
            processing_mode: config.processing_mode ?? 'standard',
            max_frames: config.max_frames ?? undefined,
          }
        : undefined,
    });
    return res.data;
  },

  cancelJob: async (id: string): Promise<AnalysisJob> => {
    const res = await api.post<AnalysisJob>(`/jobs/${id}/cancel`);
    return res.data;
  },

  getJobProgress: async (id: string): Promise<JobProgressResponse> => {
    const res = await api.get<JobProgressResponse>(`/jobs/${id}/progress`);
    return res.data;
  },

  // Analysis Results & Streaming
  getAnalysisSummary: async (jobId: string): Promise<AnalysisSummaryResponse> => {
    const res = await api.get<AnalysisSummaryResponse>(`/analysis/${jobId}`);
    return res.data;
  },

  getAnalysisDetections: async (
    jobId: string,
    skip = 0,
    limit = 50
  ): Promise<AnalysisDetectionsResponse> => {
    const res = await api.get<AnalysisDetectionsResponse>(`/analysis/${jobId}/detections`, {
      params: { skip, limit },
    });
    return res.data;
  },

  getAnalysisTracks: async (jobId: string): Promise<any> => {
    const res = await api.get(`/analysis/${jobId}/tracks`);
    return res.data;
  },

  getAnalysisBall: async (jobId: string): Promise<any> => {
    const res = await api.get(`/analysis/${jobId}/ball`);
    return res.data;
  },

  getAnnotatedVideoStreamUrl: (jobId: string): string => {
    return `/api/analysis/${jobId}/video`;
  },

  // Computer Vision System & Evaluation
  getCVStatus: async (): Promise<CVStatusResponse> => {
    const res = await api.get<CVStatusResponse>('/cv/status');
    return res.data;
  },

  getCVModels: async (): Promise<{
    models: ModelInfo[];
    default_model: string;
    models_directory: string;
  }> => {
    const res = await api.get('/cv/models');
    return res.data;
  },

  evaluateDetections: async (payload?: any): Promise<CVEvaluationResponse> => {
    const res = await api.post<CVEvaluationResponse>('/cv/evaluate/detection', payload || {});
    return res.data;
  },

  evaluateTracking: async (payload?: any): Promise<CVEvaluationResponse> => {
    const res = await api.post<CVEvaluationResponse>('/cv/evaluate/tracking', payload || {});
    return res.data;
  },

  // Tactical Intelligence & Pitch Mapping
  getCalibration: async (jobId: string): Promise<PitchCalibrationData> => {
    const res = await api.get<PitchCalibrationData>(`/analysis/${jobId}/calibration`);
    return res.data;
  },

  saveCalibration: async (
    jobId: string,
    payload: {
      correspondences: Array<{ image_point: [number, number]; pitch_point?: [number, number]; landmark_id?: string }>;
      pitch_length?: number;
      pitch_width?: number;
    }
  ): Promise<any> => {
    const res = await api.post(`/analysis/${jobId}/calibration`, payload);
    return res.data;
  },

  estimateCalibration: async (
    jobId: string,
    correspondences: Array<{ image_point: [number, number]; pitch_point?: [number, number]; landmark_id?: string }>
  ): Promise<any> => {
    const res = await api.post(`/analysis/${jobId}/calibration/estimate`, { correspondences });
    return res.data;
  },

  getPitchSnapshot: async (jobId: string, timestamp?: number): Promise<PitchSnapshotResponse> => {
    const res = await api.get<PitchSnapshotResponse>(`/analysis/${jobId}/pitch`, {
      params: timestamp !== undefined ? { timestamp } : {},
    });
    return res.data;
  },

  getPlayersAnalytics: async (jobId: string): Promise<PlayersAnalyticsResponse> => {
    const res = await api.get<PlayersAnalyticsResponse>(`/analysis/${jobId}/players`);
    return res.data;
  },

  getSinglePlayerAnalytics: async (jobId: string, trackId: number): Promise<PlayerProfile> => {
    const res = await api.get<PlayerProfile>(`/analysis/${jobId}/players/${trackId}`);
    return res.data;
  },

  getPlayerTrajectory: async (jobId: string, trackId: number): Promise<any> => {
    const res = await api.get(`/analysis/${jobId}/players/${trackId}/trajectory`);
    return res.data;
  },

  getPlayerHeatmap: async (
    jobId: string,
    trackId: number,
    sigma = 2.5
  ): Promise<HeatmapDataResponse> => {
    const res = await api.get<HeatmapDataResponse>(`/analysis/${jobId}/players/${trackId}/heatmap`, {
      params: { sigma },
    });
    return res.data;
  },

  getTeamsAnalytics: async (jobId: string): Promise<TeamsAnalyticsResponse> => {
    const res = await api.get<TeamsAnalyticsResponse>(`/analysis/${jobId}/teams`);
    return res.data;
  },

  getTeamHeatmap: async (
    jobId: string,
    teamId: string,
    sigma = 2.5
  ): Promise<HeatmapDataResponse> => {
    const res = await api.get<HeatmapDataResponse>(`/analysis/${jobId}/teams/${teamId}/heatmap`, {
      params: { sigma },
    });
    return res.data;
  },

  getFormations: async (jobId: string): Promise<FormationsResponse> => {
    const res = await api.get<FormationsResponse>(`/analysis/${jobId}/formation`);
    return res.data;
  },

  getPossession: async (jobId: string): Promise<PossessionResponse> => {
    const res = await api.get<PossessionResponse>(`/analysis/${jobId}/possession`);
    return res.data;
  },

  getBallTrajectory: async (jobId: string): Promise<any> => {
    const res = await api.get(`/analysis/${jobId}/ball/trajectory`);
    return res.data;
  },

  getBallHeatmap: async (jobId: string, sigma = 2.5): Promise<HeatmapDataResponse> => {
    const res = await api.get<HeatmapDataResponse>(`/analysis/${jobId}/ball/heatmap`, {
      params: { sigma },
    });
    return res.data;
  },

  getTacticalInsights: async (jobId: string): Promise<TacticalInsightsResponse> => {
    const res = await api.get<TacticalInsightsResponse>(`/analysis/${jobId}/insights`);
    return res.data;
  },

  getTacticalSummary: async (jobId: string): Promise<any> => {
    const res = await api.get(`/analysis/${jobId}/analytics/summary`);
    return res.data;
  },

  // Export URLs
  getExportPlayersCsvUrl: (jobId: string): string => `/api/analysis/${jobId}/export/players.csv`,
  getExportTeamsCsvUrl: (jobId: string): string => `/api/analysis/${jobId}/export/teams.csv`,
  getExportTrajectoriesCsvUrl: (jobId: string): string => `/api/analysis/${jobId}/export/trajectories.csv`,
  getExportPossessionCsvUrl: (jobId: string): string => `/api/analysis/${jobId}/export/possession.csv`,
  getExportSummaryJsonUrl: (jobId: string): string => `/api/analysis/${jobId}/export/summary.json`,
};
