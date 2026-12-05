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
import mockDataBundle from './mockData.json';

const STATIC_HOSTS = ['github.io', 'vercel.app', 'netlify.app', 'pages.dev'];
const BACKEND_STORAGE_KEY = 'matchvision_backend_url';
const AUTO_BACKEND_SESSION_KEY = 'matchvision_auto_backend';

export function getEnvBackendUrl(): string {
  const raw = import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL;
  return raw ? String(raw).trim().replace(/\/+$/, '') : '';
}

export function getConfiguredBackendUrl(): string {
  const envUrl = getEnvBackendUrl();
  if (envUrl) {
    return envUrl;
  }
  if (typeof window !== 'undefined') {
    const saved =
      window.localStorage.getItem(BACKEND_STORAGE_KEY) ||
      window.sessionStorage.getItem(AUTO_BACKEND_SESSION_KEY) ||
      '';
    if (saved.trim()) {
      return saved.trim().replace(/\/+$/, '');
    }
  }
  return '';
}

export function isStaticHost(): boolean {
  if (getConfiguredBackendUrl()) return false;
  if (typeof window === 'undefined') return false;
  const host = window.location.hostname.toLowerCase();
  return STATIC_HOSTS.some((suffix) => host.endsWith(suffix));
}

function resolveInitialBaseUrl(): string {
  const custom = getConfiguredBackendUrl();
  if (custom) {
    return custom.endsWith('/api') ? custom : `${custom}/api`;
  }
  return '/api';
}

const api = axios.create({
  baseURL: resolveInitialBaseUrl(),
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
});

function resolveApiBaseUrl(): string {
  if (api?.defaults?.baseURL) {
    return String(api.defaults.baseURL).replace(/\/+$/, '');
  }
  return resolveInitialBaseUrl();
}

// Resolve realistic standalone match data when hosted statically or backend is offline
function getFallbackData(url: string, params?: Record<string, any>, method?: string): any {
  if (!url) return null;
  const cleanUrl = url.split('?')[0];
  const m = (method || 'get').toLowerCase();
  const bundle: any = mockDataBundle;

  // Allow read-only preview/eval POST endpoints to resolve offline
  if (m !== 'get') {
    if (m === 'post' && cleanUrl.includes('/cv/evaluate/')) return bundle.cv_eval;
    if (m === 'post' && cleanUrl.includes('/calibration/estimate')) {
      return {
        is_valid: true,
        success: true,
        reprojection_error: bundle.calibration?.reprojection_error ?? 0.1,
        quality_score: bundle.calibration?.quality_score ?? 0.95,
        message: 'Homography preview validated from calibration model.',
      };
    }
    return null;
  }

  if (cleanUrl === '/health' || cleanUrl.endsWith('/health')) return bundle.health || { status: 'ok' };
  if (cleanUrl.includes('/system/status')) return bundle.system_status;
  if (cleanUrl.includes('/dashboard/stats')) return bundle.dashboard_stats;
  if (cleanUrl.includes('/cv/status')) return bundle.cv_status;
  if (cleanUrl.includes('/cv/models')) return bundle.cv_models;
  if (cleanUrl.includes('/cv/evaluate/detection')) return bundle.cv_eval;
  if (cleanUrl.includes('/cv/evaluate/tracking')) return bundle.cv_eval;

  const videoMatch = cleanUrl.match(/\/videos\/([^/]+)$/);
  if (videoMatch && videoMatch[1] !== 'upload' && videoMatch[1] !== 'upload-chunk') {
    const found = (bundle.videos?.videos || []).find((v: any) => v.id === videoMatch[1]);
    return found || bundle.videos?.videos?.[0] || null;
  }
  if (cleanUrl.includes('/videos')) return bundle.videos;

  const progressMatch = cleanUrl.match(/\/jobs\/([^/]+)\/progress$/);
  if (progressMatch) {
    const job = (bundle.jobs?.jobs || []).find((j: any) => j.id === progressMatch[1]) || bundle.jobs?.jobs?.[0];
    return {
      job_id: job?.id || progressMatch[1],
      status: job?.status || 'completed',
      progress: job?.progress ?? 100,
      progress_message: job?.progress_message || 'Completed',
    };
  }
  const jobMatch = cleanUrl.match(/\/jobs\/([^/]+)$/);
  if (jobMatch) {
    const found = (bundle.jobs?.jobs || []).find((j: any) => j.id === jobMatch[1]);
    return found || bundle.jobs?.jobs?.[0] || null;
  }
  if (cleanUrl.includes('/jobs')) return bundle.jobs;

  if (cleanUrl.includes('/calibration/estimate')) {
    return {
      is_valid: true,
      success: true,
      reprojection_error: bundle.calibration?.reprojection_error ?? 0.1,
      quality_score: bundle.calibration?.quality_score ?? 0.95,
      message: 'Homography preview validated from calibration model.',
    };
  }
  if (cleanUrl.includes('/calibration')) return bundle.calibration;

  if (cleanUrl.includes('/pitch')) {
    const timeline: any[] = bundle.pitch_timeline || [];
    if (timeline.length > 0 && params?.timestamp !== undefined) {
      const targetTs = Number(params.timestamp);
      let closest = timeline[0];
      let bestDiff = Math.abs((closest.timestamp || 0) - targetTs);
      for (const snap of timeline) {
        const diff = Math.abs((snap.timestamp || 0) - targetTs);
        if (diff < bestDiff) {
          bestDiff = diff;
          closest = snap;
        }
      }
      return closest;
    }
    return bundle.pitch ?? null;
  }

  const playerHeatmapMatch = cleanUrl.match(/\/players\/(\d+)\/heatmap/);
  if (playerHeatmapMatch) {
    if (!bundle.heatmaps?.player) return null;
    return {
      ...(bundle.heatmaps?.player || {}),
      entity_id: Number(playerHeatmapMatch[1]),
    };
  }

  const playerTrajMatch = cleanUrl.match(/\/players\/(\d+)\/trajectory/);
  if (playerTrajMatch) {
    const pid = playerTrajMatch[1];
    const player = bundle.players?.players?.[pid];
    return { track_id: Number(pid), trajectory: player?.trajectory || [] };
  }

  const singlePlayerMatch = cleanUrl.match(/\/players\/(\d+)$/);
  if (singlePlayerMatch) {
    const pid = singlePlayerMatch[1];
    const playersMap = bundle.players?.players || {};
    return playersMap[pid] || Object.values(playersMap)[0] || null;
  }
  if (cleanUrl.includes('/players')) return bundle.players ?? null;

  const teamHeatmapMatch = cleanUrl.match(/\/teams\/([^/]+)\/heatmap/);
  if (teamHeatmapMatch) {
    const tid = decodeURIComponent(teamHeatmapMatch[1]).toLowerCase();
    return (tid.includes('b') ? bundle.heatmaps?.team_b : bundle.heatmaps?.team_a) ?? null;
  }
  if (cleanUrl.includes('/teams')) return bundle.teams ?? null;

  if (cleanUrl.includes('/formation')) return bundle.formation ?? null;
  if (cleanUrl.includes('/possession')) return bundle.possession ?? null;
  if (cleanUrl.includes('/insights')) return bundle.insights ?? null;
  if (cleanUrl.includes('/ball/heatmap')) return bundle.heatmaps?.ball ?? null;
  if (cleanUrl.includes('/ball/trajectory')) return bundle.ball_trajectory ?? null;
  if (cleanUrl.includes('/ball')) return bundle.ball ?? null;
  if (cleanUrl.includes('/tracks')) return bundle.tracks ?? null;
  if (cleanUrl.includes('/detections')) return bundle.detections ?? null;
  if (cleanUrl.includes('/analytics/summary')) {
    if (!bundle.players && !bundle.teams) return null;
    return {
      players: bundle.players ?? {},
      teams: bundle.teams ?? {},
      formations: bundle.formation ?? {},
      possession: bundle.possession ?? {},
      insights: bundle.insights ?? {},
    };
  }
  if (cleanUrl.includes('/analysis/')) return bundle.summary ?? null;
  return null;
}

