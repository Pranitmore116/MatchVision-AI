import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Flame,
  Layers,
  Eye,
  Sliders,
  Users,
  CircleDot,
  User,
  Sparkles,
  Download,
} from 'lucide-react';
import { useJobs, usePlayersAnalytics } from '../hooks/useApi';
import { apiClient } from '../api/client';
import { useAnalysisSession } from '../context/AnalysisContext';
import { HeatmapDataResponse } from '../types';
import { LoadingState } from '../components/shared/LoadingState';

export const Heatmaps: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const { activeJobId, setActiveJobId } = useAnalysisSession();
  const initialJobId = searchParams.get('jobId') || activeJobId || '';

  const { data: jobsData } = useJobs();
  const completedJobs = jobsData?.jobs.filter((j) => j.status === 'completed') || [];

  const [selectedJobId, setSelectedJobId] = useState<string>(initialJobId);
  const [targetType, setTargetType] = useState<'team' | 'player' | 'ball'>('team');
  const [selectedTeam, setSelectedTeam] = useState<string>('Team A');
  const [selectedPlayerId, setSelectedPlayerId] = useState<number>(1);
  const [sigma, setSigma] = useState<number>(2.5);
  const [opacity, setOpacity] = useState<number>(0.75);

  const [heatmapData, setHeatmapData] = useState<HeatmapDataResponse | null>(null);
  const [isLoadingHeatmap, setIsLoadingHeatmap] = useState<boolean>(false);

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

  const { data: playersData } = usePlayersAnalytics(selectedJobId);
  const playerIds = Object.keys(playersData?.players || {}).map((id) => parseInt(id, 10));

  // Fetch heatmap on parameter change
  useEffect(() => {
    if (!selectedJobId) return;

    let isMounted = true;
    setIsLoadingHeatmap(true);

    const fetchMap = async () => {
      try {
        let res: HeatmapDataResponse;
        if (targetType === 'team') {
          res = await apiClient.getTeamHeatmap(selectedJobId, selectedTeam, sigma);
        } else if (targetType === 'player') {
          res = await apiClient.getPlayerHeatmap(selectedJobId, selectedPlayerId, sigma);
        } else {
          res = await apiClient.getBallHeatmap(selectedJobId, sigma);
        }
        if (isMounted) {
          setHeatmapData(res);
        }
      } catch (err) {
        console.error(err);
      } finally {
        if (isMounted) setIsLoadingHeatmap(false);
      }
    };

    fetchMap();
    return () => {
      isMounted = false;
    };
  }, [selectedJobId, targetType, selectedTeam, selectedPlayerId, sigma]);

  // Color helper for density value (0.0 to 1.0)
  const getDensityColor = (val: number, op: number) => {
    if (val < 0.05) return 'transparent';
    if (val < 0.25) {
      return `rgba(6, 182, 212, ${(val * 2.5 * op).toFixed(2)})`; // Cyan
    } else if (val < 0.55) {
      return `rgba(34, 197, 94, ${(val * 1.5 * op).toFixed(2)})`; // Green
    } else if (val < 0.8) {
      return `rgba(234, 179, 8, ${(val * 1.2 * op).toFixed(2)})`; // Yellow
    } else {
      return `rgba(239, 68, 68, ${(val * op).toFixed(2)})`; // Red hot
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2">
              <Flame className="w-5 h-5 text-emerald-400 shrink-0" /> Pitch Heatmaps & Spatial Density
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              2D Gaussian Kernel
            </span>
          </div>
          <p className="text-xs text-slate-400">
            2D Gaussian kernel density estimation (KDE) depicting tactical positioning clusters and pitch territory control
          </p>
        </div>

        {/* Job selector */}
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
        </div>
      </div>

      {/* Main Heatmap Controls & Canvas */}
      {selectedJobId && (
        <div className="space-y-6">
          {/* Controls Bar */}
          <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
            {/* Target Selectors */}
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-xs font-semibold text-slate-400 uppercase">Target:</span>
              <div className="flex items-center bg-[#181e2e] p-1 rounded-lg border border-[#263047]">
                <button
                  onClick={() => setTargetType('team')}
                  className={`px-3 py-1 rounded text-xs font-semibold transition-all cursor-pointer ${
                    targetType === 'team'
                      ? 'bg-emerald-500 text-slate-950 shadow-sm'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Team
                </button>
                <button
                  onClick={() => setTargetType('player')}
                  className={`px-3 py-1 rounded text-xs font-semibold transition-all cursor-pointer ${
                    targetType === 'player'
                      ? 'bg-emerald-500 text-slate-950 shadow-sm'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Player
                </button>
                <button
                  onClick={() => setTargetType('ball')}
                  className={`px-3 py-1 rounded text-xs font-semibold transition-all cursor-pointer ${
                    targetType === 'ball'
                      ? 'bg-emerald-500 text-slate-950 shadow-sm'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Ball
                </button>
              </div>

              {targetType === 'team' && (
                <select
                  value={selectedTeam}
                  onChange={(e) => setSelectedTeam(e.target.value)}
                  className="bg-[#181e2e] border border-[#28324a] rounded-lg px-3 py-1 text-xs text-white font-mono"
                >
                  <option value="Team A">Team A</option>
                  <option value="Team B">Team B</option>
                </select>
              )}

              {targetType === 'player' && (
                <select
                  value={selectedPlayerId}
                  onChange={(e) => setSelectedPlayerId(parseInt(e.target.value, 10))}
                  className="bg-[#181e2e] border border-[#28324a] rounded-lg px-3 py-1 text-xs text-white font-mono"
                >
                  {playerIds.map((id) => (
                    <option key={id} value={id}>
                      Track #{id}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {/* Sliders: Smoothing & Opacity */}
            <div className="flex items-center gap-5 text-xs text-slate-300">
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-slate-400">Smoothing (σ):</span>
                <input
                  type="range"
                  min="1.0"
                  max="5.0"
                  step="0.5"
                  value={sigma}
                  onChange={(e) => setSigma(parseFloat(e.target.value))}
                  className="w-20 accent-emerald-500 bg-[#1b2133] h-1.5 rounded cursor-pointer"
                />
                <span className="font-mono text-emerald-400">{sigma.toFixed(1)}</span>
              </div>

              <div className="flex items-center gap-2">
                <span className="text-[11px] text-slate-400">Opacity:</span>
                <input
                  type="range"
                  min="0.2"
                  max="1.0"
                  step="0.05"
                  value={opacity}
                  onChange={(e) => setOpacity(parseFloat(e.target.value))}
                  className="w-20 accent-emerald-500 bg-[#1b2133] h-1.5 rounded cursor-pointer"
                />
                <span className="font-mono text-cyan-400">{Math.round(opacity * 100)}%</span>
              </div>
            </div>
          </div>

          {/* SVG Tactical Pitch with Heatmap Density Layer */}
          <div className="bg-[#121520] border border-[#20273a] rounded-2xl p-5 shadow-2xl relative overflow-hidden">
            <div className="w-full aspect-[1050/680] bg-[#0c1414] rounded-xl relative border-2 border-emerald-500/40 p-2 shadow-inner">
              <svg viewBox="0 0 1050 680" className="w-full h-full select-none">
                {/* Grass Striping Background */}
                <defs>
                  <pattern id="pitch-stripes-hm" width="105" height="680" patternUnits="userSpaceOnUse">
                    <rect width="52.5" height="680" fill="#0b1312" />
                    <rect x="52.5" width="52.5" height="680" fill="#0d1715" />
                  </pattern>
                </defs>
                <rect width="1050" height="680" fill="url(#pitch-stripes-hm)" />

                {/* Heatmap Density Cells */}
                {heatmapData?.density_grid && (
                  <g>
                    {heatmapData.density_grid.map((row, rIdx) => {
                      const cellH = 680 / heatmapData.grid_height;
                      const y = rIdx * cellH;

                      return row.map((val, cIdx) => {
                        if (val < 0.04) return null;
                        const cellW = 1050 / heatmapData.grid_width;
                        const x = cIdx * cellW;

                        return (
                          <rect
                            key={`${rIdx}-${cIdx}`}
                            x={x}
                            y={y}
                            width={cellW + 1}
                            height={cellH + 1}
                            fill={getDensityColor(val, opacity)}
                          />
                        );
                      });
                    })}
                  </g>
                )}

                {/* Pitch Lines on Top (Semi-Transparent) */}
                <g stroke="rgba(255, 255, 255, 0.45)" strokeWidth="2.5" fill="none">
                  {/* Outer Touchlines */}
                  <rect x="15" y="15" width="1020" height="650" />
                  {/* Halfway Line */}
                  <line x1="525" y1="15" x2="525" y2="665" />
                  {/* Center Circle */}
                  <circle cx="525" cy="340" r="91.5" />
                  <circle cx="525" cy="340" r="3.5" fill="rgba(255,255,255,0.8)" />
                  {/* Penalty Boxes */}
                  <rect x="15" y="138" width="165" height="404" />
                  <rect x="15" y="248" width="55" height="184" />
                  <rect x="870" y="138" width="165" height="404" />
                  <rect x="980" y="248" width="55" height="184" />
                </g>
              </svg>

              {/* Watermark telemetry */}
              <div className="absolute bottom-4 left-4 bg-black/70 backdrop-blur px-2.5 py-1 rounded text-[10px] font-mono text-slate-300 border border-white/10 flex items-center gap-2">
                <span>POINTS ANALYZED: {heatmapData?.point_count || 0}</span>
                <span>•</span>
                <span>GRID: {heatmapData?.grid_width || 50}×{heatmapData?.grid_height || 32}</span>
                <span>•</span>
                <span>MAX DENSITY: {heatmapData?.max_density || 0}</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
