import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Users,
  Shield,
  Layers,
  CircleDot,
  Compass,
  ArrowRightLeft,
  Sparkles,
  Info,
  Download,
  AlertCircle,
  Activity,
  CheckCircle2,
} from 'lucide-react';
import {
  useJobs,
  useTeamsAnalytics,
  useFormations,
  usePossession,
  useTacticalInsights,
} from '../hooks/useApi';
import { useAnalysisSession } from '../context/AnalysisContext';
import { apiClient } from '../api/client';
import { LoadingState } from '../components/shared/LoadingState';

export const TeamAnalytics: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { activeJobId, setActiveJobId } = useAnalysisSession();
  const initialJobId = searchParams.get('jobId') || activeJobId || '';

  const { data: jobsData, isLoading: isLoadingJobs } = useJobs();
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

  const { data: teamsData, isLoading: isLoadingTeams } = useTeamsAnalytics(selectedJobId);
  const { data: formationsData } = useFormations(selectedJobId);
  const { data: possessionData } = usePossession(selectedJobId);
  const { data: insightsData } = useTacticalInsights(selectedJobId);

  const teamA = teamsData?.teams?.team_a;
  const teamB = teamsData?.teams?.team_b;
  const comparison = teamsData?.comparison;
  const distUnit = teamsData?.is_calibrated ? 'm' : 'px';
  const areaUnit = teamsData?.is_calibrated ? 'm²' : 'px²';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2">
              <Users className="w-5 h-5 text-emerald-400 shrink-0" /> Team Analytics & Tactical Intelligence
            </h1>
            <span
              className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                teamsData?.is_calibrated
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                  : 'bg-amber-500/10 text-amber-400 border-amber-500/20'
              }`}
            >
              {teamsData?.is_calibrated ? 'Calibrated (Meters & m²)' : 'Pixel Space (px & px²)'}
            </span>
          </div>
          <p className="text-xs text-slate-400">
            Collective team centroids, tactical width & depth, spatial compactness, formation shapes, and visual possession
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
              href={apiClient.getExportTeamsCsvUrl(selectedJobId)}
              download={`teams_${selectedJobId.slice(0, 8)}.csv`}
              className="w-full sm:w-auto justify-center px-3 py-2 sm:py-1.5 rounded-lg bg-[#181d2c] hover:bg-[#20273a] border border-[#28324a] text-xs font-semibold text-slate-200 flex items-center gap-1.5 cursor-pointer transition-colors"
            >
              <Download className="w-3.5 h-3.5 text-emerald-400" />
              Export CSV
            </a>
          )}
        </div>
      </div>

      {/* Main Team Analytics Content */}
      {selectedJobId && (
        <div className="space-y-6">
          {/* Top Row: Team A vs Team B Comparative Cards (2 Cols) */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* Team A Card (Cyan) */}
            <div className="bg-[#121520] border border-cyan-500/30 rounded-2xl p-6 shadow-xl relative overflow-hidden">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-2.5">
                  <div className="w-3.5 h-3.5 rounded-full bg-cyan-400 shadow-md shadow-cyan-500/40" />
                  <div>
                    <h2 className="text-lg font-bold text-white">Team A</h2>
                    {teamA?.player_observations_count != null && (
                      <p className="text-[10px] text-slate-400 font-mono">
                        {teamA.player_observations_count} player detections across match
                      </p>
                    )}
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs font-mono text-cyan-400 bg-cyan-500/10 px-2.5 py-0.5 rounded border border-cyan-500/20 inline-block">
                    {teamA?.active_team_frames ?? teamA?.frames_tracked ?? 0} Active Frames
                  </span>
                  {teamA?.team_presence_percentage != null && (
                    <p className="text-[10px] text-slate-400 font-mono mt-0.5">
                      {teamA.team_presence_percentage}% match presence
                    </p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs mb-4">
                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Tactical Width</span>
                  <p className="font-mono text-base font-bold text-white mt-0.5">
                    {teamA?.average_width ?? '--'} {distUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Lateral player spread</p>
                </div>

                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Tactical Depth</span>
                  <p className="font-mono text-base font-bold text-white mt-0.5">
                    {teamA?.average_depth ?? '--'} {distUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Defensive to forward span</p>
                </div>

                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Compactness</span>
                  <p className="font-mono text-base font-bold text-cyan-400 mt-0.5">
                    {teamA?.average_compactness ?? '--'} {distUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Mean pairwise distance</p>
                </div>

                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Block Area (Convex Hull)</span>
                  <p className="font-mono text-base font-bold text-cyan-400 mt-0.5">
                    {teamA?.average_hull_area ?? '--'} {areaUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Perimeter area envelope</p>
                </div>
              </div>

              {/* Territory Distribution */}
              <div>
                <h4 className="text-[11px] font-semibold text-slate-300 uppercase mb-2">
                  Pitch Thirds Territory Occupation:
                </h4>
                <div className="flex gap-2 text-center text-xs font-mono">
                  <div className="flex-1 p-2 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <p className="text-[10px] text-slate-400">Defensive</p>
                    <p className="font-bold text-white mt-0.5">
                      {teamA?.zone_occupation?.defensive_third ?? 0}%
                    </p>
                  </div>
                  <div className="flex-1 p-2 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <p className="text-[10px] text-slate-400">Middle</p>
                    <p className="font-bold text-white mt-0.5">
                      {teamA?.zone_occupation?.middle_third ?? 0}%
                    </p>
                  </div>
                  <div className="flex-1 p-2 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <p className="text-[10px] text-slate-400">Attacking</p>
                    <p className="font-bold text-white mt-0.5">
                      {teamA?.zone_occupation?.attacking_third ?? 0}%
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Team B Card (Rose) */}
            <div className="bg-[#121520] border border-rose-500/30 rounded-2xl p-6 shadow-xl relative overflow-hidden">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-2.5">
                  <div className="w-3.5 h-3.5 rounded-full bg-rose-400 shadow-md shadow-rose-500/40" />
                  <div>
                    <h2 className="text-lg font-bold text-white">Team B</h2>
                    {teamB?.player_observations_count != null && (
                      <p className="text-[10px] text-slate-400 font-mono">
                        {teamB.player_observations_count} player detections across match
                      </p>
                    )}
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs font-mono text-rose-400 bg-rose-500/10 px-2.5 py-0.5 rounded border border-rose-500/20 inline-block">
                    {teamB?.active_team_frames ?? teamB?.frames_tracked ?? 0} Active Frames
                  </span>
                  {teamB?.team_presence_percentage != null && (
                    <p className="text-[10px] text-slate-400 font-mono mt-0.5">
                      {teamB.team_presence_percentage}% match presence
                    </p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs mb-4">
                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Tactical Width</span>
                  <p className="font-mono text-base font-bold text-white mt-0.5">
                    {teamB?.average_width ?? '--'} {distUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Lateral player spread</p>
                </div>

                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Tactical Depth</span>
                  <p className="font-mono text-base font-bold text-white mt-0.5">
                    {teamB?.average_depth ?? '--'} {distUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Defensive to forward span</p>
                </div>

                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Compactness</span>
                  <p className="font-mono text-base font-bold text-rose-400 mt-0.5">
                    {teamB?.average_compactness ?? '--'} {distUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Mean pairwise distance</p>
                </div>

                <div className="p-3 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <span className="text-[10px] text-slate-400 uppercase font-semibold">Block Area (Convex Hull)</span>
                  <p className="font-mono text-base font-bold text-rose-400 mt-0.5">
                    {teamB?.average_hull_area ?? '--'} {areaUnit}
                  </p>
                  <p className="text-[10px] text-slate-400 mt-0.5">Perimeter area envelope</p>
                </div>
              </div>

              {/* Territory Distribution */}
              <div>
                <h4 className="text-[11px] font-semibold text-slate-300 uppercase mb-2">
                  Pitch Thirds Territory Occupation:
                </h4>
                <div className="flex gap-2 text-center text-xs font-mono">
                  <div className="flex-1 p-2 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <p className="text-[10px] text-slate-400">Defensive</p>
                    <p className="font-bold text-white mt-0.5">
                      {teamB?.zone_occupation?.defensive_third ?? 0}%
                    </p>
                  </div>
                  <div className="flex-1 p-2 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <p className="text-[10px] text-slate-400">Middle</p>
                    <p className="font-bold text-white mt-0.5">
                      {teamB?.zone_occupation?.middle_third ?? 0}%
                    </p>
                  </div>
                  <div className="flex-1 p-2 rounded-lg bg-[#161a27] border border-[#22293b]">
                    <p className="text-[10px] text-slate-400">Attacking</p>
                    <p className="font-bold text-white mt-0.5">
                      {teamB?.zone_occupation?.attacking_third ?? 0}%
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Formations & Possession Strip */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Formations Card (6 cols) */}
            <div className="lg:col-span-6 bg-[#121520] border border-[#20273a] rounded-2xl p-6 shadow-xl">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-4">
                <Shield className="w-4 h-4 text-emerald-400" /> Estimated Tactical Formations
              </h3>

              <div className="space-y-4">
                {/* Team A Formation */}
                <div className="p-3.5 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-xs text-cyan-300">Team A</span>
                    <span className="font-mono text-sm font-bold text-white">
                      {formationsData?.team_a?.estimated_formation || 'Shape Under Evaluation'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
                    {formationsData?.team_a?.message || 'Analyzing outfield line distribution...'}
                  </p>
                </div>

                {/* Team B Formation */}
                <div className="p-3.5 rounded-xl bg-[#161a27] border border-[#22293b]">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-xs text-rose-300">Team B</span>
                    <span className="font-mono text-sm font-bold text-white">
                      {formationsData?.team_b?.estimated_formation || 'Shape Under Evaluation'}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
                    {formationsData?.team_b?.message || 'Analyzing outfield line distribution...'}
                  </p>
                </div>
              </div>
            </div>

            {/* Visual Possession Card (6 cols) */}
            <div className="lg:col-span-6 bg-[#121520] border border-[#20273a] rounded-2xl p-6 shadow-xl">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <h3 className="text-sm font-semibold text-white flex items-center gap-2">
                    <CircleDot className="w-4 h-4 text-amber-400" /> Visual Ball Possession Control
                  </h3>
                  <p className="text-[10px] text-slate-400 mt-0.5">
                    Proximity modeling with temporal hysteresis smoothing
                  </p>
                </div>
                <span className="text-[10px] font-mono text-slate-400">
                  {possessionData?.transition_count ?? 0} Turnovers
                </span>
              </div>

              {/* Segmented Possession Bar */}
              {possessionData?.percentages && (
                <div className="space-y-3">
                  <div className="w-full bg-[#181e2e] h-4 rounded-full overflow-hidden flex">
                    <div
                      className="bg-cyan-500 transition-all duration-300"
                      style={{ width: `${possessionData.percentages.team_a}%` }}
                      title={`Team A: ${possessionData.percentages.team_a}%`}
                    />
                    <div
                      className="bg-rose-500 transition-all duration-300"
                      style={{ width: `${possessionData.percentages.team_b}%` }}
                      title={`Team B: ${possessionData.percentages.team_b}%`}
                    />
                    <div
                      className="bg-amber-500 transition-all duration-300"
                      style={{ width: `${possessionData.percentages.contested}%` }}
                      title={`Contested: ${possessionData.percentages.contested}%`}
                    />
                    <div
                      className="bg-slate-700 transition-all duration-300"
                      style={{ width: `${possessionData.percentages.loose_or_unavailable}%` }}
                      title={`Loose / Unavailable: ${possessionData.percentages.loose_or_unavailable}%`}
                    />
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-xs">
                    <div className="p-2 rounded-lg bg-[#161a27]">
                      <span className="text-[10px] text-cyan-400 font-semibold">Team A</span>
                      <p className="font-mono font-bold text-white">{possessionData.percentages.team_a}%</p>
                    </div>
                    <div className="p-2 rounded-lg bg-[#161a27]">
                      <span className="text-[10px] text-rose-400 font-semibold">Team B</span>
                      <p className="font-mono font-bold text-white">{possessionData.percentages.team_b}%</p>
                    </div>
                    <div className="p-2 rounded-lg bg-[#161a27]">
                      <span className="text-[10px] text-amber-400 font-semibold">Contested</span>
                      <p className="font-mono font-bold text-white">{possessionData.percentages.contested}%</p>
                    </div>
                    <div className="p-2 rounded-lg bg-[#161a27]">
                      <span className="text-[10px] text-slate-400 font-semibold">Loose</span>
                      <p className="font-mono font-bold text-white">{possessionData.percentages.loose_or_unavailable}%</p>
                    </div>
                  </div>

                  <p className="text-[10px] text-slate-400 italic text-center pt-1">
                    {possessionData.disclaimer}
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Tactical Insights Feed */}
          {insightsData?.insights && insightsData.insights.length > 0 && (
            <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-6 shadow-xl">
              <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-4">
                <Sparkles className="w-4 h-4 text-emerald-400" /> Evidence-Based Tactical Observations
              </h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {insightsData.insights.map((insight) => (
                  <div
                    key={insight.id}
                    className="p-4 rounded-xl bg-[#161a27] border border-[#22293b] space-y-2 text-xs"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-slate-200">{insight.title}</span>
                      <span
                        className={`text-[10px] font-mono px-2 py-0.5 rounded capitalize ${
                          insight.reliability === 'high'
                            ? 'bg-emerald-500/10 text-emerald-400'
                            : 'bg-slate-800 text-slate-400'
                        }`}
                      >
                        {insight.reliability} reliability
                      </span>
                    </div>

                    <p className="text-slate-300 leading-snug">{insight.observation}</p>

                    <div className="pt-2 border-t border-[#20273a] text-[10px] text-slate-400 space-y-1">
                      <p>
                        <strong className="text-slate-300">Explanation:</strong> {insight.explanation}
                      </p>
                      <p>
                        <strong className="text-slate-400">Limitation:</strong> {insight.limitations}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