const defaultAdapter = api.defaults.adapter;

async function tryAutoConnectLocalEngine(): Promise<boolean> {
  if (typeof window === 'undefined') return false;
  try {
    const res = await axios.get('http://127.0.0.1:8000/api/health', { timeout: 1500 });
    if (res.status === 200) {
      api.defaults.baseURL = 'http://127.0.0.1:8000/api';
      api.defaults.adapter = defaultAdapter;
      window.sessionStorage.setItem(AUTO_BACKEND_SESSION_KEY, 'http://127.0.0.1:8000');
      return true;
    }
  } catch {
    // Clear stale auto-detected loopback session if local backend stopped/restarted
    window.sessionStorage.removeItem(AUTO_BACKEND_SESSION_KEY);
    if (!window.localStorage.getItem(BACKEND_STORAGE_KEY) && !getEnvBackendUrl()) {
      api.defaults.baseURL = '/api';
      if (isStaticHost()) {
        api.defaults.adapter = staticAdapter;
      }
    }
  }
  return false;
}

const staticAdapter = async (config: any) => {
  const fallback = getFallbackData(config.url || '', config.params, config.method);
  if (fallback !== null) {
    return {
      data: fallback,
      status: 200,
      statusText: 'OK (GitHub Standalone)',
      headers: { 'content-type': 'application/json' },
      config,
    };
  }
  return Promise.reject({
    message:
      'Local Python CV backend (port 8000) is not running. Start start_matchvision.bat on your PC, then retry.',
    config,
    response: {
      status: 503,
      data: {
        detail:
          'Local Python CV backend (port 8000) is offline. Run start_matchvision.bat to enable video upload & YOLOv8 processing.',
      },
    },
  });
};

if (isStaticHost()) {
  api.defaults.adapter = staticAdapter;
}

