import React from 'react';
import { useLocation, Link } from 'react-router-dom';
import { Menu, Activity, ShieldCheck, HardDrive, Wifi, Settings, HelpCircle } from 'lucide-react';
import { useSystemStatus } from '../../hooks/useApi';

interface TopBarProps {
  onMenuClick: () => void;
}

const ROUTE_NAMES: Record<string, { title: string; category: string }> = {
  '/': { title: 'Match Analysis Workspace', category: 'Ingestion & Jobs' },
  '/analysis': { title: 'Match Analysis Workspace', category: 'Ingestion & Jobs' },
  '/studio': { title: 'Video Studio', category: 'Computer Vision' },
  '/tactical': { title: 'Tactical Pitch Radar', category: 'Spatial Tracking' },
  '/players': { title: 'Player Analytics', category: 'Performance Intelligence' },
  '/teams': { title: 'Team Analytics', category: 'Formation & Tactics' },
  '/heatmaps': { title: 'Pitch Heatmaps', category: 'Spatial Density' },
  '/evaluation': { title: 'CV Evaluation Benchmark', category: 'Model QA' },
  '/experiments': { title: 'Model Experiments', category: 'Deep Learning' },
  '/reports': { title: 'Tactical Reports', category: 'Dossier Export' },
  '/settings': { title: 'System & Engine Settings', category: 'Configuration' },
};

export const TopBar: React.FC<TopBarProps> = ({ onMenuClick }) => {
  const location = useLocation();
  const currentRoute = ROUTE_NAMES[location.pathname] || {
    title: 'MatchVision AI',
    category: 'System',
  };

  const { data: systemStatus, isError } = useSystemStatus();
  const isOnline = !isError && systemStatus?.backend_status === 'online';

  return (
    <header className="h-16 px-6 bg-[#0c0f18]/80 backdrop-blur-md border-b border-[#1f2536] flex items-center justify-between sticky top-0 z-30">
      <div className="flex items-center gap-4 min-w-0">
        <button
          onClick={onMenuClick}
          className="lg:hidden p-2 rounded-lg text-slate-400 hover:text-white hover:bg-[#1a1f30] transition-colors"
        >
          <Menu className="w-5 h-5" />
        </button>

        <div className="flex flex-col">
          <div className="flex items-center gap-2 text-[11px] text-slate-500 font-mono">
            <span>MatchVision</span>
            <span>/</span>
            <span className="text-emerald-400/90">{currentRoute.category}</span>
          </div>
          <h2 className="text-base font-bold text-white tracking-tight leading-none mt-0.5 truncate">
            {currentRoute.title}
          </h2>
        </div>
      </div>

      <div className="flex items-center gap-4">
        {/* Backend connectivity indicator */}
        <div className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#141825] border border-[#22293b] text-xs font-mono">
          <span
            className={`w-2 h-2 rounded-full ${
              isOnline ? 'bg-emerald-400 shadow-sm shadow-emerald-400/50' : 'bg-rose-500'
            }`}
          />
          <span className="text-slate-300">{isOnline ? 'Engine: Online' : 'Engine: Disconnected'}</span>
        </div>

        {/* Storage status */}
        {systemStatus && (
          <div className="hidden md:flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#141825] border border-[#22293b] text-xs font-mono text-slate-400">
            <HardDrive className="w-3.5 h-3.5 text-cyan-400" />
            <span>{(systemStatus.storage_used_bytes / (1024 * 1024)).toFixed(1)} MB Stored</span>
          </div>
        )}

        <Link
          to="/settings"
          className="p-2 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-[#1a1f30] transition-colors"
          title="Settings"
        >
          <Settings className="w-4 h-4" />
        </Link>
      </div>
    </header>
  );
};
