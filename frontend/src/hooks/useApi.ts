import { useEffect, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import { AnalysisConfig } from '../types';

export const QUERY_KEYS = {
  stats: ['dashboard', 'stats'] as const,
  systemStatus: ['system', 'status'] as const,
  videos: ['videos'] as const,
  video: (id: string) => ['videos', id] as const,
  jobs: ['jobs'] as const,
  job: (id: string) => ['jobs', id] as const,
  jobProgress: (id: string) => ['jobs', id, 'progress'] as const,
  analysisSummary: (jobId: string) => ['analysis', jobId, 'summary'] as const,
  analysisDetections: (jobId: string, skip: number, limit: number) =>
    ['analysis', jobId, 'detections', skip, limit] as const,
  analysisTracks: (jobId: string) => ['analysis', jobId, 'tracks'] as const,
  analysisBall: (jobId: string) => ['analysis', jobId, 'ball'] as const,
  cvStatus: ['cv', 'status'] as const,
  cvModels: ['cv', 'models'] as const,
  calibration: (jobId: string) => ['tactical', jobId, 'calibration'] as const,
  pitchSnapshot: (jobId: string, timestamp?: number) => ['tactical', jobId, 'pitch', timestamp] as const,
  playersAnalytics: (jobId: string) => ['tactical', jobId, 'players'] as const,
  playerProfile: (jobId: string, trackId: number) => ['tactical', jobId, 'player', trackId] as const,
  teamsAnalytics: (jobId: string) => ['tactical', jobId, 'teams'] as const,
  formations: (jobId: string) => ['tactical', jobId, 'formations'] as const,
  possession: (jobId: string) => ['tactical', jobId, 'possession'] as const,
  ballTrajectory: (jobId: string) => ['tactical', jobId, 'ball_trajectory'] as const,
  insights: (jobId: string) => ['tactical', jobId, 'insights'] as const,
  summary: (jobId: string) => ['tactical', jobId, 'summary'] as const,
};

export function useDashboardStats() {
  return useQuery({
    queryKey: QUERY_KEYS.stats,
    queryFn: apiClient.getDashboardStats,
    refetchInterval: 10000,
  });
}

export function useSystemStatus() {
  const queryClient = useQueryClient();
  const prevOnline = useRef<boolean | null>(null);
  const query = useQuery({
    queryKey: QUERY_KEYS.systemStatus,
    queryFn: apiClient.getSystemStatus,
    refetchInterval: 10000,
  });

  useEffect(() => {
    if (!query.data) return;
    const isOnline = query.data.backend_status === 'online';
    if (prevOnline.current === false && isOnline) {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.videos });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.jobs });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
    }
    prevOnline.current = isOnline;
  }, [query.data, queryClient]);

  return query;
}

export function useVideos(skip = 0, limit = 50) {
  return useQuery({
    queryKey: [...QUERY_KEYS.videos, skip, limit],
    queryFn: () => apiClient.getVideos(skip, limit),
  });
}

export function useVideo(id?: string) {
  return useQuery({
    queryKey: id ? QUERY_KEYS.video(id) : ['videos', 'null'],
    queryFn: () => (id ? apiClient.getVideo(id) : Promise.reject('No ID')),
    enabled: Boolean(id),
  });
}

export function useDeleteVideo() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiClient.deleteVideo(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.videos });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.jobs });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.systemStatus });
      queryClient.invalidateQueries({ queryKey: ['analysis'] });
      queryClient.invalidateQueries({ queryKey: ['tactical'] });
    },
  });
}

export function useDeleteAllVideos() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiClient.deleteAllVideos(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.videos });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.jobs });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.systemStatus });
      queryClient.invalidateQueries({ queryKey: ['analysis'] });
      queryClient.invalidateQueries({ queryKey: ['tactical'] });
    },
  });
}

export function useJobs(skip = 0, limit = 50, status?: string) {
  return useQuery({
    queryKey: [...QUERY_KEYS.jobs, skip, limit, status],
    queryFn: () => apiClient.getJobs(skip, limit, status),
    refetchInterval: 5000,
  });
}

export function useJob(id?: string) {
  return useQuery({
    queryKey: id ? QUERY_KEYS.job(id) : ['jobs', 'null'],
    queryFn: () => (id ? apiClient.getJob(id) : Promise.reject('No ID')),
    enabled: Boolean(id),
    refetchInterval: 3000,
  });
}