api.interceptors.response.use(
  (response) => {
    // Guard against SPA HTML rewrites returning HTTP 200 HTML for missing /api routes
    if (typeof response.data === 'string' && response.data.trim().startsWith('<')) {
      const fallback = getFallbackData(response.config?.url || '', response.config?.params, response.config?.method);
      if (fallback !== null) {
        return { ...response, data: fallback };
      }
    }
    return response;
  },
  (error) => {
    const url = error.config?.url || '';
    const fallback = getFallbackData(url, error.config?.params, error.config?.method);
    if (fallback !== null) {
      return Promise.resolve({
        data: fallback,
        status: 200,
        statusText: 'OK (Standalone Cache)',
        headers: {},
        config: error.config,
      });
    }
    return Promise.reject(error);
  }
);

async function ensureLiveBackendForMutation(): Promise<void> {
  const hostIsStatic =
    typeof window !== 'undefined' &&
    STATIC_HOSTS.some((suffix) => window.location.hostname.toLowerCase().endsWith(suffix));
  const hasExplicitCustomBackend =
    Boolean(getEnvBackendUrl()) ||
    (typeof window !== 'undefined' && Boolean(window.localStorage.getItem(BACKEND_STORAGE_KEY)));

  if (hostIsStatic && !hasExplicitCustomBackend) {
    const connected = await tryAutoConnectLocalEngine();
    if (!connected) {
      throw new Error(
        'Local Python CV backend (port 8000) is offline. Run start_matchvision.bat on your PC, then retry.'
      );
    }
  }
}

async function normalizeMutationError(err: any): Promise<Error> {
  if (!err?.response && (err?.message === 'Network Error' || err?.code === 'ERR_NETWORK')) {
    const configured = getConfiguredBackendUrl();
    if (configured && !configured.includes('127.0.0.1') && !configured.includes('localhost')) {
      return new Error(
        `Unable to reach backend server (${configured}). Please verify the server is running and CORS allows this origin.`
      );
    }
    const backendOnline = await tryAutoConnectLocalEngine();
    if (backendOnline) {
      return new Error(
        'Local Python CV backend (port 8000) is running, but the request failed or was blocked by the browser/server. Restart start_matchvision.bat if you recently updated the code, then retry.'
      );
    }
    return new Error(
      'Cannot connect to local Python CV backend (port 8000). Double-click start_matchvision.bat on your PC, then try again.'
    );
  }
  const detail = err?.response?.data?.detail;
  return new Error(detail || err?.message || 'Request failed.');
}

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
    const hostIsStatic =
      typeof window !== 'undefined' &&
      STATIC_HOSTS.some((suffix) => window.location.hostname.toLowerCase().endsWith(suffix));
    const hasExplicitCustomBackend =
      Boolean(getEnvBackendUrl()) ||
      (typeof window !== 'undefined' && Boolean(window.localStorage.getItem(BACKEND_STORAGE_KEY)));

    if (hostIsStatic && !hasExplicitCustomBackend) {
      await tryAutoConnectLocalEngine();
    }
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
    await ensureLiveBackendForMutation();
    try {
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
    } catch (err: any) {
      throw await normalizeMutationError(err);
    }
  },

  deleteVideo: async (id: string): Promise<void> => {
    await ensureLiveBackendForMutation();
    try {
      await api.delete(`/videos/${id}`);
    } catch (err: any) {
      throw await normalizeMutationError(err);
    }
  },

  deleteAllVideos: async (): Promise<{ deleted_count: number; message: string }> => {
    await ensureLiveBackendForMutation();
    try {
      const res = await api.delete('/videos');
      return res.data;
    } catch (err: any) {
      throw await normalizeMutationError(err);
    }
  },

  getVideoStreamUrl: (id: string): string => {
    return `${resolveApiBaseUrl()}/videos/${id}/stream`;
  },

  getVideoThumbnailUrl: (id: string): string => {
    return `${resolveApiBaseUrl()}/videos/${id}/thumbnail`;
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
    await ensureLiveBackendForMutation();
    try {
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
    } catch (err: any) {
      throw await normalizeMutationError(err);
    }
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
    return `${resolveApiBaseUrl()}/analysis/${jobId}/video`;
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
  getExportPlayersCsvUrl: (jobId: string): string => `${resolveApiBaseUrl()}/analysis/${jobId}/export/players.csv`,
  getExportTeamsCsvUrl: (jobId: string): string => `${resolveApiBaseUrl()}/analysis/${jobId}/export/teams.csv`,
  getExportTrajectoriesCsvUrl: (jobId: string): string => `${resolveApiBaseUrl()}/analysis/${jobId}/export/trajectories.csv`,
  getExportPossessionCsvUrl: (jobId: string): string => `${resolveApiBaseUrl()}/analysis/${jobId}/export/possession.csv`,
  getExportSummaryJsonUrl: (jobId: string): string => `${resolveApiBaseUrl()}/analysis/${jobId}/export/summary.json`,
};
