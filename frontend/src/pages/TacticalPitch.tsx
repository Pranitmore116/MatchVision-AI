import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Map,
  Compass,
  Play,
  Pause,
  RotateCcw,
  Sliders,
  CheckCircle2,
  AlertCircle,
  Eye,
  Layers,
  CircleDot,
  Users,
  Target,
  Maximize2,
  Sparkles,
  ChevronRight,
  Info,
  Save,
  X,
  Plus,
  Trash2,
  Camera,
} from 'lucide-react';
import {
  useJobs,
  usePitchCalibration,
  usePitchSnapshot,
  useSaveCalibration,
  useAnalysisSummary,
} from '../hooks/useApi';
import { useAnalysisSession } from '../context/AnalysisContext';
import { apiClient } from '../api/client';
import { LoadingState } from '../components/shared/LoadingState';
import { PitchPlayerPoint } from '../types';

export const TacticalPitch: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { activeJobId, setActiveJobId } = useAnalysisSession();
  const initialJobId = searchParams.get('jobId') || activeJobId || '';

  const { data: jobsData, isLoading: isLoadingJobs } = useJobs();
  const completedJobs = jobsData?.jobs.filter((j) => j.status === 'completed') || [];

  const [selectedJobId, setSelectedJobId] = useState<string>(initialJobId);
  const [currentTime, setCurrentTime] = useState<number>(0.0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [teamFilter, setTeamFilter] = useState<'all' | 'Team A' | 'Team B' | 'referee'>('all');
  const [showCentroids, setShowCentroids] = useState<boolean>(true);
  const [showTrajectories, setShowTrajectories] = useState<boolean>(true);
  const [selectedPlayer, setSelectedPlayer] = useState<PitchPlayerPoint | null>(null);
  const [isCalibModalOpen, setIsCalibModalOpen] = useState<boolean>(false);

  // Auto-select job from URL, active session memory, or first completed job
  useEffect(() => {
    if (initialJobId && initialJobId !== selectedJobId) {
      setSelectedJobId(initialJobId);
      setActiveJobId(initialJobId);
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
  }, [initialJobId, completedJobs, selectedJobId, activeJobId]);

  const { data: calibData, refetch: refetchCalib } = usePitchCalibration(selectedJobId);
  const { data: summaryData } = useAnalysisSummary(selectedJobId);
  const { data: pitchSnapshot } = usePitchSnapshot(selectedJobId, currentTime);
  const saveCalibMutation = useSaveCalibration();

  // Playback timer loop: accurately bound to video duration
  const maxDuration =
    summaryData?.metadata?.video_duration_seconds ||
    (summaryData?.metadata?.total_video_frames && summaryData.metadata.video_fps
      ? summaryData.metadata.total_video_frames / summaryData.metadata.video_fps
      : 30.0);

  useEffect(() => {
    let interval: any;
    if (isPlaying) {
      interval = setInterval(() => {
        setCurrentTime((prev) => {
          if (prev >= maxDuration) {
            setIsPlaying(false);
            return 0.0;
          }
          return Math.round((prev + 0.1) * 10) / 10;
        });
      }, 100);
    }
    return () => clearInterval(interval);
  }, [isPlaying, maxDuration]);

  // Pitch dimensions (standard FIFA 105 x 68 meters)
  const pitchL = calibData?.pitch_dimensions?.length || 105.0;
  const pitchW = calibData?.pitch_dimensions?.width || 68.0;

  // Actual video frame dimensions for uncalibrated projection
  const videoW = summaryData?.metadata?.video_width || 1280;
  const videoH = summaryData?.metadata?.video_height || 720;

  // Coordinate mapping for SVG canvas (viewBox 0 0 1050 680)
  const scaleX = (x: number | null) => {
    if (x == null) return 525;
    if (!calibData?.is_calibrated) {
      // Map normalized image coordinates across actual video width
      return Number(Math.min(1040, Math.max(10, (x / videoW) * 1050)).toFixed(2));
    }
    return Number(((x / pitchL) * 1050).toFixed(2));
  };

  const scaleY = (y: number | null) => {
    if (y == null) return 340;
    if (!calibData?.is_calibrated) {
      // Map normalized image coordinates across actual video height
      return Number(Math.min(670, Math.max(10, (y / videoH) * 680)).toFixed(2));
    }
    return Number(((y / pitchW) * 680).toFixed(2));
  };

  // Calibration Form State
  const [corrsList, setCorrsList] = useState<Array<{ landmark_id: string; u: number; v: number }>>([
    { landmark_id: 'corner_top_left', u: 220, v: 260 },
    { landmark_id: 'corner_bottom_left', u: 120, v: 960 },
    { landmark_id: 'halfway_top', u: 960, v: 250 },
    { landmark_id: 'center_spot', u: 960, v: 560 },
    { landmark_id: 'halfway_bottom', u: 960, v: 980 },
    { landmark_id: 'corner_top_right', u: 1700, v: 260 },
    { landmark_id: 'corner_bottom_right', u: 1800, v: 960 },
  ]);
  const [isJsonMode, setIsJsonMode] = useState<boolean>(false);
  const [testResult, setTestResult] = useState<{
    success?: boolean;
    is_valid?: boolean;
    status?: string;
    reprojection_error?: number;
    quality_score?: number;
    message?: string;
  } | null>(null);
  const [isTesting, setIsTesting] = useState<boolean>(false);
  const [corrsInput, setCorrsInput] = useState<string>(
    JSON.stringify(
      [
        { landmark_id: 'corner_top_left', image_point: [220, 260] },
        { landmark_id: 'corner_bottom_left', image_point: [120, 960] },
        { landmark_id: 'halfway_top', image_point: [960, 250] },
        { landmark_id: 'center_spot', image_point: [960, 560] },
        { landmark_id: 'halfway_bottom', image_point: [960, 980] },
        { landmark_id: 'corner_top_right', image_point: [1700, 260] },
        { landmark_id: 'corner_bottom_right', image_point: [1800, 960] },
      ],
      null,
      2
    )
  );

  // Sync saved calibration into list when modal opens
  useEffect(() => {
    if (calibData?.correspondences && calibData.correspondences.length >= 4) {
      const items = calibData.correspondences.map((c) => ({
        landmark_id: c.landmark_id || 'corner_top_left',
        u: c.image_point ? c.image_point[0] : 0,
        v: c.image_point ? c.image_point[1] : 0,
      }));
      setCorrsList(items);
      setCorrsInput(JSON.stringify(calibData.correspondences, null, 2));
    }
  }, [calibData]);

  const handleSelectPreset = (presetKey: string) => {
    if (!calibData?.presets || !calibData.presets[presetKey]) return;
    const preset = calibData.presets[presetKey];
    const items = preset.correspondences.map((c) => ({
      landmark_id: c.landmark_id,
      u: c.image_point[0],
      v: c.image_point[1],
    }));
    setCorrsList(items);
    setCorrsInput(JSON.stringify(preset.correspondences, null, 2));
    setTestResult(null);
  };

  const handleAddCorrespondence = () => {
    const updated = [...corrsList, { landmark_id: 'center_spot', u: 960, v: 540 }];
    setCorrsList(updated);
    setCorrsInput(
      JSON.stringify(
        updated.map((c) => ({ landmark_id: c.landmark_id, image_point: [c.u, c.v] })),
        null,
        2
      )
    );
  };

  const handleRemoveCorrespondence = (idx: number) => {
    if (corrsList.length <= 4) {
      alert('At least 4 correspondence points are mathematically required for planar homography.');
      return;
    }
    const updated = corrsList.filter((_, i) => i !== idx);
    setCorrsList(updated);
    setCorrsInput(
      JSON.stringify(
        updated.map((c) => ({ landmark_id: c.landmark_id, image_point: [c.u, c.v] })),
        null,
        2
      )
    );
  };

  const handleUpdateCorrespondence = (idx: number, field: string, val: any) => {
    const updated = [...corrsList];
    updated[idx] = { ...updated[idx], [field]: val };
    setCorrsList(updated);
    setCorrsInput(
      JSON.stringify(
        updated.map((c) => ({ landmark_id: c.landmark_id, image_point: [Number(c.u), Number(c.v)] })),
        null,
        2
      )
    );
  };

  const handleTestCalibration = async () => {
    if (!selectedJobId) return;
    setIsTesting(true);
    setTestResult(null);
    try {
      let pairs: any[] = [];
      if (isJsonMode) {
        pairs = JSON.parse(corrsInput);
      } else {
        pairs = corrsList.map((c) => ({
          landmark_id: c.landmark_id,
          image_point: [Number(c.u), Number(c.v)],
        }));
      }
      const res = await apiClient.estimateCalibration(selectedJobId, pairs);
      setTestResult(res);
    } catch (err: any) {
      setTestResult({
        success: false,
        message: err?.response?.data?.detail || err?.message || 'Calibration estimation test failed.',
      });
    } finally {
      setIsTesting(false);
    }
  };

  const handleSaveCalibration = async () => {
    try {
      let pairs: any[] = [];
      if (isJsonMode) {
        pairs = JSON.parse(corrsInput);
      } else {
        pairs = corrsList.map((c) => ({
          landmark_id: c.landmark_id,
          image_point: [Number(c.u), Number(c.v)],
        }));
      }
      await saveCalibMutation.mutateAsync({
        jobId: selectedJobId,
        payload: { correspondences: pairs, pitch_length: 105.0, pitch_width: 68.0 },
      });
      refetchCalib();
      setIsCalibModalOpen(false);
    } catch (err: any) {
      alert(`Calibration save failed: ${err?.message || 'Check correspondence coordinates.'}`);
    }
  };

  const players = pitchSnapshot?.players || [];
  const filteredPlayers = players.filter((p) => {
    if (teamFilter === 'all') return true;
    if (teamFilter === 'referee') return p.team === 'referee' || p.role === 'referee';
    return p.team === teamFilter || p.team === `team_${teamFilter.toLowerCase().replace(' ', '_')}`;
  });

  const activeSelectedPlayer = selectedPlayer
    ? filteredPlayers.find((p) => p.track_id === selectedPlayer.track_id) || selectedPlayer
    : null;

  return (
    <div className="space-y-6">
      {/* Workspace Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2">
              <Map className="w-5 h-5 text-emerald-400 shrink-0" /> Interactive 2D Tactical Pitch
            </h1>
            <span
              className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                calibData?.is_calibrated
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                  : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
              }`}
            >
              {calibData?.is_calibrated ? 'Calibrated Metric Pitch (FIFA 105m × 68m)' : 'Uncalibrated Normalized Projection'}
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Bird's-eye tactical radar projection mapping video tracking coordinates to standard 105m × 68m FIFA pitch
          </p>
        </div>

        {/* Job selector & Calibration Button */}
        <div className="flex flex-wrap items-center gap-2 sm:gap-3 w-full md:w-auto">
          <select
            value={selectedJobId}
            onChange={(e) => {
              setSelectedJobId(e.target.value);
              setActiveJobId(e.target.value);
              setSearchParams({ jobId: e.target.value });
            }}
            disabled={completedJobs.length === 0}
            className="w-full sm:w-auto min-w-0 bg-[#181d2c] border border-[#2a344d] rounded-lg px-3 py-2 sm:py-1.5 text-xs text-slate-200 font-mono focus:outline-none focus:border-emerald-500 cursor-pointer"
          >
            {completedJobs.length === 0 ? (
              <option value="">No completed jobs available</option>
            ) : (
              completedJobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.id.slice(0, 8)} • {new Date(j.created_at).toLocaleTimeString()}
                </option>
              ))
            )}
          </select>

          <button
            onClick={() => setIsCalibModalOpen(true)}
            className="w-full sm:w-auto justify-center px-3 py-2 sm:py-1.5 rounded-lg bg-[#181d2c] hover:bg-[#20273a] border border-[#28324a] text-xs font-semibold text-slate-200 flex items-center gap-1.5 cursor-pointer transition-colors"
          >
            <Compass className="w-3.5 h-3.5 text-emerald-400" />
            Calibrate Pitch
          </button>
        </div>
      </div>

      {/* Main Pitch Workspace Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: 2D Tactical Pitch Canvas (8 cols) */}
        <div className="lg:col-span-8 space-y-4">
          <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-5 shadow-2xl relative overflow-hidden">
            {/* Top Toolbar */}
            <div className="flex items-center justify-between pb-3 mb-3 border-b border-[#1b2234] text-xs">
              <div className="flex items-center gap-2">
                <span className="text-slate-400 font-semibold uppercase text-[10px]">Filter Team:</span>
                {(['all', 'Team A', 'Team B', 'referee'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => setTeamFilter(t)}
                    className={`px-2.5 py-1 rounded text-[11px] font-semibold transition-all cursor-pointer ${
                      teamFilter === t
                        ? 'bg-emerald-500 text-slate-950 shadow-sm'
                        : 'bg-[#181e2e] text-slate-400 hover:text-white'
                    }`}
                  >
                    {t === 'all' ? 'All Units' : t === 'referee' ? 'Referees' : t}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-3 text-slate-400">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={showCentroids}
                    onChange={(e) => setShowCentroids(e.target.checked)}
                    className="accent-emerald-500 rounded"
                  />
                  <span className="text-[11px]">Centroids</span>
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={showTrajectories}
                    onChange={(e) => setShowTrajectories(e.target.checked)}
                    className="accent-emerald-500 rounded"
                  />
                  <span className="text-[11px]">Trails</span>
                </label>
              </div>
            </div>

            {/* SVG Tactical Pitch Board */}
            <div className="w-full aspect-[1050/680] bg-[#0d1414] rounded-xl relative border-2 border-emerald-500/40 p-2 shadow-inner">
              <svg viewBox="0 0 1050 680" className="w-full h-full select-none">
                {/* Grass Striping Background */}
                <defs>
                  <pattern id="pitch-stripes" width="105" height="680" patternUnits="userSpaceOnUse">
                    <rect width="52.5" height="680" fill="#0c1715" />
                    <rect x="52.5" width="52.5" height="680" fill="#0e1a17" />
                  </pattern>
                </defs>
                <rect width="1050" height="680" fill="url(#pitch-stripes)" />

                {/* Pitch Lines (FIFA Specifications) */}
                <g stroke="rgba(255, 255, 255, 0.4)" strokeWidth="2.5" fill="none">
                  {/* Outer Touchlines */}
                  <rect x="15" y="15" width="1020" height="650" />

                  {/* Halfway Line */}
                  <line x1="525" y1="15" x2="525" y2="665" />

                  {/* Center Circle (Radius 91.5px = 9.15m) */}
                  <circle cx="525" cy="340" r="91.5" />
                  <circle cx="525" cy="340" r="3.5" fill="rgba(255,255,255,0.8)" />

                  {/* Left Penalty Area (165px length, 403px width) */}
                  <rect x="15" y="138" width="165" height="404" />
                  {/* Left 6-Yard Box */}
                  <rect x="15" y="248" width="55" height="184" />
                  {/* Left Penalty Spot (110px) */}
                  <circle cx="125" cy="340" r="3" fill="rgba(255,255,255,0.8)" />
                  {/* Left Penalty Arc */}
                  <path d="M 180, 275 A 91.5 91.5 0 0 1 180, 405" />

                  {/* Right Penalty Area */}
                  <rect x="870" y="138" width="165" height="404" />
                  {/* Right 6-Yard Box */}
                  <rect x="980" y="248" width="55" height="184" />
                  {/* Right Penalty Spot */}
                  <circle cx="925" cy="340" r="3" fill="rgba(255,255,255,0.8)" />
                  {/* Right Penalty Arc */}
                  <path d="M 870, 275 A 91.5 91.5 0 0 0 870, 405" />

                  {/* Corner Arcs (Radius 10px = 1m) */}
                  <path d="M 15,25 A 10 10 0 0 0 25,15" />
                  <path d="M 15,655 A 10 10 0 0 1 25,665" />
                  <path d="M 1035,25 A 10 10 0 0 1 1025,15" />
                  <path d="M 1035,655 A 10 10 0 0 0 1025,665" />
                </g>

                {/* Team Centroids */}
                {showCentroids && pitchSnapshot?.centroids && (
                  <>
                    {pitchSnapshot.centroids.team_a && (
                      <g
                        transform={`translate(${scaleX(pitchSnapshot.centroids.team_a[0])}, ${scaleY(
                          pitchSnapshot.centroids.team_a[1]
                        )})`}
                      >
                        <circle r="14" fill="rgba(6, 182, 212, 0.2)" stroke="#06b6d4" strokeDasharray="3 3" />
                        <line x1="-8" y1="0" x2="8" y2="0" stroke="#06b6d4" strokeWidth="2" />
                        <line x1="0" y1="-8" x2="0" y2="8" stroke="#06b6d4" strokeWidth="2" />
                        <text y="-18" textAnchor="middle" fill="#06b6d4" fontSize="10" fontWeight="bold">
                          Team A Centroid
                        </text>
                      </g>
                    )}
                    {pitchSnapshot.centroids.team_b && (
                      <g
                        transform={`translate(${scaleX(pitchSnapshot.centroids.team_b[0])}, ${scaleY(
                          pitchSnapshot.centroids.team_b[1]
                        )})`}
                      >
                        <circle r="14" fill="rgba(244, 63, 94, 0.2)" stroke="#f43f5e" strokeDasharray="3 3" />
                        <line x1="-8" y1="0" x2="8" y2="0" stroke="#f43f5e" strokeWidth="2" />
                        <line x1="0" y1="-8" x2="0" y2="8" stroke="#f43f5e" strokeWidth="2" />
                        <text y="-18" textAnchor="middle" fill="#f43f5e" fontSize="10" fontWeight="bold">
                          Team B Centroid
                        </text>
                      </g>
                    )}
                  </>
                )}

                {/* Live Player & Referee Markers */}
                {filteredPlayers.map((player) => {
                  const cx = scaleX(player.pitch_x);
                  const cy = scaleY(player.pitch_y);
                  const isTeamA = player.team === 'Team A' || player.team === 'team_a';
                  const isTeamB = player.team === 'Team B' || player.team === 'team_b';
                  const isRef = player.team === 'Referee' || player.team === 'referee' || player.role === 'referee';
                  const isGK = player.role === 'goalkeeper' || player.team === 'goalkeeper';
                  const isSelected = selectedPlayer?.track_id === player.track_id;

                  const fillColor = isRef
                    ? '#eab308'  // Distinct Yellow/Amber for Referee
                    : isGK
                    ? '#a855f7'  // Distinct Purple for Goalkeeper
                    : isTeamA
                    ? '#06b6d4'  // Electric Blue for Team A
                    : isTeamB
                    ? '#f43f5e'  // Crimson Red for Team B
                    : '#94a3b8'; // Slate Grey for Unknown

                  const strokeColor = isSelected ? '#22c55e' : '#ffffff';
                  const label = String(player.display_id || player.track_id);

                  return (
                    <g
                      key={player.track_id}
                      transform={`translate(${cx}, ${cy})`}
                      className="cursor-pointer select-none"
                      style={{ transition: 'none' }}
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedPlayer(player);
                      }}
                    >
                      {/* Selection Highlight Ring - Fixed decorative halo without shifting origin */}
                      {isSelected && (
                        <circle
                          r="16"
                          fill="none"
                          stroke="#22c55e"
                          strokeWidth="2"
                          strokeDasharray="4 3"
                          className="pointer-events-none"
                          shapeRendering="geometricPrecision"
                        />
                      )}

                      {/* Main Player Pin - Fixed 2px strokeWidth to avoid subpixel boundary jumps */}
                      <circle
                        r={11}
                        fill={fillColor}
                        stroke={strokeColor}
                        strokeWidth="2"
                        shapeRendering="geometricPrecision"
                      />
                      <text
                        y="3.5"
                        textAnchor="middle"
                        fill="#0b0d13"
                        fontSize={label.length > 2 ? '7.5' : '9'}
                        fontWeight="900"
                        fontFamily="monospace"
                        className="pointer-events-none select-none"
                      >
                        {label}
                      </text>
                    </g>
                  );
                })}

                {/* Ball Marker */}
                {pitchSnapshot?.ball && (
                  <g
                    transform={`translate(${scaleX(pitchSnapshot.ball.x)}, ${scaleY(pitchSnapshot.ball.y)})`}
                    className="pointer-events-none"
                  >
                    <circle r="12" fill="rgba(234, 179, 8, 0.3)" className="animate-pulse" />
                    <circle r="6" fill="#eab308" stroke="#ffffff" strokeWidth="1.5" />
                  </g>
                )}
              </svg>

              {/* Watermark badge */}
              <div className="absolute bottom-4 left-4 bg-black/70 backdrop-blur px-2.5 py-1 rounded text-[10px] font-mono text-slate-300 border border-white/10 flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                FIFA 105M × 68M RADAR
              </div>
            </div>

            {/* Playback Controls Scrubber */}
            <div className="mt-4 pt-3 border-t border-[#1b2234] flex items-center justify-between gap-4">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setIsPlaying(!isPlaying)}
                  className="p-2 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold transition-all cursor-pointer"
                >
                  {isPlaying ? <Pause className="w-4 h-4 fill-current" /> : <Play className="w-4 h-4 fill-current" />}
                </button>
                <button
                  onClick={() => {
                    setIsPlaying(false);
                    setCurrentTime(0.0);
                  }}
                  className="p-2 rounded-lg bg-[#181e2e] hover:bg-[#222a3f] text-slate-300 transition-colors cursor-pointer"
                  title="Reset to 0s"
                >
                  <RotateCcw className="w-4 h-4" />
                </button>
                <span className="font-mono text-xs text-white font-bold pl-1">
                  {currentTime.toFixed(1)}s / {maxDuration.toFixed(1)}s
                </span>
              </div>

              {/* Timeline Slider */}
              <input
                type="range"
                min="0"
                max={maxDuration}
                step="0.1"
                value={currentTime}
                onChange={(e) => {
                  setIsPlaying(false);
                  setCurrentTime(parseFloat(e.target.value));
                }}
                className="w-full accent-emerald-500 bg-[#1b2133] h-1.5 rounded cursor-pointer"
              />
            </div>
          </div>
        </div>

        {/* Right Column: Player Inspector & Calibration Status (4 cols) */}
        <div className="lg:col-span-4 space-y-4">
          {/* Selected Player Inspector Card */}
          <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-5 shadow-lg">
            <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3 flex items-center gap-2">
              <Target className="w-4 h-4 text-emerald-400" /> Player Telemetry Inspector
            </h3>

            {activeSelectedPlayer ? (
              <div className="space-y-3">
                <div className="flex items-center justify-between p-3 rounded-xl bg-[#181d2c] border border-[#262f44]">
                  <div>
                    <span className="font-mono text-lg font-bold text-white">
                      #{activeSelectedPlayer.display_id || activeSelectedPlayer.track_id}
                    </span>
                    <span className="text-[10px] text-slate-400 font-mono ml-2">
                      (Track #{activeSelectedPlayer.track_id})
                    </span>
                    <p className="text-xs text-slate-400 capitalize">{activeSelectedPlayer.role}</p>
                  </div>
                  <span
                    className={`px-2.5 py-1 rounded text-xs font-semibold ${
                      activeSelectedPlayer.team === 'referee' || activeSelectedPlayer.role === 'referee'
                        ? 'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                        : activeSelectedPlayer.role === 'goalkeeper'
                        ? 'bg-purple-500/10 text-purple-400 border border-purple-500/30'
                        : activeSelectedPlayer.team === 'Team A' || activeSelectedPlayer.team === 'team_a'
                        ? 'bg-cyan-500/10 text-cyan-400 border border-cyan-500/30'
                        : activeSelectedPlayer.team === 'Team B' || activeSelectedPlayer.team === 'team_b'
                        ? 'bg-rose-500/10 text-rose-400 border border-rose-500/30'
                        : 'bg-slate-700/20 text-slate-300 border border-slate-600/30'
                    }`}
                  >
                    {activeSelectedPlayer.team === 'referee' || activeSelectedPlayer.role === 'referee'
                      ? 'Referee'
                      : activeSelectedPlayer.team}
                  </span>
                </div>

                {/* Coordinates & Kinematics */}
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#262f44]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">
                      {calibData?.is_calibrated ? 'Pitch X' : 'Frame X'}
                    </span>
                    <p className="font-mono text-sm font-bold text-white mt-0.5">
                      {activeSelectedPlayer.pitch_x != null
                        ? (calibData?.is_calibrated
                            ? `${activeSelectedPlayer.pitch_x.toFixed(1)}m`
                            : `${Math.round(activeSelectedPlayer.pitch_x)} px`)
                        : '--'}
                    </p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#262f44]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">
                      {calibData?.is_calibrated ? 'Pitch Y' : 'Frame Y'}
                    </span>
                    <p className="font-mono text-sm font-bold text-white mt-0.5">
                      {activeSelectedPlayer.pitch_y != null
                        ? (calibData?.is_calibrated
                            ? `${activeSelectedPlayer.pitch_y.toFixed(1)}m`
                            : `${Math.round(activeSelectedPlayer.pitch_y)} px`)
                        : '--'}
                    </p>
                  </div>

                  <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#262f44]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Instant Speed</span>
                    <p className="font-mono text-sm font-bold text-cyan-400 mt-0.5">
                      {activeSelectedPlayer.speed_instant != null
                        ? `${activeSelectedPlayer.speed_instant.toFixed(1)} ${activeSelectedPlayer.speed_unit || 'km/h'}`
                        : '0.0 km/h'}
                    </p>
                  </div>
                  <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#262f44]">
                    <span className="text-[10px] text-slate-400 uppercase font-semibold">Distance Traveled</span>
                    <p className="font-mono text-sm font-bold text-emerald-400 mt-0.5">
                      {activeSelectedPlayer.distance_cumulative != null
                        ? `${activeSelectedPlayer.distance_cumulative.toFixed(1)} ${activeSelectedPlayer.distance_unit || 'm'}`
                        : '0.0 m'}
                    </p>
                  </div>
                </div>

                <div className="p-2.5 rounded-lg bg-[#181d2c] border border-[#262f44] text-xs">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Detection Confidence</span>
                  <p className="font-mono text-sm font-bold text-emerald-400 mt-0.5">
                    {(activeSelectedPlayer.confidence * 100).toFixed(1)}%
                  </p>
                </div>

                <button
                  onClick={() => navigate(`/players?jobId=${selectedJobId}&playerId=${activeSelectedPlayer.track_id}`)}
                  className="w-full py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs flex items-center justify-center gap-1.5 shadow-md shadow-emerald-500/20 cursor-pointer transition-all"
                >
                  View Full Player Profile
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            ) : (
              <div className="p-6 rounded-xl bg-[#161a27] text-center border border-[#22293b]">
                <Users className="w-6 h-6 text-slate-500 mx-auto mb-2" />
                <p className="text-xs font-semibold text-slate-300">No Player Selected</p>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Click on any player pin on the pitch to inspect coordinates and metrics.
                </p>
              </div>
            )}
          </div>

          {/* Calibration Quality Status Card */}
          <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-5 shadow-lg">
            <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-3 flex items-center gap-2">
              <Compass className="w-4 h-4 text-emerald-400" /> Planar Calibration Telemetry
            </h3>

            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between items-center p-2 rounded-lg bg-[#181d2c]">
                <span className="text-slate-400">Homography Status:</span>
                <span className="font-mono font-bold text-white capitalize">{calibData?.status || 'uncalibrated'}</span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-lg bg-[#181d2c]">
                <span className="text-slate-400">Reprojection Error:</span>
                <span className="font-mono font-bold text-emerald-400">
                  {calibData?.reprojection_error != null ? `${calibData.reprojection_error.toFixed(2)} m` : '--'}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-lg bg-[#181d2c]">
                <span className="text-slate-400">Quality Score:</span>
                <span className="font-mono font-bold text-cyan-400">
                  {calibData?.quality_score != null ? `${(calibData.quality_score * 100).toFixed(0)}%` : '--'}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-lg bg-[#181d2c]">
                <span className="text-slate-400">Pitch Model:</span>
                <span className="font-mono text-slate-200">105.0m × 68.0m</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Interactive Manual Calibration Modal */}
      {isCalibModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-[#121622] border border-[#23293b] rounded-2xl p-6 max-w-2xl w-full shadow-2xl space-y-4 max-h-[90vh] flex flex-col">
            {/* Header */}
            <div className="flex items-center justify-between pb-3 border-b border-[#21283c]">
              <div className="flex items-center gap-2">
                <Compass className="w-5 h-5 text-emerald-400" />
                <div>
                  <h3 className="text-sm font-bold text-white">Planar Pitch Homography Calibration</h3>
                  <p className="text-[11px] text-slate-400">
                    Map video pixel coordinates to real-world metric pitch positions (105m × 68m).
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsJsonMode(!isJsonMode)}
                  className="px-2.5 py-1 rounded bg-[#181e2e] border border-[#263146] text-[11px] font-mono text-slate-300 hover:text-white"
                >
                  {isJsonMode ? 'Switch to Table UI' : 'Switch to Raw JSON'}
                </button>
                <button
                  onClick={() => setIsCalibModalOpen(false)}
                  className="text-slate-400 hover:text-white p-1"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>

            <div className="overflow-y-auto flex-1 space-y-4 pr-1">
              {/* Preset Selector Banner */}
              <div className="p-3 bg-[#161b2b] rounded-xl border border-[#222a3d] flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Camera className="w-4 h-4 text-cyan-400 shrink-0" />
                  <div>
                    <span className="text-xs font-semibold text-slate-200">1-Click Broadcast Camera Preset:</span>
                    <p className="text-[10px] text-slate-400">Instantly populate standard broadcast correspondences.</p>
                  </div>
                </div>
                <div className="flex items-center gap-2 w-full sm:w-auto">
                  <button
                    type="button"
                    onClick={() => handleSelectPreset('broadcast_1080p')}
                    className="px-2.5 py-1 text-[11px] font-mono bg-[#1c2236] hover:bg-[#252e49] text-cyan-300 border border-cyan-500/30 rounded-lg transition-colors cursor-pointer"
                  >
                    1080p Midfield
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSelectPreset('broadcast_720p')}
                    className="px-2.5 py-1 text-[11px] font-mono bg-[#1c2236] hover:bg-[#252e49] text-cyan-300 border border-cyan-500/30 rounded-lg transition-colors cursor-pointer"
                  >
                    720p Midfield
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSelectPreset('attacking_half_1080p')}
                    className="px-2.5 py-1 text-[11px] font-mono bg-[#1c2236] hover:bg-[#252e49] text-cyan-300 border border-cyan-500/30 rounded-lg transition-colors cursor-pointer"
                  >
                    Attacking Half
                  </button>
                </div>
              </div>

              {/* Mode: Table Editor */}
              {!isJsonMode ? (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                      Landmark Correspondence Pairs ({corrsList.length})
                    </span>
                    <button
                      type="button"
                      onClick={handleAddCorrespondence}
                      className="px-2.5 py-1 bg-[#1a2236] hover:bg-[#232e48] border border-[#2d3a54] text-emerald-400 text-xs rounded-lg flex items-center gap-1 cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5" /> Add Point
                    </button>
                  </div>

                  <div className="border border-[#22293b] rounded-xl overflow-x-auto bg-[#0e111a]">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-[#141824] text-[10px] text-slate-400 uppercase font-mono border-b border-[#22293b]">
                        <tr>
                          <th className="p-2.5">Pitch Landmark</th>
                          <th className="p-2.5 w-24">Pixel U (X)</th>
                          <th className="p-2.5 w-24">Pixel V (Y)</th>
                          <th className="p-2.5 w-12 text-center">Action</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#1b2234]">
                        {corrsList.map((c, idx) => (
                          <tr key={idx} className="hover:bg-[#131724]">
                            <td className="p-2">
                              <select
                                value={c.landmark_id}
                                onChange={(e) => handleUpdateCorrespondence(idx, 'landmark_id', e.target.value)}
                                className="w-full bg-[#181d2c] border border-[#263148] rounded px-2 py-1 text-slate-200 text-xs focus:outline-none focus:border-cyan-500"
                              >
                                {calibData?.reference_landmarks ? (
                                  Object.entries(calibData.reference_landmarks).map(([k, lm]) => (
                                    <option key={k} value={k}>
                                      {lm.name} ({lm.x}m, {lm.y}m)
                                    </option>
                                  ))
                                ) : (
                                  <>
                                    <option value="corner_top_left">Top-Left Corner (0m, 0m)</option>
                                    <option value="corner_bottom_left">Bottom-Left Corner (0m, 68m)</option>
                                    <option value="halfway_top">Halfway Line Top (52.5m, 0m)</option>
                                    <option value="center_spot">Center Spot (52.5m, 34m)</option>
                                    <option value="halfway_bottom">Halfway Line Bottom (52.5m, 68m)</option>
                                    <option value="corner_top_right">Top-Right Corner (105m, 0m)</option>
                                    <option value="corner_bottom_right">Bottom-Right Corner (105m, 68m)</option>
                                    <option value="penalty_area_top_left">Left Penalty Box Top (16.5m, 13.8m)</option>
                                    <option value="penalty_area_bottom_left">Left Penalty Box Bottom (16.5m, 54.2m)</option>
                                    <option value="penalty_area_top_right">Right Penalty Box Top (88.5m, 13.8m)</option>
                                    <option value="penalty_area_bottom_right">Right Penalty Box Bottom (88.5m, 54.2m)</option>
                                  </>
                                )}
                              </select>
                            </td>
                            <td className="p-2">
                              <input
                                type="number"
                                value={c.u}
                                onChange={(e) => handleUpdateCorrespondence(idx, 'u', Number(e.target.value))}
                                className="w-full bg-[#181d2c] border border-[#263148] rounded px-2 py-1 text-slate-200 font-mono text-xs focus:outline-none focus:border-cyan-500"
                              />
                            </td>
                            <td className="p-2">
                              <input
                                type="number"
                                value={c.v}
                                onChange={(e) => handleUpdateCorrespondence(idx, 'v', Number(e.target.value))}
                                className="w-full bg-[#181d2c] border border-[#263148] rounded px-2 py-1 text-slate-200 font-mono text-xs focus:outline-none focus:border-cyan-500"
                              />
                            </td>
                            <td className="p-2 text-center">
                              <button
                                type="button"
                                onClick={() => handleRemoveCorrespondence(idx)}
                                className="text-rose-400 hover:text-rose-300 p-1 transition-colors"
                                title="Remove point"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                /* Mode: JSON Editor */
                <div>
                  <label className="block text-[11px] font-semibold text-slate-300 uppercase mb-1">
                    Correspondence Pairs (JSON):
                  </label>
                  <textarea
                    rows={10}
                    value={corrsInput}
                    onChange={(e) => setCorrsInput(e.target.value)}
                    className="w-full bg-[#10131e] border border-[#242d40] rounded-lg p-2.5 text-xs text-slate-200 font-mono focus:outline-none focus:border-emerald-500"
                  />
                </div>
              )}

              {/* Test Estimation Result Feedback */}
              {testResult && (
                <div
                  className={`p-3 rounded-xl border text-xs font-mono flex items-start gap-2.5 ${
                    testResult.is_valid || testResult.success
                      ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                      : 'bg-rose-500/10 border-rose-500/30 text-rose-300'
                  }`}
                >
                  {testResult.is_valid || testResult.success ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  )}
                  <div className="space-y-0.5">
                    <p className="font-bold">
                      {testResult.is_valid || testResult.success
                        ? 'Homography Matrix Validated'
                        : 'Calibration Test Failed'}
                    </p>
                    <p className="text-[11px] opacity-90">{testResult.message}</p>
                    {testResult.reprojection_error != null && (
                      <p className="text-[10px] text-slate-300">
                        Reprojection Error (RMSE): {testResult.reprojection_error}m | Quality:{' '}
                        {((testResult.quality_score || 0) * 100).toFixed(1)}%
                      </p>
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Footer Actions */}
            <div className="flex items-center justify-between pt-3 border-t border-[#21283c]">
              <button
                type="button"
                onClick={handleTestCalibration}
                disabled={isTesting}
                className="px-3.5 py-1.5 rounded-lg bg-[#182032] hover:bg-[#202b44] text-xs font-semibold text-cyan-300 border border-cyan-500/30 flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                <Target className="w-3.5 h-3.5" />
                {isTesting ? 'Validating Matrix...' : 'Test Calibration Preview'}
              </button>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsCalibModalOpen(false)}
                  className="px-3.5 py-1.5 rounded-lg bg-[#181d2c] text-xs font-semibold text-slate-300 hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleSaveCalibration}
                  disabled={saveCalibMutation.isPending}
                  className="px-4 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs flex items-center gap-1.5 shadow-md shadow-emerald-500/20 cursor-pointer disabled:opacity-50"
                >
                  <Save className="w-3.5 h-3.5" />
                  {saveCalibMutation.isPending ? 'Saving Calibration...' : 'Save & Calibrate'}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
