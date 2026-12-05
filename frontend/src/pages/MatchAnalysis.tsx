import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Crosshair,
  Sliders,
  Play,
  Film,
  Activity,
  Layers,
  CheckCircle2,
  AlertCircle,
  XCircle,
  Clock,
  Sparkles,
  RefreshCw,
  Gauge,
  Users,
  CircleDot,
  ArrowRight,
  Eye,
  Loader2,
  Shield,
  Trash2,
} from 'lucide-react';
import { VideoUploader } from '../components/video/VideoUploader';
import { VideoPreview } from '../components/video/VideoPreview';
import { VideoMetadataCard } from '../components/video/VideoMetadataCard';
import { StatusBadge } from '../components/shared/StatusBadge';
import { LoadingState } from '../components/shared/LoadingState';
import { useToast } from '../components/shared/Toast';
import {
  useVideos,
  useVideo,
  useDeleteVideo,
  useDeleteAllVideos,
  useJobs,
  useCreateJob,
  useCancelJob,
  useJobProgress,
  useAnalysisSummary,
} from '../hooks/useApi';
import { useAnalysisSession } from '../context/AnalysisContext';
import { Video, AnalysisConfig, AnalysisJob } from '../types';

export const MatchAnalysis: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { activeVideoId, setActiveVideoId, activeJobId, setActiveJobId } = useAnalysisSession();

  const initialVideoId = searchParams.get('videoId') || activeVideoId || '';
  const initialJobId = searchParams.get('jobId') || activeJobId || null;

  const toast = useToast();
  const { data: videosData, isLoading: isLoadingVideos } = useVideos();
  const [selectedVideoId, setSelectedVideoIdState] = useState<string>(initialVideoId);
  const [selectedJobId, setSelectedJobIdState] = useState<string | null>(initialJobId);

  const setSelectedVideoId = (id: string) => {
    setSelectedVideoIdState(id);
    setActiveVideoId(id);
  };

  const setSelectedJobId = (id: string | null) => {
    setSelectedJobIdState(id);
    if (id) setActiveJobId(id);
  };

  const { data: currentVideo } = useVideo(selectedVideoId);
  const { data: jobsData, refetch: refetchJobs } = useJobs();
  const createJobMutation = useCreateJob();
  const cancelJobMutation = useCancelJob();
  const deleteVideoMutation = useDeleteVideo();
  const deleteAllVideosMutation = useDeleteAllVideos();
  const [confirmClearAll, setConfirmClearAll] = useState(false);

  // Analysis Configuration State - Default to Fast Mode (2x cadence) for rapid tactical turnaround
  const [config, setConfig] = useState<AnalysisConfig>({
    detection_confidence: 0.35,
    frame_sample_rate: 2,
    processing_mode: 'fast',
    max_frames: 400,
  });

  const [activeTab, setActiveTab] = useState<'upload' | 'select'>('upload');

  // Sync selected video if query param changes or active video changes
  useEffect(() => {
    if (initialVideoId && initialVideoId !== selectedVideoId) {
      setSelectedVideoId(initialVideoId);
    }
  }, [initialVideoId]);

  // Sync selected video with available videos; auto-clear stale IDs when workspace is clean/deleted
  useEffect(() => {
    if (!videosData) return;
    const list = videosData.videos || [];
    if (list.length === 0) {
      if (selectedVideoId) {
        setSelectedVideoIdState('');
        setActiveVideoId(null);
        setSelectedJobIdState(null);
        setActiveJobId(null);
        setSearchParams({});
      }
      return;
    }
    if (selectedVideoId && !list.some((v) => v.id === selectedVideoId)) {
      const nextId = list[0].id;
      setSelectedVideoId(nextId);
      setSelectedJobIdState(null);
      setSearchParams({ videoId: nextId });
    } else if (!selectedVideoId) {
      const vid = activeVideoId && list.some((v) => v.id === activeVideoId)
        ? activeVideoId
        : list[0].id;
      setSelectedVideoId(vid);
    }
  }, [videosData, selectedVideoId, activeVideoId]);

  const handleDeleteVideo = async (videoId: string, filename?: string) => {
    try {
      await deleteVideoMutation.mutateAsync(videoId);
      if (selectedVideoId === videoId) {
        setSelectedVideoIdState('');
        setActiveVideoId(null);
        setSelectedJobIdState(null);
        setActiveJobId(null);
        setSearchParams({});
      }
      toast.success('Video Deleted', `${filename || videoId.slice(0, 8)} and its analysis artifacts were deleted.`);
    } catch (err: any) {
      toast.error('Delete Failed', err.message || 'Could not delete video.');
    }
  };

  const handleClearAllVideos = async () => {
    try {
      const res = await deleteAllVideosMutation.mutateAsync();
      setConfirmClearAll(false);
      setSelectedVideoIdState('');
      setActiveVideoId(null);
      setSelectedJobIdState(null);
      setActiveJobId(null);
      setSearchParams({});
      setActiveTab('upload');
      toast.success('Workspace Cleared', res?.message || 'All old videos and analysis data removed.');
    } catch (err: any) {
      toast.error('Clear Failed', err.message || 'Could not clear videos.');
    }
  };

  const currentVideoJobs = jobsData?.jobs?.filter((j) => j.video_id === selectedVideoId) || [];

  // Auto-select latest job for this video if none selected
  useEffect(() => {
    if (currentVideoJobs.length > 0 && !selectedJobId) {
      setSelectedJobId(currentVideoJobs[0].id);
    }
  }, [currentVideoJobs, selectedJobId]);

  const activeJob = currentVideoJobs.find((j) => j.id === selectedJobId) || currentVideoJobs[0];
  const isJobRunning =
    activeJob && ['queued', 'validating', 'preprocessing', 'processing'].includes(activeJob.status);

  // Poll progress if a job is actively running
  const { data: progressData } = useJobProgress(activeJob?.id, Boolean(isJobRunning));
  const { data: summaryData } = useAnalysisSummary(
    activeJob?.status === 'completed' ? activeJob.id : undefined
  );

  const handleStartAnalysis = async () => {
    if (!selectedVideoId) {
      toast.error('Selection Required', 'Please select or upload a match video first.');
      return;
    }

    try {
      const job = await createJobMutation.mutateAsync({
        videoId: selectedVideoId,
        config,
      });
      setSelectedJobId(job.id);
      toast.success(
        'Analysis Pipeline Started',
        `Job ${job.id.slice(0, 8)} queued using YOLOv8 + ByteTrack on ${config.processing_mode} mode.`
      );
      refetchJobs();
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to start analysis.';
      toast.error('Analysis Request Failed', msg);
    }
  };

  const handleCancelJob = async (jobId: string) => {
    try {
      await cancelJobMutation.mutateAsync(jobId);
      toast.info('Job Cancelled', `Analysis job ${jobId.slice(0, 8)} was stopped.`);
      refetchJobs();
    } catch (err: any) {
      toast.error('Cancellation Failed', err.message);
    }
  };

  return (
    <div className="space-y-6">
      {/* Workspace Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Crosshair className="w-5 h-5 text-emerald-400" /> Match Analysis Workspace
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Ingest match footage, execute YOLOv8 detection & ByteTrack tracking pipelines, and inspect CV telemetry
          </p>
        </div>

        {/* Video selector toggle */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setActiveTab('upload')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${activeTab === 'upload'
                ? 'bg-emerald-500 text-slate-950 shadow-md shadow-emerald-500/20'
                : 'bg-[#181d2c] text-slate-400 hover:text-slate-200'
              }`}
          >
            Upload New Video
          </button>
          <button
            onClick={() => setActiveTab('select')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${activeTab === 'select'
                ? 'bg-emerald-500 text-slate-950 shadow-md shadow-emerald-500/20'
                : 'bg-[#181d2c] text-slate-400 hover:text-slate-200'
              }`}
          >
            Select Existing ({videosData?.total || 0})
          </button>
          {(videosData?.total || 0) > 0 && (
            confirmClearAll ? (
              <div className="flex items-center gap-1.5 ml-1">
                <button
                  onClick={handleClearAllVideos}
                  disabled={deleteAllVideosMutation.isPending}
                  className="px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold cursor-pointer disabled:opacity-50"
                >
                  {deleteAllVideosMutation.isPending ? 'Clearing...' : 'Confirm Clear All'}
                </button>
                <button
                  onClick={() => setConfirmClearAll(false)}
                  className="px-2.5 py-1.5 rounded-lg bg-[#181d2c] text-slate-300 text-xs cursor-pointer"
                >
                  Cancel
                </button>
              </div>
            ) : (
              <button
                onClick={() => setConfirmClearAll(true)}
                className="px-3 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-400 text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
                title="Delete all uploaded videos and previous analysis jobs"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Clear Old Videos
              </button>
            )
          )}
        </div>
      </div>

      {/* Main Two-Column Studio Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Media Player & Ingestion (7 cols) */}
        <div className="lg:col-span-7 space-y-6">
          {activeTab === 'upload' ? (
            <VideoUploader
              onUploadSuccess={(video) => {
                setSelectedVideoId(video.id);
                setSelectedJobIdState(null);
                setSearchParams({ videoId: video.id });
                setActiveTab('select');
              }}
            />
          ) : (
            <div className="bg-[#141824] border border-[#23293b] rounded-xl p-4 space-y-3">
              <div className="flex items-center justify-between">
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Uploaded Match Footage ({videosData?.videos?.length || 0})
                </label>
              </div>
              {!videosData?.videos?.length ? (
                <p className="text-xs text-slate-400 py-3">
                  No uploaded videos yet. Switch to Upload New Video to ingest match footage.
                </p>
              ) : (
                <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                  {videosData.videos.map((v) => {
                    const isSelected = v.id === selectedVideoId;
                    return (
                      <div
                        key={v.id}
                        className={`flex items-center justify-between gap-3 p-2.5 rounded-lg border transition-colors ${
                          isSelected
                            ? 'bg-emerald-500/10 border-emerald-500/40'
                            : 'bg-[#1b2133] border-[#2a344d] hover:border-slate-500'
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            setSelectedVideoId(v.id);
                            setSelectedJobIdState(null);
                            setSearchParams({ videoId: v.id });
                          }}
                          className="flex-1 text-left min-w-0 cursor-pointer"
                        >
                          <p className="text-xs font-semibold text-slate-100 truncate">
                            {v.original_filename}
                          </p>
                          <p className="text-[10px] font-mono text-slate-400">
                            {v.width}x{v.height} • {(v.file_size / (1024 * 1024)).toFixed(1)} MB • {v.id.slice(0, 8)}
                          </p>
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteVideo(v.id, v.original_filename)}
                          disabled={deleteVideoMutation.isPending}
                          className="p-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-400 cursor-pointer disabled:opacity-50 shrink-0"
                          title={`Delete ${v.original_filename}`}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {currentVideo && (
            <>
              <VideoPreview
                video={currentVideo}
                onDelete={() => handleDeleteVideo(currentVideo.id, currentVideo.original_filename)}
                isDeleting={deleteVideoMutation.isPending}
              />
              <VideoMetadataCard video={currentVideo} />
            </>
          )}

          {/* Active Job CV Execution & Results Card */}
          {activeJob ? (
            <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6 relative overflow-hidden">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-emerald-400" />
                  <div>
                    <h3 className="text-sm font-semibold text-white">
                      Pipeline Status: {activeJob.id.slice(0, 8)}
                    </h3>
                    <p className="text-[11px] text-slate-400">
                      YOLOv8 Detection • ByteTrack Multi-Object Tracking • Jersey Classification
                    </p>
                  </div>
                </div>
                <StatusBadge status={activeJob.status} />
              </div>

              {/* Running / Processing View */}
              {isJobRunning && (
                <div className="space-y-4 bg-[#10131d]/80 rounded-xl p-5 border border-[#21283d]">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-emerald-400 flex items-center gap-2">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      {progressData?.progress_message || activeJob.progress_message || 'Analyzing match footage...'}
                    </span>
                    <span className="font-mono text-white font-bold">
                      {Math.round(progressData?.progress ?? activeJob.progress ?? 0)}%
                    </span>
                  </div>

                  {/* Progress Bar */}
                  <div className="w-full bg-[#1b2234] rounded-full h-2.5 overflow-hidden border border-[#2a344d]">
                    <div
                      className="bg-gradient-to-r from-emerald-500 to-teal-400 h-2.5 rounded-full transition-all duration-300"
                      style={{ width: `${Math.max(4, Math.round(progressData?.progress ?? activeJob.progress ?? 0))}%` }}
                    />
                  </div>

                  {/* Live Telemetry Pills */}
                  {progressData?.metrics && (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-2 text-center">
                      <div className="p-2 rounded-lg bg-[#151926] border border-[#232a3e]">
                        <p className="text-[10px] text-slate-400 uppercase">Frames</p>
                        <p className="font-mono text-xs font-bold text-slate-200">
                          {progressData.metrics.processed_frames || 0} / {progressData.metrics.total_video_frames || '?'}
                        </p>
                      </div>
                      <div className="p-2 rounded-lg bg-[#151926] border border-[#232a3e]">
                        <p className="text-[10px] text-slate-400 uppercase">Speed</p>
                        <p className="font-mono text-xs font-bold text-emerald-400">
                          {progressData.metrics.average_fps ? `${progressData.metrics.average_fps.toFixed(1)} FPS` : '--'}
                        </p>
                      </div>
                      <div className="p-2 rounded-lg bg-[#151926] border border-[#232a3e]">
                        <p className="text-[10px] text-slate-400 uppercase">Detections</p>
                        <p className="font-mono text-xs font-bold text-cyan-400">
                          {progressData.metrics.total_detections || 0}
                        </p>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Completed View */}
              {activeJob.status === 'completed' && (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0" />
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-emerald-300">
                          Inference & Tracking Complete
                        </p>
                        <p className="text-[11px] text-slate-400">
                          Annotated video and structured trajectory dataset successfully generated.
                        </p>
                      </div>
                    </div>

                    <button
                      onClick={() => navigate(`/studio?jobId=${activeJob.id}`)}
                      className="w-full sm:w-auto justify-center px-4 py-2.5 sm:py-2 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs flex items-center gap-1.5 shadow-md shadow-emerald-500/20 cursor-pointer transition-all shrink-0"
                    >
                      <Film className="w-3.5 h-3.5" />
                      Open in Video Studio
                      <ArrowRight className="w-3.5 h-3.5" />
                    </button>
                  </div>

                  {/* Summary Metric Cards - Truthful Multi-Layer Counting */}
                  {summaryData?.metadata && (
                    <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
                      <div className="p-3 rounded-xl bg-[#161b28] border border-[#232a3e] text-center">
                        <Users className="w-4 h-4 text-emerald-400 mx-auto mb-1" />
                        <p className="text-[10px] text-slate-400 uppercase font-semibold">Persistent Players</p>
                        <p className="font-mono text-base font-bold text-white mt-0.5">
                          {summaryData.metadata.estimated_unique_players ?? '--'}
                        </p>
                        <span className="text-[9px] text-slate-500 font-mono">
                          {summaryData.metadata.team_a_players ?? 0} A / {summaryData.metadata.team_b_players ?? 0} B
                        </span>
                      </div>

                      <div className="p-3 rounded-xl bg-[#161b28] border border-[#232a3e] text-center">
                        <Shield className="w-4 h-4 text-amber-400 mx-auto mb-1" />
                        <p className="text-[10px] text-slate-400 uppercase font-semibold">Referees</p>
                        <p className="font-mono text-base font-bold text-amber-400 mt-0.5">
                          {summaryData.metadata.referees ?? 0}
                        </p>
                        <span className="text-[9px] text-slate-500 font-mono">
                          {summaryData.metadata.goalkeepers ?? 0} Team GKs tracked
                        </span>
                      </div>

                      <div className="p-3 rounded-xl bg-[#161b28] border border-[#232a3e] text-center">
                        <Layers className="w-4 h-4 text-cyan-400 mx-auto mb-1" />
                        <p className="text-[10px] text-slate-400 uppercase font-semibold">ByteTrack IDs</p>
                        <p className="font-mono text-base font-bold text-white mt-0.5">
                          {summaryData.metadata.short_term_tracklets ?? summaryData.metadata.unique_tracks ?? '--'}
                        </p>
                        <span className="text-[9px] text-slate-500 font-mono">Short-term tracklets</span>
                      </div>

                      <div className="p-3 rounded-xl bg-[#161b28] border border-[#232a3e] text-center">
                        <Activity className="w-4 h-4 text-blue-400 mx-auto mb-1" />
                        <p className="text-[10px] text-slate-400 uppercase font-semibold">Total Detections</p>
                        <p className="font-mono text-base font-bold text-white mt-0.5">
                          {summaryData.metadata.total_detections ? summaryData.metadata.total_detections.toLocaleString() : '--'}
                        </p>
                        <span className="text-[9px] text-slate-500 font-mono">Raw box hits</span>
                      </div>

                      <div className="p-3 rounded-xl bg-[#161b28] border border-[#232a3e] text-center">
                        <CircleDot className="w-4 h-4 text-yellow-400 mx-auto mb-1" />
                        <p className="text-[10px] text-slate-400 uppercase font-semibold">Ball Telemetry</p>
                        <p className="font-mono text-base font-bold text-white mt-0.5">
                          {summaryData.metadata.ball_detections ?? '--'}
                        </p>
                        <span className="text-[9px] text-slate-500 font-mono">Confirmed points</span>
                      </div>

                      <div className="p-3 rounded-xl bg-[#161b28] border border-[#232a3e] text-center">
                        <Gauge className="w-4 h-4 text-purple-400 mx-auto mb-1" />
                        <p className="text-[10px] text-slate-400 uppercase font-semibold">Inference FPS</p>
                        <p className="font-mono text-base font-bold text-white mt-0.5">
                          {summaryData.metadata.average_fps ? `${summaryData.metadata.average_fps.toFixed(1)}` : '--'}
                        </p>
                        <span className="text-[9px] text-slate-500 font-mono">Processing rate</span>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Failed View */}
              {activeJob.status === 'failed' && (
                <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center gap-3">
                  <AlertCircle className="w-5 h-5 text-rose-400 flex-shrink-0" />
                  <div>
                    <p className="text-xs font-semibold text-rose-300">Pipeline Execution Failed</p>
                    <p className="text-[11px] text-slate-400">
                      {activeJob.progress_message || 'An error occurred during frame processing.'}
                    </p>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6 text-center">
              <Sparkles className="w-6 h-6 text-emerald-400 mx-auto mb-2 opacity-60" />
              <h3 className="text-sm font-semibold text-slate-200">No Job Selected</h3>
              <p className="text-xs text-slate-400 max-w-sm mx-auto mt-1">
                Configure your detection confidence and cadence parameters on the right to start an analysis job.
              </p>
            </div>
          )}
        </div>

        {/* Right Column: Configuration & Jobs (5 cols) */}
        <div className="lg:col-span-5 space-y-6">
          {/* Analysis Configuration Card */}
          <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-1">
              <Sliders className="w-4 h-4 text-emerald-400" /> Pipeline Configuration
            </h3>
            <p className="text-xs text-slate-400 mb-5">
              Tune inference parameters before initiating asynchronous analysis jobs
            </p>

            <div className="space-y-5">
              {/* Detection Confidence Slider */}
              <div>
                <div className="flex justify-between items-center mb-1.5">
                  <label className="text-xs font-medium text-slate-300">
                    Detection Confidence Threshold
                  </label>
                  <span className="font-mono text-xs font-semibold text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                    {config.detection_confidence.toFixed(2)}
                  </span>
                </div>
                <input
                  type="range"
                  min="0.10"
                  max="0.95"
                  step="0.05"
                  value={config.detection_confidence}
                  onChange={(e) =>
                    setConfig({ ...config, detection_confidence: parseFloat(e.target.value) })
                  }
                  className="w-full accent-emerald-500 bg-[#1c2233] h-1.5 rounded-lg cursor-pointer"
                />
                <span className="text-[10px] text-slate-400">
                  Higher threshold minimizes false positives for distant sideline players.
                </span>
              </div>

              {/* Frame Sampling Strategy */}
              <div>
                <div className="flex justify-between items-center mb-1.5">
                  <label className="text-xs font-medium text-slate-300">Frame Sample Rate</label>
                  <span className="font-mono text-xs font-semibold text-cyan-400 bg-cyan-500/10 px-2 py-0.5 rounded border border-cyan-500/20">
                    Every {config.frame_sample_rate} frame(s)
                  </span>
                </div>
                <select
                  value={config.frame_sample_rate}
                  onChange={(e) =>
                    setConfig({ ...config, frame_sample_rate: parseInt(e.target.value, 10) })
                  }
                  className="w-full bg-[#1b2133] border border-[#2a344d] rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-emerald-500"
                >
                  <option value={1}>Full Cadence (1x - All frames processed)</option>
                  <option value={2}>Half Cadence (2x - Every 2nd frame)</option>
                  <option value={5}>Fast Sampling (5x - Every 5th frame)</option>
                  <option value={10}>Keyframe Scout (10x - Every 10th frame)</option>
                </select>
              </div>

              {/* Processing Mode */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-medium text-slate-300">
                    Analysis Pipeline Mode
                  </label>
                  {config.processing_mode === 'fast' && (
                    <span className="text-[10px] font-mono text-emerald-400 bg-emerald-500/10 px-1.5 py-0.5 rounded border border-emerald-500/20">
                      ⚡ 2x-3x Speedup
                    </span>
                  )}
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {(['fast', 'standard', 'detailed'] as const).map((mode) => (
                    <button
                      key={mode}
                      onClick={() => {
                        const newRate = mode === 'fast' ? (config.frame_sample_rate === 1 ? 2 : config.frame_sample_rate) : config.frame_sample_rate;
                        setConfig({ ...config, processing_mode: mode, frame_sample_rate: newRate });
                      }}
                      className={`px-3 py-2 rounded-lg text-xs font-medium capitalize border transition-all cursor-pointer ${config.processing_mode === mode
                          ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40 shadow-sm'
                          : 'bg-[#191e2e] text-slate-400 border-[#262f44] hover:text-slate-200'
                        }`}
                    >
                      {mode} {mode === 'fast' && '★'}
                    </button>
                  ))}
                </div>
                <p className="text-[10px] text-slate-400 mt-1.5">
                  {config.processing_mode === 'fast'
                    ? 'Fast mode utilizes 2x cadence and multi-threaded CPU acceleration for rapid analysis.'
                    : config.processing_mode === 'standard'
                      ? 'Balanced performance analyzing full frames with standard ByteTrack thresholds.'
                      : 'Maximum resolution analysis for research and benchmark datasets.'}
                </p>
              </div>

              {/* Analysis Footage Scope */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-medium text-slate-300">
                    Analysis Footage Scope
                  </label>
                  {config.max_frames && (
                    <span className="text-[10px] font-mono text-cyan-400 bg-cyan-500/10 px-1.5 py-0.5 rounded border border-cyan-500/20">
                      Capped at {config.max_frames} frames
                    </span>
                  )}
                </div>
                <select
                  value={config.max_frames ? String(config.max_frames) : 'all'}
                  onChange={(e) => {
                    const val = e.target.value === 'all' ? null : parseInt(e.target.value, 10);
                    setConfig({ ...config, max_frames: val });
                  }}
                  className="w-full bg-[#1b2133] border border-[#2a344d] rounded-lg px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-emerald-500 cursor-pointer"
                >
                  <option value={200}>⚡ Quick Action Clip (~15s - Instant ~20s turnaround)</option>
                  <option value={400}>🏃 Tactical Sequence (~30s - Rapid ~45s turnaround)</option>
                  <option value={800}>⏱ Extended Phase (~1 min analysis)</option>
                  <option value="all">🌐 Entire Video Footage (Full Match Duration)</option>
                </select>
                <span className="text-[10px] text-slate-400 mt-1 block">
                  Select clip duration for rapid turnaround, or choose entire video for full-match analysis.
                </span>
              </div>

              <div className="pt-2">
                <button
                  onClick={handleStartAnalysis}
                  disabled={!selectedVideoId || createJobMutation.isPending}
                  className="w-full py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 disabled:opacity-50 text-slate-950 font-bold text-xs md:text-sm flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/20 transition-all cursor-pointer"
                >
                  <Play className="w-4 h-4 fill-current" />
                  {createJobMutation.isPending ? 'Queuing Pipeline Job...' : 'Start Match Analysis'}
                </button>
              </div>
            </div>
          </div>

          {/* Job Pipeline History Card */}
          <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                <Activity className="w-4 h-4 text-emerald-400" /> Pipeline Execution Jobs
              </h3>
              <button
                onClick={() => refetchJobs()}
                className="p-1.5 text-slate-400 hover:text-white rounded-lg transition-colors cursor-pointer"
                title="Refresh Jobs"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            </div>

            {currentVideoJobs.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-6 bg-[#161b28] rounded-lg border border-[#232a3e]">
                No jobs initiated for this video yet. Configure parameters and click "Start Match Analysis".
              </p>
            ) : (
              <div className="space-y-3">
                {currentVideoJobs.map((job) => {
                  const isSelected = job.id === selectedJobId;
                  return (
                    <div
                      key={job.id}
                      onClick={() => setSelectedJobId(job.id)}
                      className={`p-3.5 rounded-lg border text-xs space-y-2 cursor-pointer transition-all ${isSelected
                          ? 'bg-[#1a2133] border-emerald-500/50 shadow-sm'
                          : 'bg-[#181d2c] border-[#262f44] hover:border-slate-600'
                        }`}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <StatusBadge status={job.status} />
                          <span className="font-mono text-[10px] text-slate-400">
                            {job.id.slice(0, 8)}
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          {job.status === 'completed' && (
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                navigate(`/studio?jobId=${job.id}`);
                              }}
                              className="text-[10px] text-emerald-400 hover:text-emerald-300 font-semibold flex items-center gap-1"
                            >
                              <Eye className="w-3 h-3" /> View Studio
                            </button>
                          )}

                          {['queued', 'validating', 'preprocessing', 'processing'].includes(job.status) && (
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                handleCancelJob(job.id);
                              }}
                              className="text-[11px] font-medium text-rose-400 hover:text-rose-300 transition-colors"
                            >
                              Cancel
                            </button>
                          )}
                        </div>
                      </div>

                      <p className="text-slate-300 text-[11px] leading-snug">
                        {job.progress_message || 'Queued in processing engine'}
                      </p>

                      <div className="flex justify-between items-center text-[10px] text-slate-400 font-mono pt-1 border-t border-[#232a3e]">
                        <span>Mode: {job.config?.processing_mode || 'standard'}</span>
                        <span>{new Date(job.created_at).toLocaleTimeString()}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
