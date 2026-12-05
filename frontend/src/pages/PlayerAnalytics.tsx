import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  User,
  Activity,
  Gauge,
  TrendingUp,
  Download,
  Users,
  Compass,
  ArrowRightLeft,
  CheckCircle2,
  Clock,
  Sparkles,
  Info,
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  ShieldCheck,
  ShieldAlert,
} from 'lucide-react';
import {
  useJobs,
  usePlayersAnalytics,
  useSinglePlayerAnalytics,
} from '../hooks/useApi';
import { useAnalysisSession } from '../context/AnalysisContext';
import { apiClient } from '../api/client';
import { LoadingState } from '../components/shared/LoadingState';

export const PlayerAnalytics: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { activeJobId, setActiveJobId } = useAnalysisSession();
  const initialJobId = searchParams.get('jobId') || activeJobId || '';
  const initialPlayerId = searchParams.get('playerId') ? parseInt(searchParams.get('playerId')!, 10) : undefined;

  const { data: jobsData, isLoading: isLoadingJobs } = useJobs();
  const completedJobs = jobsData?.jobs.filter((j) => j.status === 'completed') || [];

  const [selectedJobId, setSelectedJobId] = useState<string>(initialJobId);
  const [selectedTrackId, setSelectedTrackId] = useState<number | undefined>(initialPlayerId);
  const [compareTrackId, setCompareTrackId] = useState<number | undefined>(undefined);
  const [isCompareMode, setIsCompareMode] = useState<boolean>(false);
  const [showDiagnostics, setShowDiagnostics] = useState<boolean>(false);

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

  // Sync selectedTrackId with URL search parameter if provided
  useEffect(() => {
    const pIdStr = searchParams.get('playerId');
    if (pIdStr) {
      const pId = parseInt(pIdStr, 10);
      if (!isNaN(pId)) {
        setSelectedTrackId(pId);
      }
    }
  }, [searchParams]);

  const { data: playersData, isLoading: isLoadingPlayers } = usePlayersAnalytics(selectedJobId);
  const players = playersData?.players || {};
  const playerIds = Object.keys(players).map((id) => parseInt(id, 10));

  // Auto-select first player if none selected or if selected player not in current job
  useEffect(() => {
    if (playerIds.length > 0) {
      if (selectedTrackId == null || !playerIds.includes(selectedTrackId)) {
        setSelectedTrackId(playerIds[0]);
      }
    }
  }, [playerIds, selectedTrackId]);

  const selectedPlayer = selectedTrackId != null ? players[selectedTrackId.toString()] : undefined;
  const comparePlayer = compareTrackId != null ? players[compareTrackId.toString()] : undefined;

  const isCalibrated = Boolean(playersData?.is_calibrated && selectedPlayer?.is_calibrated);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2">
              <User className="w-5 h-5 text-emerald-400 shrink-0" /> Player Analytics & Movement Intelligence
            </h1>
            <span
              className={`text-[10px] font-mono px-2 py-0.5 rounded border flex items-center gap-1 ${
                isCalibrated
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                  : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
              }`}
            >
              {isCalibrated ? (
                <>
                  <ShieldCheck className="w-3 h-3 text-emerald-400" />
                  Calibrated Physical Metrics (Meters & km/h)
                </>
              ) : (
                <>
                  <ShieldAlert className="w-3 h-3 text-amber-400" />
                  Uncalibrated Video (Image-Space Diagnostics Only)
                </>
              )}
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Individual player tracking displacement, speed profiles, sprint intensity breakdowns, and comparative metrics
          </p>
        </div>

        {/* Job selector & Export */}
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

          {selectedJobId && (
            <a
              href={apiClient.getExportPlayersCsvUrl(selectedJobId)}
              download={`players_${selectedJobId.slice(0, 8)}.csv`}
              className="px-3 py-1.5 rounded-lg bg-[#181d2c] hover:bg-[#20273a] border border-[#28324a] text-xs font-semibold text-slate-200 flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <Download className="w-3.5 h-3.5 text-emerald-400" />
              Export CSV
            </a>
          )}
        </div>
      </div>

      {/* Main Player Analytics View */}
      {selectedJobId && (
        <div className="space-y-6">
          {/* Player Roster Selector Bar */}
          <div className="bg-[#121520] border border-[#20273a] rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                Select Tracked Player:
              </span>
              <select
                value={selectedTrackId ?? ''}
                onChange={(e) => setSelectedTrackId(parseInt(e.target.value, 10))}
                className="bg-[#181d2c] border border-[#28324a] rounded-lg px-3 py-1.5 text-xs text-white font-mono font-bold focus:outline-none focus:border-emerald-500"
              >
                {playerIds.map((id) => {
                  const p = players[id.toString()];
                  const briefTag = p?.is_reliable === false || (p?.duration_seconds ?? 0) < 1.0 ? ' ⚠️ [Brief]' : '';
                  const distLabel = p?.is_calibrated
                    ? `${p.distance_display || p.distance_m + 'm'}`
                    : `${p?.distance_traveled ?? 0} px`;
                  const speedLabel = p?.is_calibrated && p?.average_speed_kmh != null
                    ? ` • ${p.average_speed_kmh} km/h`
                    : '';
                  return (
                    <option key={id} value={id}>
                      #{p?.display_id || id} | {p?.team || 'TEAM UNKNOWN'}{briefTag} • {distLabel}{speedLabel}
                    </option>
                  );
                })}
              </select>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={() => setIsCompareMode(!isCompareMode)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold border flex items-center gap-1.5 transition-all cursor-pointer ${
                  isCompareMode
                    ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40 shadow-sm'
                    : 'bg-[#181d2c] text-slate-400 border-[#262f44] hover:text-white'
                }`}
              >
                <ArrowRightLeft className="w-3.5 h-3.5" />
                {isCompareMode ? 'Exit Comparison' : 'Compare Two Players'}
              </button>

              {isCompareMode && (
                <select
                  value={compareTrackId ?? ''}
                  onChange={(e) => setCompareTrackId(parseInt(e.target.value, 10))}
                  className="bg-[#181d2c] border border-[#28324a] rounded-lg px-2.5 py-1 text-xs text-cyan-300 font-mono font-bold"
                >
                  <option value="">Select Second Player...</option>
                  {playerIds
                    .filter((id) => id !== selectedTrackId)
                    .map((id) => (
                      <option key={id} value={id}>
                        Track #{id} ({players[id.toString()]?.team})
                      </option>
                    ))}
                </select>
              )}
            </div>
          </div>

          {/* Primary Player Analytics Cards */}
          {selectedPlayer && (
            <div className="space-y-4">
              {/* Qualification Warning Banner for Brief / Unreliable Tracks */}
              {(selectedPlayer.is_reliable === false || selectedPlayer.duration_seconds < 1.0) && (
                <div className="p-3.5 bg-amber-500/10 border border-amber-500/30 rounded-xl flex items-start gap-3 text-xs text-amber-200">
                  <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
                  <div className="space-y-0.5">
                    <p className="font-bold text-amber-300">
                      Unqualified Track Notice — Insufficient Duration ({selectedPlayer.duration_seconds}s / {selectedPlayer.observed_frames} frames)
                    </p>
                    <p className="text-amber-200/80">
                      {selectedPlayer.reliability_warning ||
                        'This track was observed for less than 1.0 second or under 15 frames. It represents a fleeting detection fragment rather than a reliable match performance profile.'}
                    </p>
                  </div>
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                {/* Profile & KPI Cards (5 cols) */}
                <div className="lg:col-span-5 space-y-4">
                  {/* Profile Card */}
                  <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-6 shadow-xl">
                    <div className="flex items-start justify-between mb-4">
                      <div>
                        <span className="text-[11px] font-mono text-slate-400 uppercase">Track Unit</span>
                        <div className="flex items-center gap-2 mt-0.5">
                          <h2 className="text-2xl font-bold font-mono text-white">
                            #{selectedPlayer.display_id || selectedPlayer.track_id} | {selectedPlayer.team || 'TEAM UNKNOWN'}
                          </h2>
                          {selectedPlayer.persistent_id && (
                            <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 font-mono text-xs font-bold border border-emerald-500/30">
                              Layer B {selectedPlayer.persistent_id}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-400 capitalize mt-0.5">{selectedPlayer.role}</p>
                      </div>
                      <div className="flex flex-col items-end gap-1.5">
                        <span
                          className={`px-3 py-1 rounded-full text-xs font-semibold font-mono border ${
                            selectedPlayer.team === 'Team A'
                              ? 'bg-cyan-500/10 text-cyan-400 border-cyan-500/30'
                              : selectedPlayer.team === 'Team B'
                              ? 'bg-rose-500/10 text-rose-400 border-rose-500/30'
                              : 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                          }`}
                        >
                          {selectedPlayer.team}
                        </span>
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded ${
                            selectedPlayer.is_reliable !== false
                              ? 'bg-emerald-500/10 text-emerald-400'
                              : 'bg-amber-500/10 text-amber-400'
                          }`}
                        >
                          {selectedPlayer.is_reliable !== false ? 'Qualified Track' : 'Unqualified (Brief)'}
                        </span>
                      </div>
                    </div>

                    {/* Metrics 2x2 Grid */}
                    <div className="grid grid-cols-2 gap-3 text-xs mb-5">
                      <div className="p-3.5 rounded-xl bg-[#161a27] border border-[#22293b]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Total Distance</span>
                        <p className="font-mono text-lg font-bold text-white mt-1">
                          {selectedPlayer.is_calibrated
                            ? selectedPlayer.distance_display || `${selectedPlayer.distance_m ?? selectedPlayer.distance_traveled} m`
                            : 'Not calibrated'}
                        </p>
                        <p className="text-[10px] text-slate-400 mt-0.5">
                          {selectedPlayer.is_calibrated
                            ? 'Calibrated pitch displacement'
                            : 'Pitch calibration required'}
                        </p>
                      </div>

                      <div className="p-3.5 rounded-xl bg-[#161a27] border border-[#22293b]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Peak Speed</span>
                        <p className="font-mono text-lg font-bold text-emerald-400 mt-1">
                          {selectedPlayer.is_calibrated && selectedPlayer.max_speed_kmh != null
                            ? `${selectedPlayer.max_speed_kmh} km/h`
                            : 'Not calibrated'}
                        </p>
                        <p className="text-[10px] text-slate-400 mt-0.5">
                          {selectedPlayer.is_calibrated
                            ? `Sprint cap: 41.4 km/h (${selectedPlayer.max_speed_ms != null ? `${selectedPlayer.max_speed_ms} m/s` : ''})`
                            : 'Pitch calibration required'}
                        </p>
                      </div>

                      <div className="p-3.5 rounded-xl bg-[#161a27] border border-[#22293b]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Average Speed</span>
                        <p className="font-mono text-lg font-bold text-cyan-400 mt-1">
                          {selectedPlayer.is_calibrated && selectedPlayer.average_speed_kmh != null
                            ? `${selectedPlayer.average_speed_kmh} km/h`
                            : 'Not calibrated'}
                        </p>
                        <p className="text-[10px] text-slate-400 mt-0.5">
                          {selectedPlayer.is_calibrated
                            ? `Mean cadence (${selectedPlayer.average_speed_ms != null ? `${selectedPlayer.average_speed_ms} m/s` : ''})`
                            : 'Pitch calibration required'}
                        </p>
                      </div>

                      <div className="p-3.5 rounded-xl bg-[#161a27] border border-[#22293b]">
                        <span className="text-[10px] text-slate-400 uppercase font-semibold">Tracking Duration</span>
                        <p className="font-mono text-lg font-bold text-amber-400 mt-1">
                          {selectedPlayer.duration_seconds}s
                        </p>
                        <p className="text-[10px] text-slate-400 mt-0.5">
                          {selectedPlayer.observed_frames} frames ({(selectedPlayer.continuity * 100).toFixed(0)}% continuity)
                        </p>
                      </div>
                    </div>

                    {/* Movement Intensity Breakdown */}
                    <div>
                      <div className="flex items-center justify-between mb-2.5">
                        <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                          Movement Intensity Distribution
                        </h4>
                        {!selectedPlayer.is_calibrated && (
                          <span className="text-[9px] font-mono text-amber-400 bg-amber-500/10 px-1.5 py-0.5 rounded">
                            Not Calibrated
                          </span>
                        )}
                      </div>

                      {selectedPlayer.is_calibrated && selectedPlayer.movement_intensity ? (
                        <div className="space-y-2 text-xs">
                          <div>
                            <div className="flex justify-between text-slate-300 text-[11px] mb-1">
                              <span>Stationary (&lt; 2.0 m/s | &lt; 7.2 km/h)</span>
                              <span className="font-mono">{selectedPlayer.movement_intensity.stationary}%</span>
                            </div>
                            <div className="w-full bg-[#181e2e] h-2 rounded-full overflow-hidden">
                              <div
                                className="bg-slate-500 h-2 rounded-full"
                                style={{ width: `${selectedPlayer.movement_intensity.stationary}%` }}
                              />
                            </div>
                          </div>

                          <div>
                            <div className="flex justify-between text-slate-300 text-[11px] mb-1">
                              <span>Low Intensity / Jog (2.0 - 4.0 m/s | 7.2 - 14.4 km/h)</span>
                              <span className="font-mono">{selectedPlayer.movement_intensity.low_intensity}%</span>
                            </div>
                            <div className="w-full bg-[#181e2e] h-2 rounded-full overflow-hidden">
                              <div
                                className="bg-blue-400 h-2 rounded-full"
                                style={{ width: `${selectedPlayer.movement_intensity.low_intensity}%` }}
                              />
                            </div>
                          </div>

                          <div>
                            <div className="flex justify-between text-slate-300 text-[11px] mb-1">
                              <span>Moderate Running (4.0 - 5.5 m/s | 14.4 - 19.8 km/h)</span>
                              <span className="font-mono">{selectedPlayer.movement_intensity.moderate}%</span>
                            </div>
                            <div className="w-full bg-[#181e2e] h-2 rounded-full overflow-hidden">
                              <div
                                className="bg-emerald-400 h-2 rounded-full"
                                style={{ width: `${selectedPlayer.movement_intensity.moderate}%` }}
                              />
                            </div>
                          </div>

                          <div>
                            <div className="flex justify-between text-slate-300 text-[11px] mb-1">
                              <span>High Intensity / Sprint (≥ 5.5 m/s | ≥ 19.8 km/h)</span>
                              <span className="font-mono font-bold text-amber-400">
                                {selectedPlayer.movement_intensity.high_intensity}%
                              </span>
                            </div>
                            <div className="w-full bg-[#181e2e] h-2 rounded-full overflow-hidden">
                              <div
                                className="bg-amber-400 h-2 rounded-full"
                                style={{ width: `${selectedPlayer.movement_intensity.high_intensity}%` }}
                              />
                            </div>
                          </div>
                        </div>
                      ) : (
                        <div className="p-3 bg-[#141824] rounded-xl border border-[#21293c] text-center space-y-1.5 my-2">
                          <p className="text-xs font-medium text-amber-400/90">
                            Physical Intensity Unavailable
                          </p>
                          <p className="text-[11px] text-slate-400 leading-relaxed">
                            Valid pitch calibration is required to calculate physical velocity zones (m/s & km/h).
                            Pixel velocities are never mapped to physical sprint categories.
                          </p>
                          <p className="text-[10px] text-slate-500 font-mono">
                            Inspect diagnostic image-space telemetry below for pixel displacement.
                          </p>
                        </div>
                      )}
                    </div>

                    {/* Segregated Diagnostic Image-Space Section Toggle */}
                    <div className="mt-5 pt-4 border-t border-[#1f2536]">
                      <button
                        onClick={() => setShowDiagnostics(!showDiagnostics)}
                        className="w-full flex items-center justify-between text-xs text-slate-400 hover:text-slate-200 transition-colors cursor-pointer"
                      >
                        <span className="font-mono flex items-center gap-1.5">
                          <Compass className="w-3.5 h-3.5 text-cyan-400" />
                          Diagnostic Image-Space Telemetry (Pixel Space)
                        </span>
                        {showDiagnostics ? (
                          <ChevronUp className="w-4 h-4 text-slate-400" />
                        ) : (
                          <ChevronDown className="w-4 h-4 text-slate-400" />
                        )}
                      </button>

                      {showDiagnostics && (
                        <div className="mt-3 p-3 bg-[#0e121c] rounded-xl border border-[#1d2436] space-y-2 text-[11px] font-mono text-slate-300">
                          <div className="flex justify-between">
                            <span className="text-slate-500">Image Displacement:</span>
                            <span>{selectedPlayer.diagnostic_image_space?.distance_px ?? selectedPlayer.distance_traveled} px</span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-500">Image Avg Velocity:</span>
                            <span>{selectedPlayer.diagnostic_image_space?.average_speed_px_s ?? selectedPlayer.average_speed} px/s</span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-500">Image Peak Velocity:</span>
                            <span>{selectedPlayer.diagnostic_image_space?.max_speed_px_s ?? selectedPlayer.max_speed} px/s</span>
                          </div>
                          <div className="flex justify-between">
                            <span className="text-slate-500">Ground Contact Point:</span>
                            <span>[{selectedPlayer.average_position[0]}, {selectedPlayer.average_position[1]}]</span>
                          </div>

                          {selectedPlayer.diagnostic_image_space?.movement_intensity_px && (
                            <div className="pt-2 border-t border-[#1a2234] space-y-1">
                              <span className="text-[10px] text-cyan-400 font-semibold block">
                                Diagnostic Image-Space Velocity Distribution (px/s):
                              </span>
                              <div className="grid grid-cols-2 gap-1 text-[10px] text-slate-400">
                                <div>Stationary (&lt;25 px/s): <span className="text-slate-200">{selectedPlayer.diagnostic_image_space.movement_intensity_px.stationary}%</span></div>
                                <div>Low (25-70 px/s): <span className="text-slate-200">{selectedPlayer.diagnostic_image_space.movement_intensity_px.low_intensity}%</span></div>
                                <div>Moderate (70-150 px/s): <span className="text-slate-200">{selectedPlayer.diagnostic_image_space.movement_intensity_px.moderate}%</span></div>
                                <div>High (≥150 px/s): <span className="text-slate-200">{selectedPlayer.diagnostic_image_space.movement_intensity_px.high_intensity}%</span></div>
                              </div>
                            </div>
                          )}

                          <p className="text-[10px] text-slate-500 italic mt-1 pt-1 border-t border-[#181f30]">
                            Segregated diagnostic coordinates for computer vision verification only. Never blended with physical SI units.
                          </p>
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                {/* Speed Profile Chart & Comparative View (7 cols) */}
                <div className="lg:col-span-7 space-y-4">
                  {/* Speed Profile Over Time */}
                  <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-6 shadow-xl">
                    <div className="flex items-center justify-between mb-4">
                      <div>
                        <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                          <TrendingUp className="w-4 h-4 text-emerald-400" />
                          {selectedPlayer.is_calibrated
                            ? 'Velocity Profile Over Time'
                            : 'Diagnostic Image-Space Velocity Over Time'}
                        </h3>
                        {!selectedPlayer.is_calibrated && (
                          <p className="text-[10px] text-amber-400 mt-0.5">
                            Uncalibrated footage: velocity is measured in 2D image plane pixels/second.
                          </p>
                        )}
                      </div>
                      <span className="text-[11px] font-mono text-slate-400 px-2 py-0.5 rounded bg-[#161a27] border border-[#22293b]">
                        Unit: {selectedPlayer.is_calibrated ? 'km/h' : 'Image-space velocity (px/s)'}
                      </span>
                    </div>

                    {/* SVG Speed Line Chart */}
                    <div className="w-full h-56 bg-[#0e121c] rounded-xl p-3 border border-[#1b2234] relative">
                      {selectedPlayer.trajectory && selectedPlayer.trajectory.length > 1 ? (
                        <svg viewBox="0 0 500 180" className="w-full h-full">
                          {/* Grid lines */}
                          <line x1="30" y1="20" x2="490" y2="20" stroke="#1c2538" strokeDasharray="3 3" />
                          <line x1="30" y1="80" x2="490" y2="80" stroke="#1c2538" strokeDasharray="3 3" />
                          <line x1="30" y1="140" x2="490" y2="140" stroke="#1c2538" strokeDasharray="3 3" />

                          {/* Speed Area Curve */}
                          {(() => {
                            const pts = selectedPlayer.trajectory;
                            const maxVal = Math.max(
                              1.0,
                              ...pts.map((p) =>
                                selectedPlayer.is_calibrated
                                  ? (p.speed_kmh ?? (p.speed_ms ? p.speed_ms * 3.6 : 0))
                                  : (p.speed_px_s ?? p.speed)
                              )
                            );
                            const pathStr = pts
                              .map((p, i) => {
                                const x = 30 + (i / (pts.length - 1)) * 460;
                                const val = selectedPlayer.is_calibrated
                                  ? (p.speed_kmh ?? (p.speed_ms ? p.speed_ms * 3.6 : 0))
                                  : (p.speed_px_s ?? p.speed);
                                const y = 160 - (val / maxVal) * 135;
                                return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)},${y.toFixed(1)}`;
                              })
                              .join(' ');

                            const areaStr = `${pathStr} L 490,160 L 30,160 Z`;
                            const strokeColor = selectedPlayer.is_calibrated ? '#22c55e' : '#f59e0b';
                            const fillColor = selectedPlayer.is_calibrated
                              ? 'rgba(34, 197, 94, 0.15)'
                              : 'rgba(245, 158, 11, 0.15)';

                            return (
                              <>
                                <path d={areaStr} fill={fillColor} />
                                <path d={pathStr} fill="none" stroke={strokeColor} strokeWidth="2.5" />
                              </>
                            );
                          })()}
                        </svg>
                      ) : (
                        <div className="flex items-center justify-center h-full text-xs text-slate-400">
                          Insufficient trajectory samples for chart rendering.
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Side-by-Side Comparison Card (if compare mode active) */}
                  {isCompareMode && comparePlayer && (
                    <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-6 shadow-xl">
                      <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-4">
                        <ArrowRightLeft className="w-4 h-4 text-cyan-400" /> Head-to-Head Player Comparison
                      </h3>

                      <div className="overflow-x-auto">
                        <table className="w-full text-xs text-left">
                          <thead className="bg-[#181e2e] text-slate-400 uppercase text-[10px]">
                            <tr>
                              <th className="p-2.5 rounded-l-lg">Metric</th>
                              <th className="p-2.5 font-bold text-white">Track #{selectedPlayer.track_id}</th>
                              <th className="p-2.5 font-bold text-cyan-400 rounded-r-lg">
                                Track #{comparePlayer.track_id}
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-[#20273a] text-slate-300">
                            <tr>
                              <td className="p-2.5 text-slate-400">Team</td>
                              <td className="p-2.5 font-mono">{selectedPlayer.team}</td>
                              <td className="p-2.5 font-mono text-cyan-300">{comparePlayer.team}</td>
                            </tr>
                            <tr>
                              <td className="p-2.5 text-slate-400">Reliability Status</td>
                              <td className="p-2.5 font-mono">
                                {selectedPlayer.is_reliable !== false ? (
                                  <span className="text-emerald-400">Qualified</span>
                                ) : (
                                  <span className="text-amber-400">Unqualified (Brief)</span>
                                )}
                              </td>
                              <td className="p-2.5 font-mono">
                                {comparePlayer.is_reliable !== false ? (
                                  <span className="text-emerald-400">Qualified</span>
                                ) : (
                                  <span className="text-amber-400">Unqualified (Brief)</span>
                                )}
                              </td>
                            </tr>
                            <tr>
                              <td className="p-2.5 text-slate-400">Total Distance</td>
                              <td className="p-2.5 font-mono font-bold text-white">
                                {selectedPlayer.is_calibrated
                                  ? selectedPlayer.distance_display || `${selectedPlayer.distance_m ?? selectedPlayer.distance_traveled} m`
                                  : 'Not calibrated'}
                              </td>
                              <td className="p-2.5 font-mono font-bold text-cyan-300">
                                {comparePlayer.is_calibrated
                                  ? comparePlayer.distance_display || `${comparePlayer.distance_m ?? comparePlayer.distance_traveled} m`
                                  : 'Not calibrated'}
                              </td>
                            </tr>
                            <tr>
                              <td className="p-2.5 text-slate-400">Peak Speed</td>
                              <td className="p-2.5 font-mono text-emerald-400">
                                {selectedPlayer.is_calibrated && selectedPlayer.max_speed_kmh != null
                                  ? `${selectedPlayer.max_speed_kmh} km/h`
                                  : 'Not calibrated'}
                              </td>
                              <td className="p-2.5 font-mono text-emerald-400">
                                {comparePlayer.is_calibrated && comparePlayer.max_speed_kmh != null
                                  ? `${comparePlayer.max_speed_kmh} km/h`
                                  : 'Not calibrated'}
                              </td>
                            </tr>
                            <tr>
                              <td className="p-2.5 text-slate-400">Average Speed</td>
                              <td className="p-2.5 font-mono text-cyan-400">
                                {selectedPlayer.is_calibrated && selectedPlayer.average_speed_kmh != null
                                  ? `${selectedPlayer.average_speed_kmh} km/h`
                                  : 'Not calibrated'}
                              </td>
                              <td className="p-2.5 font-mono text-cyan-400">
                                {comparePlayer.is_calibrated && comparePlayer.average_speed_kmh != null
                                  ? `${comparePlayer.average_speed_kmh} km/h`
                                  : 'Not calibrated'}
                              </td>
                            </tr>
                            <tr>
                              <td className="p-2.5 text-slate-400">High-Intensity Sprint %</td>
                              <td className="p-2.5 font-mono">
                                {selectedPlayer.is_calibrated && selectedPlayer.movement_intensity
                                  ? `${selectedPlayer.movement_intensity.high_intensity}%`
                                  : 'Not calibrated'}
                              </td>
                              <td className="p-2.5 font-mono">
                                {comparePlayer.is_calibrated && comparePlayer.movement_intensity
                                  ? `${comparePlayer.movement_intensity.high_intensity}%`
                                  : 'Not calibrated'}
                              </td>
                            </tr>
                            <tr>
                              <td className="p-2.5 text-slate-400">Tracking Duration</td>
                              <td className="p-2.5 font-mono">{selectedPlayer.duration_seconds}s</td>
                              <td className="p-2.5 font-mono">{comparePlayer.duration_seconds}s</td>
                            </tr>
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