export function useCreateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ videoId, config }: { videoId: string; config?: Partial<AnalysisConfig> }) =>
      apiClient.createAnalysisJob(videoId, config),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.jobs });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.videos });
    },
  });
}

export function useCancelJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiClient.cancelJob(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.jobs });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats });
    },
  });
}

export function useJobProgress(jobId?: string, isRunning = true) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.jobProgress(jobId) : ['jobs', 'null', 'progress'],
    queryFn: () => (jobId ? apiClient.getJobProgress(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
    refetchInterval: isRunning ? 1500 : false,
  });
}

export function useAnalysisSummary(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.analysisSummary(jobId) : ['analysis', 'null', 'summary'],
    queryFn: () => (jobId ? apiClient.getAnalysisSummary(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useAnalysisDetections(jobId?: string, skip = 0, limit = 50) {
  return useQuery({
    queryKey: jobId
      ? QUERY_KEYS.analysisDetections(jobId, skip, limit)
      : ['analysis', 'null', 'detections', skip, limit],
    queryFn: () =>
      jobId ? apiClient.getAnalysisDetections(jobId, skip, limit) : Promise.reject('No ID'),
    enabled: Boolean(jobId),
  });
}

export function useAnalysisTracks(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.analysisTracks(jobId) : ['analysis', 'null', 'tracks'],
    queryFn: () => (jobId ? apiClient.getAnalysisTracks(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useAnalysisBall(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.analysisBall(jobId) : ['analysis', 'null', 'ball'],
    queryFn: () => (jobId ? apiClient.getAnalysisBall(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useCVStatus() {
  return useQuery({
    queryKey: QUERY_KEYS.cvStatus,
    queryFn: apiClient.getCVStatus,
    refetchInterval: 10000,
  });
}

export function useCVModels() {
  return useQuery({
    queryKey: QUERY_KEYS.cvModels,
    queryFn: apiClient.getCVModels,
  });
}

// Tactical Hooks
export function usePitchCalibration(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.calibration(jobId) : ['tactical', 'null', 'calibration'],
    queryFn: () => (jobId ? apiClient.getCalibration(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useSaveCalibration() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      jobId,
      payload,
    }: {
      jobId: string;
      payload: {
        correspondences: Array<{ image_point: [number, number]; pitch_point?: [number, number]; landmark_id?: string }>;
        pitch_length?: number;
        pitch_width?: number;
      };
    }) => apiClient.saveCalibration(jobId, payload),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.calibration(variables.jobId) });
      queryClient.invalidateQueries({ queryKey: ['tactical', variables.jobId] });
    },
  });
}

export function usePitchSnapshot(jobId?: string, timestamp?: number) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.pitchSnapshot(jobId, timestamp) : ['tactical', 'null', 'pitch'],
    queryFn: () => (jobId ? apiClient.getPitchSnapshot(jobId, timestamp) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
    staleTime: 60000,
    gcTime: 300000,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });
}

export function usePlayersAnalytics(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.playersAnalytics(jobId) : ['tactical', 'null', 'players'],
    queryFn: () => (jobId ? apiClient.getPlayersAnalytics(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useSinglePlayerAnalytics(jobId?: string, trackId?: number) {
  return useQuery({
    queryKey: jobId && trackId != null ? QUERY_KEYS.playerProfile(jobId, trackId) : ['tactical', 'null', 'player'],
    queryFn: () =>
      jobId && trackId != null
        ? apiClient.getSinglePlayerAnalytics(jobId, trackId)
        : Promise.reject('No ID'),
    enabled: Boolean(jobId && trackId != null),
  });
}

export function useTeamsAnalytics(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.teamsAnalytics(jobId) : ['tactical', 'null', 'teams'],
    queryFn: () => (jobId ? apiClient.getTeamsAnalytics(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useFormations(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.formations(jobId) : ['tactical', 'null', 'formations'],
    queryFn: () => (jobId ? apiClient.getFormations(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function usePossession(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.possession(jobId) : ['tactical', 'null', 'possession'],
    queryFn: () => (jobId ? apiClient.getPossession(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useTacticalInsights(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.insights(jobId) : ['tactical', 'null', 'insights'],
    queryFn: () => (jobId ? apiClient.getTacticalInsights(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}

export function useTacticalSummary(jobId?: string) {
  return useQuery({
    queryKey: jobId ? QUERY_KEYS.summary(jobId) : ['tactical', 'null', 'summary'],
    queryFn: () => (jobId ? apiClient.getTacticalSummary(jobId) : Promise.reject('No ID')),
    enabled: Boolean(jobId),
  });
}


