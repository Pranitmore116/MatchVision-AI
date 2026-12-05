import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  FileText,
  Download,
  Printer,
  CheckCircle,
  Share2,
  Sparkles,
  Users,
  Compass,
  CircleDot,
  Shield,
  Activity,
  AlertTriangle,
} from 'lucide-react';
import {
  useJobs,
  useAnalysisSummary,
  useTeamsAnalytics,
  usePlayersAnalytics,
  useFormations,
  usePossession,
  useTacticalInsights,
} from '../hooks/useApi';
import { useAnalysisSession } from '../context/AnalysisContext';
import { apiClient } from '../api/client';

export const Reports: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { activeJobId, setActiveJobId } = useAnalysisSession();
  const initialJobId = searchParams.get('jobId') || activeJobId || '';

  const { data: jobsData } = useJobs();
  const completedJobs = jobsData?.jobs.filter((j) => j.status === 'completed') || [];

  const [selectedJobId, setSelectedJobId] = useState<string>(initialJobId);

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

  const { data: summaryData } = useAnalysisSummary(selectedJobId);
  const { data: teamsData } = useTeamsAnalytics(selectedJobId);
  const { data: playersData } = usePlayersAnalytics(selectedJobId);
  const { data: formationsData } = useFormations(selectedJobId);
  const { data: possessionData } = usePossession(selectedJobId);
  const { data: insightsData } = useTacticalInsights(selectedJobId);

  const metadata = summaryData?.metadata;
  const players = playersData?.players || {};
  const teamA = teamsData?.teams?.team_a;
  const teamB = teamsData?.teams?.team_b;

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536] print:hidden">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2">
              <FileText className="w-5 h-5 text-emerald-400 shrink-0" /> Tactical Match Dossier & Technical Report
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              Publication Dossier
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Automated technical post-match report synthesizing tracking volume, spatial compactness, possession flow, and model metrics
          </p>
        </div>

        {/* Job selector & Print Actions */}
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
            onClick={handlePrint}
            className="w-full sm:w-auto justify-center px-3.5 py-2 sm:py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs flex items-center gap-1.5 shadow-md shadow-emerald-500/20 cursor-pointer transition-all"
          >
            <Printer className="w-3.5 h-3.5" />
            Print / Save PDF
          </button>
        </div>
      </div>

      {/* Export Toolbar */}
      {selectedJobId && (
        <div className="bg-[#121520] border border-[#20273a] rounded-xl p-3 flex flex-wrap items-center justify-between gap-3 text-xs print:hidden">
          <span className="font-semibold text-slate-400 uppercase text-[10px]">Download Data Splits:</span>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={apiClient.getExportPlayersCsvUrl(selectedJobId)}
              download={`players_${selectedJobId.slice(0, 8)}.csv`}
              className="px-2.5 py-1 rounded bg-[#181d2c] hover:bg-[#22293c] text-slate-300 font-mono flex items-center gap-1 transition-colors"
            >
              <Download className="w-3 h-3 text-emerald-400" /> Players CSV
            </a>
            <a
              href={apiClient.getExportTeamsCsvUrl(selectedJobId)}
              download={`teams_${selectedJobId.slice(0, 8)}.csv`}
              className="px-2.5 py-1 rounded bg-[#181d2c] hover:bg-[#22293c] text-slate-300 font-mono flex items-center gap-1 transition-colors"
            >
              <Download className="w-3 h-3 text-cyan-400" /> Teams CSV
            </a>
            <a
              href={apiClient.getExportPossessionCsvUrl(selectedJobId)}
              download={`possession_${selectedJobId.slice(0, 8)}.csv`}
              className="px-2.5 py-1 rounded bg-[#181d2c] hover:bg-[#22293c] text-slate-300 font-mono flex items-center gap-1 transition-colors"
            >
              <Download className="w-3 h-3 text-amber-400" /> Possession CSV
            </a>
            <a
              href={apiClient.getExportSummaryJsonUrl(selectedJobId)}
              download={`analytics_${selectedJobId.slice(0, 8)}.json`}
              className="px-2.5 py-1 rounded bg-[#181d2c] hover:bg-[#22293c] text-slate-300 font-mono flex items-center gap-1 transition-colors"
            >
              <Download className="w-3 h-3 text-rose-400" /> Complete JSON
            </a>
          </div>
        </div>
      )}

      {/* Structured Multi-Section Post-Match Dossier (Printable) */}
      {selectedJobId && (
        <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-8 shadow-2xl space-y-8 text-slate-200">
          {/* Dossier Title Header */}
          <div className="border-b border-[#21283c] pb-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className="w-3 h-3 rounded bg-emerald-400" />
                <h2 className="text-2xl font-bold tracking-tight text-white font-mono">
                  MATCHVISION AI TECHNICAL DOSSIER
                </h2>
              </div>
              <p className="text-xs text-slate-400 font-mono">
                Analysis Reference ID: {selectedJobId} • Generated:{' '}
                {new Date().toLocaleDateString()} {new Date().toLocaleTimeString()}
              </p>
            </div>
            <div className="text-right font-mono text-xs text-slate-400">
              <span className="px-3 py-1 rounded bg-slate-800 text-emerald-400 font-bold border border-emerald-500/20">
                TECHNICAL MATCH ANALYSIS REPORT
              </span>
            </div>
          </div>

          {/* Section 1: Match Analysis Overview */}
          <div className="space-y-3">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-2 text-emerald-400">
              <span>01.</span> Match Footage & Ingestion Specification
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Video Footage</span>
                <p className="font-mono font-bold text-white mt-1 truncate">
                  {metadata?.video_filename || 'Uploaded Footage'}
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Resolution & FPS</span>
                <p className="font-mono font-bold text-white mt-1">
                  {metadata?.video_width}×{metadata?.video_height} @ {metadata?.video_fps || 25} FPS
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Duration Analyzed</span>
                <p className="font-mono font-bold text-white mt-1">
                  {metadata?.video_duration_seconds?.toFixed(1) || '--'} seconds
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Frames Processed</span>
                <p className="font-mono font-bold text-white mt-1">
                  {metadata?.processed_frames || 0} / {metadata?.total_video_frames || 0}
                </p>
              </div>
            </div>
          </div>

          {/* Section 2: Computer Vision & Identity Architecture */}
          <div className="space-y-3">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-2 text-emerald-400">
              <span>02.</span> Computer Vision, Tracking & Re-Identification Performance
            </h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Deep Learning Model</span>
                <p className="font-mono font-bold text-emerald-400 mt-1">
                  {metadata?.model_name || 'yolov8n.pt'} ({metadata?.device_used || 'CPU'})
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Layer A (ByteTrack Tracks)</span>
                <p className="font-mono font-bold text-amber-400 mt-1">
                  {metadata?.unique_tracks ?? Object.keys(players).length} IDs
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Short-term frame associations</p>
              </div>
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Layer B (Persistent Re-ID)</span>
                <p className="font-mono font-bold text-emerald-400 mt-1">
                  {metadata?.estimated_unique_players || metadata?.reid_summary?.estimated_unique_players || '--'} Players
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Match participant consolidation</p>
              </div>
              <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                <span className="text-[10px] text-slate-400 uppercase">Spatial Calibration</span>
                <p className="font-mono font-bold text-cyan-400 mt-1">
                  {metadata?.is_calibrated ? 'Planar Homography (Calibrated)' : 'Not Calibrated'}
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">
                  {metadata?.is_calibrated ? 'Metric FIFA (105m × 68m)' : 'Image plane coordinates only'}
                </p>
              </div>
            </div>
          </div>

          {/* Section 3: Player Analytics Table */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-2 text-emerald-400">
                <span>03.</span> Tracked Player Physical & Movement Roster
              </h3>
              <span className="text-[10px] font-mono text-slate-400">
                {metadata?.is_calibrated
                  ? 'Physical Units: Metres (m) & km/h'
                  : 'Pitch Calibration Unavailable — Physical Values Labeled "Not calibrated"'}
              </span>
            </div>
            <div className="overflow-x-auto rounded-xl border border-[#22293b]">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-[#181d2c] text-slate-400 uppercase font-semibold text-[10px]">
                  <tr>
                    <th className="py-2.5 px-3">Track ID</th>
                    <th className="py-2.5 px-3">Team</th>
                    <th className="py-2.5 px-3">Reliability</th>
                    <th className="py-2.5 px-3">Total Distance</th>
                    <th className="py-2.5 px-3">Avg Speed</th>
                    <th className="py-2.5 px-3">Peak Speed</th>
                    <th className="py-2.5 px-3">Continuity</th>
                    <th className="py-2.5 px-3">High Intensity %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#20273a]">
                  {Object.values(players).map((p) => {
                    const isCalib = Boolean(p.is_calibrated && metadata?.is_calibrated);
                    const isReliable = p.is_reliable !== false && p.duration_seconds >= 1.0;
                    return (
                      <tr key={p.track_id} className="hover:bg-[#1a2030]">
                        <td className="py-2.5 px-3 font-mono font-bold text-white">
                          #{p.track_id}
                          {p.persistent_id && (
                            <span className="ml-1 text-[10px] text-emerald-400">({p.persistent_id})</span>
                          )}
                        </td>
                        <td className="py-2.5 px-3 font-mono">{p.team}</td>
                        <td className="py-2.5 px-3 font-mono">
                          {isReliable ? (
                            <span className="text-emerald-400">Qualified</span>
                          ) : (
                            <span className="text-amber-400">⚠️ Brief ({p.duration_seconds}s)</span>
                          )}
                        </td>
                        <td className="py-2.5 px-3 font-mono font-bold text-white">
                          {isCalib
                            ? p.distance_display || `${p.distance_m ?? p.distance_traveled} m`
                            : 'Not calibrated'}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-cyan-400">
                          {isCalib && p.average_speed_kmh != null
                            ? `${p.average_speed_kmh} km/h`
                            : 'Not calibrated'}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-emerald-400">
                          {isCalib && p.max_speed_kmh != null
                            ? `${p.max_speed_kmh} km/h`
                            : 'Not calibrated'}
                        </td>
                        <td className="py-2.5 px-3 font-mono">{(p.continuity * 100).toFixed(0)}%</td>
                        <td className="py-2.5 px-3 font-mono text-amber-400">
                          {p.movement_intensity?.high_intensity != null
                            ? `${p.movement_intensity.high_intensity}%`
                            : '--'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {!metadata?.is_calibrated && (
              <p className="text-[10px] text-slate-500 italic">
                * Note: In accordance with MatchVision AI Physical Measurement Standards, physical speed (km/h) and distance (m) require verified planar homography calibration. Image plane pixel diagnostics are segregated to prevent misleading physical claims.
              </p>
            )}
          </div>

          {/* Section 4: Team Spatial & Tactical Summary */}
          <div className="space-y-3">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-2 text-emerald-400">
              <span>04.</span> Team Tactical Spatial Dynamics
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div className="p-4 rounded-xl bg-[#161a27] border border-[#22293b] space-y-2">
                <span className="font-bold text-cyan-400 font-mono text-sm">Team A Metrics</span>
                <p>Tactical Width: <strong>{teamA?.average_width ?? '--'}</strong></p>
                <p>Tactical Depth: <strong>{teamA?.average_depth ?? '--'}</strong></p>
                <p>Mean Compactness: <strong>{teamA?.average_compactness ?? '--'}</strong></p>
                <p>Estimated Formation: <strong>{formationsData?.team_a?.estimated_formation || 'Pending'}</strong></p>
              </div>

              <div className="p-4 rounded-xl bg-[#161a27] border border-[#22293b] space-y-2">
                <span className="font-bold text-rose-400 font-mono text-sm">Team B Metrics</span>
                <p>Tactical Width: <strong>{teamB?.average_width ?? '--'}</strong></p>
                <p>Tactical Depth: <strong>{teamB?.average_depth ?? '--'}</strong></p>
                <p>Mean Compactness: <strong>{teamB?.average_compactness ?? '--'}</strong></p>
                <p>Estimated Formation: <strong>{formationsData?.team_b?.estimated_formation || 'Pending'}</strong></p>
              </div>
            </div>
          </div>

          {/* Section 5: Ball & Possession */}
          <div className="space-y-3">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-2 text-emerald-400">
              <span>05.</span> Visual Ball Possession Summary
            </h3>
            <div className="p-4 rounded-xl bg-[#161a27] border border-[#22293b] text-xs space-y-2">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center font-mono">
                <div>Team A: <strong className="text-cyan-400">{possessionData?.percentages?.team_a}%</strong></div>
                <div>Team B: <strong className="text-rose-400">{possessionData?.percentages?.team_b}%</strong></div>
                <div>Contested: <strong className="text-amber-400">{possessionData?.percentages?.contested}%</strong></div>
                <div>Loose/Out: <strong className="text-slate-400">{possessionData?.percentages?.loose_or_unavailable}%</strong></div>
              </div>
              <p className="text-[10px] text-slate-400 italic text-center pt-1">
                {possessionData?.disclaimer}
              </p>
            </div>
          </div>

          {/* Section 6: Tactical Insights Feed */}
          {insightsData?.insights && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-white uppercase tracking-wider font-mono flex items-center gap-2 text-emerald-400">
                <span>06.</span> Key Algorithmic Observations
              </h3>
              <div className="space-y-2 text-xs">
                {insightsData.insights.map((ins) => (
                  <div key={ins.id} className="p-3 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <span className="font-bold text-white">{ins.title}: </span>
                    <span className="text-slate-300">{ins.observation}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Section 7: Methodological Limitations */}
          <div className="space-y-2 border-t border-[#21283c] pt-4 text-xs text-slate-400">
            <h3 className="text-xs font-bold text-slate-300 uppercase tracking-wider font-mono flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400" /> Methodological Disclaimers & Known Limitations
            </h3>
            <ul className="list-disc pl-5 space-y-1 text-[11px] leading-relaxed">
              <li>Visual possession was derived from proximity distance to the ball; boot contact cannot be verified without high-framerate multi-view sensor feeds.</li>
              <li>Calculated distances assume planar ground-contact homography. Camera pan and tilt without active pan-tilt-zoom compensation can introduce edge displacement drift.</li>
              <li>Formation clustering requires visible outfield player clusters; partial camera crops may misclassify overall team formation.</li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
};
