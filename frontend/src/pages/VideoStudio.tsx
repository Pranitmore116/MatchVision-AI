import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Film,
  Play,
  Eye,
  Layers,
  Users,
  CircleDot,
  Gauge,
  Download,
  Sliders,
  CheckCircle2,
  AlertCircle,
  Clock,
  Sparkles,
  RefreshCw,
  ExternalLink,
  ChevronRight,
  Shield,
  Activity,
  Palette,
} from 'lucide-react';
import {
  useJobs,
  useAnalysisSummary,
  useAnalysisDetections,
  useAnalysisTracks,
  useAnalysisBall,
  useVideo,
} from '../hooks/useApi';
import { useAnalysisSession } from '../context/AnalysisContext';
import { apiClient } from '../api/client';
import { useSafeMediaUrl } from '../hooks/useSafeMediaUrl';
import { LoadingState } from '../components/shared/LoadingState';

export const VideoStudio: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const {
    activeJobId,
    setActiveJobId,
    videoPlaybackTime,
    setVideoPlaybackTime,
    videoViewMode,
    setVideoViewMode,
  } = useAnalysisSession();

  const initialJobId = searchParams.get('jobId') || activeJobId || '';

  const { data: jobsData, isLoading: isLoadingJobs, refetch: refetchJobs } = useJobs();
  const [selectedJobId, setSelectedJobId] = useState<string>(initialJobId);
  const [viewMode, setViewModeState] = useState<'annotated' | 'raw'>(videoViewMode || 'annotated');
  const [activeInspectorTab, setActiveInspectorTab] = useState<'tracks' | 'ball' | 'detections' | 'inspector'>('tracks');
  const [trackRoleFilter, setTrackRoleFilter] = useState<'all' | 'player' | 'referee' | 'goalkeeper'>('all');
  const [selectedTrack, setSelectedTrack] = useState<any>(null);
  const [videoError, setVideoError] = useState<boolean>(false);
  const [videoLoading, setVideoLoading] = useState<boolean>(false);
  const videoRef = React.useRef<HTMLVideoElement | null>(null);

  const setViewMode = (mode: 'annotated' | 'raw') => {
    setViewModeState(mode);
    setVideoViewMode(mode);
  };

  // Overlay HUD display toggles
  const [overlayToggles, setOverlayToggles] = useState({
    showTrackId: true,
    showPersistentId: true,
    showTeamBadge: true,
    showSpeed: true,
    showDistance: true,
    showFootDot: true,
  });

  // Filter completed jobs that have CV results
  const completedJobs = jobsData?.jobs.filter((j) => j.status === 'completed') || [];

  // Auto-select job from URL, active session memory, or first completed job
  useEffect(() => {
    if (initialJobId && initialJobId !== selectedJobId) {
      const match = jobsData?.jobs.find((j) => j.id === initialJobId || j.id.startsWith(initialJobId));
      if (match && match.status !== 'completed' && completedJobs.length > 0) {
        setSelectedJobId(completedJobs[0].id);
        setActiveJobId(completedJobs[0].id);
        setSearchParams({ jobId: completedJobs[0].id });
      } else if (match) {
        setSelectedJobId(match.id);
        setActiveJobId(match.id);
      } else {
        setSelectedJobId(initialJobId);
        setActiveJobId(initialJobId);
      }
    } else if (!selectedJobId) {
      if (activeJobId && completedJobs.some((j) => j.id === activeJobId)) {
        setSelectedJobId(activeJobId);
        setSearchParams({ jobId: activeJobId });
      } else if (completedJobs.length > 0) {
        setSelectedJobId(completedJobs[0].id);
        setActiveJobId(completedJobs[0].id);
        setSearchParams({ jobId: completedJobs[0].id });
      }
    }
  }, [initialJobId, completedJobs, selectedJobId, jobsData, activeJobId]);

  const currentJob = jobsData?.jobs.find((j) => j.id === selectedJobId);
  const { data: videoData } = useVideo(currentJob?.video_id);
  const { data: summaryData, isLoading: isLoadingSummary } = useAnalysisSummary(selectedJobId);
  const { data: detectionsData } = useAnalysisDetections(selectedJobId, 0, 30);
  const { data: tracksData } = useAnalysisTracks(selectedJobId);
  const { data: ballData } = useAnalysisBall(selectedJobId);

  const handleSelectJob = (id: string) => {
    setSelectedJobId(id);
    setActiveJobId(id);
    setSearchParams({ jobId: id });
  };

  const metadata = summaryData?.metadata;
  const tracksSummary = summaryData?.tracks_summary;
  const ballSummary = summaryData?.ball_summary;

  const { mediaUrl: safeAnnotatedUrl, fetchFailed: annotatedFetchFailed } = useSafeMediaUrl(
    currentJob?.status === 'completed' ? apiClient.getAnnotatedVideoStreamUrl(selectedJobId) : undefined
  );
  const { mediaUrl: safeRawUrl, fetchFailed: rawFetchFailed } = useSafeMediaUrl(
    currentJob?.video_id ? apiClient.getVideoStreamUrl(currentJob.video_id) : undefined
  );
  const { mediaUrl: safePosterUrl } = useSafeMediaUrl(
    videoData?.thumbnail_path && currentJob?.video_id
      ? apiClient.getVideoThumbnailUrl(currentJob.video_id)
      : undefined
  );

  return (
    <div className="space-y-6">
      {/* Studio Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2">
              <Film className="w-5 h-5 text-emerald-400 shrink-0" /> Video Studio & Annotation Engine
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              Active CV Pipeline
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Inspect computer vision bounding overlays, multi-object ByteTrack trajectories, and ball possession telemetry
          </p>
        </div>

        {/* Job Selection Dropdown */}
        <div className="flex flex-wrap items-center gap-2 sm:gap-3 w-full md:w-auto">
          <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
            Analysis Job:
          </label>
          <select
            value={selectedJobId}
            onChange={(e) => handleSelectJob(e.target.value)}
            disabled={completedJobs.length === 0}
            className="w-full sm:w-auto min-w-0 bg-[#181d2c] border border-[#2a344d] rounded-lg px-3 py-2 sm:py-1.5 text-xs text-slate-200 font-mono focus:outline-none focus:border-emerald-500 cursor-pointer"
          >
            {completedJobs.length === 0 ? (
              <option value="">No completed jobs available</option>
            ) : (
              completedJobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.id.slice(0, 8)} • {new Date(j.created_at).toLocaleTimeString()} ({j.config?.processing_mode || 'standard'})
                </option>
              ))
            )}
          </select>
        </div>
      </div>

      {/* When no completed jobs are available */}
      {completedJobs.length === 0 && !isLoadingJobs && (
        <div className="p-10 rounded-2xl bg-[#141824] border border-[#23293b] text-center max-w-xl mx-auto my-12">
          <Film className="w-12 h-12 text-slate-500 mx-auto mb-4" />
          <h2 className="text-base font-bold text-white mb-2">No Analyzed Match Footage Found</h2>
          <p className="text-xs text-slate-400 leading-relaxed mb-6">
            To view annotated player bounding boxes, team color classifications, and ball telemetry,
            run an analysis job on uploaded soccer footage in the Match Analysis workspace.
          </p>
          <button
            onClick={() => navigate('/analysis')}
            className="px-4 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs shadow-lg shadow-emerald-500/20 cursor-pointer inline-flex items-center gap-2"
          >
            Go to Match Analysis Workspace
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Main Studio Viewport */}
      {selectedJobId && currentJob && (
        <div className="space-y-6">
          {/* Telemetry KPI Strip - Strictly Separated Counting Dimensions */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="p-3 rounded-xl bg-[#141824] border border-[#23293b]">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Object Detections</span>
              <p className="text-sm font-bold text-white mt-1 font-mono">
                {metadata?.total_detections != null ? metadata.total_detections.toLocaleString() : '--'}
              </p>
              <p className="text-[10px] text-slate-400 mt-0.5">Across all analyzed frames</p>
            </div>

            <div className="p-3 rounded-xl bg-[#141824] border border-[#23293b]">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Tracklets (Layer A)</span>
              <p className="text-sm font-bold text-amber-400 mt-1 font-mono">
                {metadata?.short_term_tracklets ?? metadata?.unique_tracks ?? '--'} Tracks
              </p>
              <p className="text-[10px] text-slate-400 mt-0.5">ByteTrack short-term IDs</p>
            </div>

            <div className="p-3 rounded-xl bg-[#141824] border border-[#23293b]">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Persistent Players</span>
              <p className="text-sm font-bold text-emerald-400 mt-1 font-mono">
                {metadata?.estimated_unique_players || summaryData?.reid_summary?.estimated_unique_players || '--'} Players
              </p>
              <p className="text-[10px] text-slate-400 mt-0.5">Match Re-ID consolidated</p>
            </div>

            <div className="p-3 rounded-xl bg-[#141824] border border-[#23293b]">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Team Balance</span>
              <p className="text-sm font-bold text-cyan-400 mt-1 font-mono">
                {metadata?.team_a_players ?? summaryData?.reid_summary?.team_a_players ?? 0} A
                <span className="text-slate-500 mx-1.5">vs</span>
                <span className="text-rose-400">{metadata?.team_b_players ?? summaryData?.reid_summary?.team_b_players ?? 0} B</span>
              </p>
              <p className="text-[10px] text-slate-400 mt-0.5">Excludes referees</p>
            </div>

            <div className="p-3 rounded-xl bg-[#141824] border border-[#23293b]">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Match Officials</span>
              <p className="text-sm font-bold text-amber-400 mt-1 font-mono">
                {metadata?.referees ?? summaryData?.reid_summary?.referees ?? 0} Ref
                <span className="text-slate-500 mx-1.5">|</span>
                <span className="text-purple-400">{metadata?.goalkeepers ?? summaryData?.reid_summary?.goalkeepers ?? 0} GK</span>
              </p>
              <p className="text-[10px] text-slate-400 mt-0.5">Distinct roles tracked</p>
            </div>

            <div className="p-3 rounded-xl bg-[#141824] border border-[#23293b]">
              <span className="text-[10px] text-slate-400 uppercase font-semibold">Throughput & Telemetry</span>
              <p className="text-sm font-bold text-white mt-1 font-mono">
                {metadata?.average_fps ? `${metadata.average_fps.toFixed(1)} FPS` : '--'}
              </p>
              <p className="text-[10px] text-emerald-400 mt-0.5 font-mono">
                {metadata?.is_calibrated ? 'Physical SI: km/h & m' : 'Uncalibrated (Diagnostics)'}
              </p>
            </div>
          </div>

          {/* Video Player + View Mode Bar */}
          <div className="bg-[#141824] border border-[#23293b] rounded-xl overflow-hidden shadow-2xl">
            {/* View Mode Switcher Header */}
            <div className="p-4 bg-[#10131e] border-b border-[#21283c] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold text-slate-300">Display Stream:</span>
                <div className="flex items-center bg-[#181e2e] p-1 rounded-lg border border-[#263047]">
                  <button
                    onClick={() => setViewMode('annotated')}
                    className={`px-3 py-1 rounded text-xs font-semibold transition-all cursor-pointer ${
                      viewMode === 'annotated'
                        ? 'bg-emerald-500 text-slate-950 shadow-sm'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Annotated CV Stream
                  </button>
                  <button
                    onClick={() => setViewMode('raw')}
                    className={`px-3 py-1 rounded text-xs font-semibold transition-all cursor-pointer ${
                      viewMode === 'raw'
                        ? 'bg-emerald-500 text-slate-950 shadow-sm'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Raw Video Footage
                  </button>
                </div>
              </div>

              {/* Download actions */}
              <div className="flex items-center gap-2">
                <a
                  href={apiClient.getAnnotatedVideoStreamUrl(selectedJobId)}
                  download={`matchvision_${selectedJobId.slice(0, 8)}_annotated.mp4`}
                  className="px-3 py-1.5 rounded-lg bg-[#181d2c] hover:bg-[#20273b] border border-[#2b354d] text-xs font-medium text-slate-200 flex items-center gap-1.5 transition-colors"
                >
                  <Download className="w-3.5 h-3.5 text-emerald-400" />
                  Export Annotated MP4
                </a>
              </div>
            </div>

            {/* Video Canvas / Player Area */}
            <div className="relative bg-black aspect-video max-h-[600px] flex items-center justify-center overflow-hidden">
              {viewMode === 'annotated' ? (
                currentJob?.status === 'completed' ? (
                  <video
                    ref={videoRef}
                    key={`annotated-${selectedJobId}-${safeAnnotatedUrl || ''}`}
                    controls
                    autoPlay
                    muted
                    playsInline
                    preload="auto"
                    poster={safePosterUrl}
                    onLoadedMetadata={() => {
                      if (videoPlaybackTime > 0 && videoRef.current && videoRef.current.duration > videoPlaybackTime) {
                        videoRef.current.currentTime = videoPlaybackTime;
                      }
                      setVideoLoading(false);
                    }}
                    onTimeUpdate={() => {
                      if (videoRef.current && !videoRef.current.seeking) {
                        setVideoPlaybackTime(videoRef.current.currentTime);
                      }
                    }}
                    onLoadedData={() => setVideoLoading(false)}
                    onCanPlay={() => setVideoLoading(false)}
                    onPlaying={() => setVideoLoading(false)}
                    onError={() => {
                      setVideoError(true);
                      setVideoLoading(false);
                    }}
                    className="w-full h-full object-contain cursor-pointer"
                    src={safeAnnotatedUrl}
                  >
                    Your browser does not support HTML5 video streaming.
                  </video>
                ) : (
                  <div className="p-8 text-center flex flex-col items-center justify-center max-w-md">
                    <AlertCircle className="w-12 h-12 text-amber-400 mb-3" />
                    <h4 className="text-sm font-bold text-white mb-1.5">Annotated CV Stream Not Available</h4>
                    <p className="text-xs text-slate-400 leading-relaxed mb-4">
                      {currentJob?.status === 'failed'
                        ? `Job ${selectedJobId.slice(0, 8)} encountered an error during analysis. You can inspect the error in Match Analysis or run a new Fast mode job.`
                        : `Job ${selectedJobId.slice(0, 8)} has not completed yet. You can view the raw footage in the meantime.`}
                    </p>
                    <div className="flex flex-wrap items-center justify-center gap-2 sm:gap-3">
                      <button
                        onClick={() => setViewMode('raw')}
                        className="px-3.5 py-2 sm:py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs cursor-pointer transition-all"
                      >
                        Switch to Raw Video Footage
                      </button>
                      <button
                        onClick={() => navigate('/analysis')}
                        className="px-3.5 py-2 sm:py-1.5 rounded-lg bg-[#181d2c] hover:bg-[#20273b] border border-[#2b354d] text-xs font-medium text-slate-200 transition-colors cursor-pointer"
                      >
                        Open Match Analysis
                      </button>
                    </div>
                  </div>
                )
              ) : (
                <video
                  key={`raw-${currentJob?.video_id}-${safeRawUrl || ''}`}
                  controls
                  autoPlay
                  muted
                  playsInline
                  preload="auto"
                  poster={safePosterUrl}
                  onLoadedData={() => setVideoLoading(false)}
                  onCanPlay={() => setVideoLoading(false)}
                  onError={() => {
                    setVideoError(true);
                    setVideoLoading(false);
                  }}
                  className="w-full h-full object-contain cursor-pointer"
                  src={safeRawUrl}
                >
                  Your browser does not support HTML5 video streaming.
                </video>
              )}

              {/* Video Loading Spinner Overlay */}
              {videoLoading && !videoError && !annotatedFetchFailed && !rawFetchFailed && (
                <div className="absolute inset-0 bg-black/50 backdrop-blur-xs flex flex-col items-center justify-center gap-2 pointer-events-none z-10">
                  <RefreshCw className="w-8 h-8 text-emerald-400 animate-spin" />
                  <span className="text-xs font-mono text-slate-300">Buffering video stream...</span>
                </div>
              )}

              {/* Error fallback overlay */}
              {(videoError || (viewMode === 'annotated' ? annotatedFetchFailed : rawFetchFailed)) && (
                <div className="absolute inset-0 bg-slate-950/90 backdrop-blur-sm flex flex-col items-center justify-center p-6 text-center z-10">
                  <AlertCircle className="w-10 h-10 text-amber-400 mb-3" />
                  <h4 className="text-sm font-bold text-white mb-1">Video Stream Unavailable in Static Cloud Mode</h4>
                  <p className="text-xs text-slate-400 max-w-md mb-4">
                    Annotated MP4 video files require the local Python CV engine running on your machine. All extracted frame detections, ByteTrack trajectories, and tactical telemetry remain fully interactive below.
                  </p>
                  <div className="flex flex-wrap items-center justify-center gap-2 sm:gap-3">
                    <button
                      onClick={() => {
                        setVideoError(false);
                        setVideoLoading(true);
                      }}
                      className="px-3.5 py-2 sm:py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 text-xs font-bold transition-all cursor-pointer flex items-center gap-1.5"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                      Retry Stream
                    </button>
                    <a
                      href={apiClient.getAnnotatedVideoStreamUrl(selectedJobId)}
                      download={`matchvision_${selectedJobId.slice(0, 8)}_annotated.mp4`}
                      className="px-3.5 py-2 sm:py-1.5 rounded-lg bg-[#181d2c] hover:bg-[#20273b] border border-[#2b354d] text-xs font-medium text-slate-200 flex items-center gap-1.5 transition-colors"
                    >
                      <Download className="w-3.5 h-3.5 text-emerald-400" />
                      Direct Download MP4
                    </a>
                  </div>
                </div>
              )}

              {/* Watermark overlay */}
              <div className="absolute top-4 left-4 pointer-events-none px-2.5 py-1 rounded bg-black/60 backdrop-blur-md border border-white/10 text-[10px] font-mono text-emerald-400 font-semibold flex items-center gap-1.5 z-20">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                {viewMode === 'annotated' ? 'MATCHVISION CV OVERLAY' : 'ORIGINAL SOURCE FOOTAGE'}
              </div>
            </div>

            {/* Interactive HUD Overlay Telemetry Legend */}
            <div className="p-3 bg-[#10131e] border-t border-[#21283c] flex flex-wrap items-center justify-between gap-3 text-xs">
              <span className="text-slate-400 text-[11px] font-semibold uppercase tracking-wider flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5 text-emerald-400" /> Video Annotation Layers:
              </span>
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex items-center gap-1.5 text-slate-300 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayToggles.showTrackId}
                    onChange={(e) => setOverlayToggles({ ...overlayToggles, showTrackId: e.target.checked })}
                    className="accent-emerald-500 rounded"
                  />
                  <span>ByteTrack ID (#ID)</span>
                </label>
                <label className="flex items-center gap-1.5 text-slate-300 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayToggles.showPersistentId}
                    onChange={(e) => setOverlayToggles({ ...overlayToggles, showPersistentId: e.target.checked })}
                    className="accent-emerald-500 rounded"
                  />
                  <span>Layer B Re-ID (P01)</span>
                </label>
                <label className="flex items-center gap-1.5 text-slate-300 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayToggles.showTeamBadge}
                    onChange={(e) => setOverlayToggles({ ...overlayToggles, showTeamBadge: e.target.checked })}
                    className="accent-emerald-500 rounded"
                  />
                  <span>Team Colors</span>
                </label>
                <label className="flex items-center gap-1.5 text-slate-300 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayToggles.showSpeed}
                    onChange={(e) => setOverlayToggles({ ...overlayToggles, showSpeed: e.target.checked })}
                    className="accent-emerald-500 rounded"
                  />
                  <span>Speed (km/h)</span>
                </label>
                <label className="flex items-center gap-1.5 text-slate-300 text-xs cursor-pointer">
                  <input
                    type="checkbox"
                    checked={overlayToggles.showDistance}
                    onChange={(e) => setOverlayToggles({ ...overlayToggles, showDistance: e.target.checked })}
                    className="accent-emerald-500 rounded"
                  />
                  <span>Cumulative Distance (m)</span>
                </label>
              </div>
            </div>

            {/* Global Broadcast Color Convention Legend (Mandatory Standard) */}
            <div className="p-3 bg-[#0d101a] border-t border-[#1f2639] flex flex-wrap items-center justify-between gap-3 text-xs">
              <span className="text-[10px] text-slate-400 font-semibold uppercase tracking-wider flex items-center gap-1.5">
                <Palette className="w-3.5 h-3.5 text-emerald-400" /> Broadcast Color Legend:
              </span>
              <div className="flex flex-wrap items-center gap-3">
                <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-cyan-500/10 border border-cyan-500/30 text-[11px] font-mono text-cyan-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-cyan-400" />
                  <span>BLUE: Team A (P01)</span>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-rose-500/10 border border-rose-500/30 text-[11px] font-mono text-rose-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-400" />
                  <span>RED: Team B (P02)</span>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-[11px] font-mono text-amber-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-400" />
                  <span>YELLOW: Referee (R01)</span>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-purple-500/10 border border-purple-500/30 text-[11px] font-mono text-purple-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-purple-400" />
                  <span>PURPLE: Goalkeeper (GK)</span>
                </div>
                <div className="flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-slate-700/20 border border-slate-600/30 text-[11px] font-mono text-slate-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-400" />
                  <span>GREY: Unknown (U01)</span>
                </div>
              </div>
            </div>
          </div>

          {/* Results Inspector Tabs */}
          <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6">
            <div className="flex items-center justify-between border-b border-[#21283c] pb-4 mb-5">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setActiveInspectorTab('tracks')}
                  className={`px-4 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer flex items-center gap-2 ${
                    activeInspectorTab === 'tracks'
                      ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Users className="w-4 h-4" />
                  Player Tracking & Teams ({metadata?.estimated_unique_players || metadata?.unique_tracks || 0})
                </button>

                <button
                  onClick={() => setActiveInspectorTab('ball')}
                  className={`px-4 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer flex items-center gap-2 ${
                    activeInspectorTab === 'ball'
                      ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <CircleDot className="w-4 h-4" />
                  Ball Trajectory & Possession
                </button>

                <button
                  onClick={() => setActiveInspectorTab('detections')}
                  className={`px-4 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer flex items-center gap-2 ${
                    activeInspectorTab === 'detections'
                      ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Layers className="w-4 h-4" />
                  Frame Sample Detections
                </button>
              </div>
            </div>

            {/* Tab 1: Player & Official Tracking */}
            {activeInspectorTab === 'tracks' && (
              <div className="space-y-4">
                {tracksSummary?.team_distribution && (
                  <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-lg bg-[#111420] border border-[#20273a]">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-xs font-semibold text-slate-300">Persistent Identities:</span>
                      {Object.entries(tracksSummary.team_distribution).map(([teamName, count]) => {
                        const colorBadge =
                          teamName === 'Team A'
                            ? 'bg-cyan-500/10 text-cyan-400 border-cyan-500/30'
                            : teamName === 'Team B'
                            ? 'bg-rose-500/10 text-rose-400 border-rose-500/30'
                            : teamName === 'Referee'
                            ? 'bg-amber-500/10 text-amber-400 border-amber-500/30'
                            : 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30';

                        return (
                          <span
                            key={teamName}
                            className={`px-2.5 py-1 rounded-full text-xs font-medium font-mono border ${colorBadge}`}
                          >
                            {teamName}: {count} {teamName === 'Referee' ? 'referees' : 'players'}
                          </span>
                        );
                      })}
                    </div>

                    {/* Role Filter Buttons */}
                    <div className="flex items-center gap-1.5 bg-[#171c2b] p-1 rounded-lg border border-[#232a3e] text-xs">
                      {(['all', 'player', 'referee', 'goalkeeper'] as const).map((rf) => (
                        <button
                          key={rf}
                          onClick={() => setTrackRoleFilter(rf)}
                          className={`px-2.5 py-0.5 rounded text-[11px] font-semibold capitalize transition-all cursor-pointer ${
                            trackRoleFilter === rf
                              ? 'bg-emerald-500 text-slate-950 shadow-xs'
                              : 'text-slate-400 hover:text-white'
                          }`}
                        >
                          {rf === 'all' ? 'All Entities' : rf === 'referee' ? 'Referees' : rf === 'player' ? 'Players' : 'Goalkeepers'}
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs text-slate-300">
                    <thead className="bg-[#171c2b] text-slate-400 uppercase font-semibold text-[10px]">
                      <tr>
                        <th className="py-2.5 px-3 rounded-l-lg">Display ID</th>
                        <th className="py-2.5 px-3">Tracklet ID</th>
                        <th className="py-2.5 px-3">Team Assignment</th>
                        <th className="py-2.5 px-3">Role</th>
                        <th className="py-2.5 px-3">Duration</th>
                        <th className="py-2.5 px-3">Avg Confidence</th>
                        <th className="py-2.5 px-3">Distance</th>
                        <th className="py-2.5 px-3 rounded-r-lg">Inspect</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#20273a]">
                      {(() => {
                        const rawTracks = tracksData?.tracks_summary?.tracks || [];
                        const filtered = rawTracks.filter((t: any) => {
                          if (trackRoleFilter === 'all') return true;
                          if (trackRoleFilter === 'referee') return t.class_name === 'referee' || t.team === 'referee';
                          if (trackRoleFilter === 'goalkeeper') return t.class_name === 'goalkeeper' || t.role === 'goalkeeper';
                          if (trackRoleFilter === 'player') return t.class_name !== 'referee' && t.team !== 'referee' && t.class_name !== 'goalkeeper';
                          return true;
                        });

                        if (filtered.length === 0) {
                          return (
                            <tr>
                              <td colSpan={8} className="py-6 text-center text-slate-400">
                                No tracks found for the selected filter ({trackRoleFilter}).
                              </td>
                            </tr>
                          );
                        }

                        return filtered.map((t: any) => {
                          const isSelected = selectedTrack?.track_id === t.track_id;
                          const isRef = t.class_name === 'referee' || t.team === 'referee';
                          const isGK = t.class_name === 'goalkeeper' || t.role === 'goalkeeper';
                          const isTeamA = t.team === 'Team A' || t.team === 'team_a';
                          const isTeamB = t.team === 'Team B' || t.team === 'team_b';

                          const displayNum = t.display_id || t.persistent_id || (isRef ? `R${t.track_id}` : `P${t.track_id}`);

                          return (
                            <tr
                              key={t.track_id}
                              onClick={() => setSelectedTrack(isSelected ? null : t)}
                              className={`cursor-pointer transition-colors ${
                                isSelected ? 'bg-emerald-500/10 border-l-2 border-emerald-400' : 'hover:bg-[#1a2030]'
                              }`}
                            >
                              <td className="py-2.5 px-3 font-mono font-bold">
                                <span className={`px-2 py-0.5 rounded text-[11px] font-bold ${
                                  isRef
                                    ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                                    : isGK
                                    ? 'bg-purple-500/20 text-purple-300 border border-purple-500/40'
                                    : isTeamA
                                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                                    : isTeamB
                                    ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
                                    : 'bg-slate-700/20 text-slate-300 border border-slate-600/30'
                                }`}>
                                  {displayNum}
                                </span>
                              </td>
                              <td className="py-2.5 px-3 font-mono text-slate-400">#{t.track_id}</td>
                              <td className="py-2.5 px-3">
                                <span
                                  className={`px-2 py-0.5 rounded text-[11px] font-medium font-mono ${
                                    isRef
                                      ? 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
                                      : isTeamA
                                      ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/20'
                                      : isTeamB
                                      ? 'bg-rose-500/10 text-rose-400 border border-rose-500/20'
                                      : 'bg-slate-800 text-slate-300'
                                  }`}
                                >
                                  {isRef ? 'Referee' : (isTeamA ? 'Team A' : (isTeamB ? 'Team B' : 'Unknown'))}
                                </span>
                              </td>
                              <td className="py-2.5 px-3 capitalize font-semibold">
                                {isRef ? (
                                  <span className="text-amber-400">Referee</span>
                                ) : isGK ? (
                                  <span className="text-purple-400">Goalkeeper</span>
                                ) : (
                                  <span className="text-slate-300">Outfield Player</span>
                                )}
                              </td>
                              <td className="py-2.5 px-3 font-mono text-slate-300">
                                {t.duration_frames || t.frames_count || 1} frames
                              </td>
                              <td className="py-2.5 px-3 font-mono text-emerald-400">
                                {t.avg_confidence ? (t.avg_confidence * 100).toFixed(0) + '%' : '--'}
                              </td>
                              <td className="py-2.5 px-3 font-mono text-slate-200">
                                {metadata?.is_calibrated
                                  ? (t.distance_cumulative != null ? `${t.distance_cumulative.toFixed(1)} m` : '--')
                                  : 'Not calibrated'}
                              </td>
                              <td className="py-2.5 px-3">
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    navigate(`/players?jobId=${selectedJobId}&playerId=${t.track_id}`);
                                  }}
                                  className="px-2 py-1 rounded bg-[#181d2c] hover:bg-emerald-500 hover:text-slate-950 text-slate-300 text-[10px] font-semibold transition-colors cursor-pointer"
                                >
                                  Full Profile →
                                </button>
                              </td>
                            </tr>
                          );
                        });
                      })()}
                    </tbody>
                  </table>
                </div>

                {/* Selected Player Telemetry Inspector Card */}
                {selectedTrack && (
                  <div className="p-4 rounded-xl bg-[#111420] border border-emerald-500/30 space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-base font-bold text-white">Track #{selectedTrack.track_id}</span>
                        {selectedTrack.persistent_id && (
                          <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 font-mono text-xs font-bold border border-emerald-500/30">
                            Match Identity {selectedTrack.persistent_id}
                          </span>
                        )}
                        <span className="text-xs text-slate-400">• Team: {selectedTrack.team}</span>
                      </div>
                      <button
                        onClick={() => setSelectedTrack(null)}
                        className="text-xs text-slate-400 hover:text-white cursor-pointer"
                      >
                        ✕ Close
                      </button>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                      <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#232a3d]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Active Window</span>
                        <p className="font-mono font-bold text-white mt-0.5">
                          Frames #{selectedTrack.first_frame || 0} - #{selectedTrack.last_frame || selectedTrack.duration_frames || 0}
                        </p>
                      </div>

                      <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#232a3d]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Cumulative Distance</span>
                        <p className="font-mono font-bold text-emerald-400 mt-0.5">
                          {metadata?.is_calibrated
                            ? (selectedTrack.distance_cumulative != null
                                ? `${selectedTrack.distance_cumulative.toFixed(1)} m`
                                : '--')
                            : 'Not calibrated'}
                        </p>
                      </div>

                      <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#232a3d]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Recent Speed</span>
                        <p className="font-mono font-bold text-cyan-400 mt-0.5">
                          {metadata?.is_calibrated
                            ? (selectedTrack.speed_instant != null
                                ? `${selectedTrack.speed_instant.toFixed(1)} km/h`
                                : '--')
                            : 'Not calibrated'}
                        </p>
                      </div>

                      <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#232a3d]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Spatial Calibrated</span>
                        <p className="font-mono font-bold text-amber-400 mt-0.5">
                          {metadata?.is_calibrated ? 'Planar Homography (FIFA Metric)' : 'Not calibrated (Image Plane)'}
                        </p>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Tab 2: Ball & Possession */}
            {activeInspectorTab === 'ball' && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="p-4 rounded-xl bg-[#111420] border border-[#20273a]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Tracked Points</span>
                    <p className="text-xl font-bold text-white mt-1 font-mono">
                      {ballSummary?.total_tracked_points ?? '--'}
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      {ballSummary?.detected_points ?? 0} direct detections, {ballSummary?.interpolated_points ?? 0} projected
                    </p>
                  </div>

                  <div className="p-4 rounded-xl bg-[#111420] border border-[#20273a]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Detection Continuity</span>
                    <p className="text-xl font-bold text-emerald-400 mt-1 font-mono">
                      {ballSummary?.detection_rate != null
                        ? `${(ballSummary.detection_rate * 100).toFixed(1)}%`
                        : '--'}
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5">Ratio of frames with confirmed ball presence</p>
                  </div>

                  <div className="p-4 rounded-xl bg-[#111420] border border-[#20273a]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Active Ball Status</span>
                    <p className="text-xl font-bold text-cyan-400 mt-1 font-mono">In Play</p>
                    <p className="text-[11px] text-slate-400 mt-0.5">Smooth trajectory filter applied</p>
                  </div>
                </div>

                {ballSummary?.player_possession_frame_counts &&
                  Object.keys(ballSummary.player_possession_frame_counts).length > 0 && (
                    <div className="p-4 rounded-xl bg-[#111420] border border-[#20273a]">
                      <h4 className="text-xs font-semibold text-slate-200 mb-3">
                        Player Possession Dominance (Proximity Estimated):
                      </h4>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                        {Object.entries(ballSummary.player_possession_frame_counts).map(([trackId, frames]) => (
                          <div key={trackId} className="p-2.5 rounded-lg bg-[#181d2c] border border-[#252e42]">
                            <p className="text-xs font-mono font-bold text-white">Track #{trackId}</p>
                            <p className="text-[11px] text-emerald-400 font-mono mt-0.5">
                              {frames} frames in possession
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
              </div>
            )}

            {/* Tab 3: Detections */}
            {activeInspectorTab === 'detections' && (
              <div className="space-y-4">
                <p className="text-xs text-slate-400">
                  Frame-by-frame raw detections extracted by YOLOv8 (showing first sample batch):
                </p>

                {detectionsData?.frames && detectionsData.frames.length > 0 ? (
                  <div className="space-y-2 max-h-96 overflow-y-auto">
                    {detectionsData.frames.slice(0, 10).map((frame) => (
                      <div
                        key={frame.frame_index}
                        className="p-3 rounded-lg bg-[#111420] border border-[#20273a] text-xs flex items-center justify-between"
                      >
                        <div>
                          <span className="font-mono font-bold text-white">Frame #{frame.frame_index}</span>
                          <span className="text-slate-400 ml-2 font-mono">
                            ({frame.timestamp_seconds.toFixed(2)}s)
                          </span>
                        </div>
                        <div className="flex items-center gap-3">
                          <span className="text-slate-300">
                            {frame.detections_count} player/referee object(s)
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-mono ${
                              frame.ball?.detected
                                ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                                : 'bg-slate-800 text-slate-400'
                            }`}
                          >
                            Ball: {frame.ball?.detected ? 'Detected' : 'Occluded'}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400 text-center py-6 bg-[#111420] rounded-lg">
                    No frame detection samples returned.
                  </p>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
