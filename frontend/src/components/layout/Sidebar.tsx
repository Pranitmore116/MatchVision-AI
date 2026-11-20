import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { useAnalysisSession } from '../../context/AnalysisContext';
import {
  LayoutDashboard,
  Crosshair,
  Film,
  Map,
  User,
  Users,
  Flame,
  BarChart3,
  FlaskConical,
  FileText,
  Settings,
  ChevronLeft,
  ChevronRight,
  Activity,
  Menu,
  X,
} from 'lucide-react';
import { NavItem } from '../../types';

export const NAV_ITEMS: NavItem[] = [
  {
    name: 'Match Analysis',
    path: '/analysis',
    iconName: 'Crosshair',
    description: 'Video ingestion & pipeline jobs',
    implemented: true,
  },
  {
    name: 'Video Studio',
    path: '/studio',
    iconName: 'Film',
    description: 'Computer vision playback & overlays',
    implemented: true,
  },
  {
    name: 'Tactical Pitch',
    path: '/tactical',
    iconName: 'Map',
    description: '2D Homography & spatial radar',
    implemented: true,
  },
  {
    name: 'Player Analytics',
    path: '/players',
    iconName: 'User',
    description: 'Trajectory & speed metrics',
    implemented: true,
  },
  {
    name: 'Team Analytics',
    path: '/teams',
    iconName: 'Users',
    description: 'Formations & possession modeling',
    implemented: true,
  },
  {
    name: 'Heatmaps',
    path: '/heatmaps',
    iconName: 'Flame',
    description: 'Pitch density & spatial coverage',
    implemented: true,
  },
  {
    name: 'CV Evaluation',
    path: '/evaluation',
    iconName: 'BarChart3',
    description: 'mAP, MOTA, precision & recall benchmarks',
    implemented: true,
  },
  {
    name: 'Experiments',
    path: '/experiments',
    iconName: 'FlaskConical',
    description: 'Model checkpoints & hyperparameter runs',
    implemented: true,
  },
  {
    name: 'Reports',
    path: '/reports',
    iconName: 'FileText',
    description: 'Tactical dossier & PDF export',
    implemented: true,
  },
  {
    name: 'Settings',
    path: '/settings',
    iconName: 'Settings',
    description: 'Storage & hardware configuration',
    implemented: true,
  },
];

const ICONS: Record<string, React.ElementType> = {
  LayoutDashboard,
  Crosshair,
  Film,
  Map,
  User,
  Users,
  Flame,
  BarChart3,
  FlaskConical,
  FileText,
  Settings,
};

interface SidebarProps {
  isCollapsed: boolean;
  setIsCollapsed: (val: boolean) => void;
  mobileOpen: boolean;
  setMobileOpen: (val: boolean) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  isCollapsed,
  setIsCollapsed,
  mobileOpen,
  setMobileOpen,
}) => {
  const { activeJobId } = useAnalysisSession();
  return (
    <>
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/80 backdrop-blur-sm lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={`fixed top-0 bottom-0 left-0 z-50 flex flex-col bg-[#0f121d] border-r border-[#202638] transition-all duration-300 ease-in-out ${
          isCollapsed ? 'w-20' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        {/* Brand Header */}
        <div className="h-16 flex items-center justify-between px-4 border-b border-[#202638] shrink-0">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-400 to-emerald-600 flex items-center justify-center text-slate-950 font-black shadow-lg shadow-emerald-500/20 shrink-0">
              <Activity className="w-6 h-6 stroke-[2.5]" />
            </div>
            {!isCollapsed && (
              <div className="min-w-0 animate-in fade-in duration-200">
                <h1 className="text-sm font-bold tracking-tight text-white flex items-center gap-1.5">
                  MatchVision <span className="text-emerald-400 font-mono text-xs px-1.5 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20">AI</span>
                </h1>
                <p className="text-[10px] text-slate-400 uppercase tracking-wider font-mono">Soccer Analytics</p>
              </div>
            )}
          </div>

          <button
            onClick={() => setIsCollapsed(!isCollapsed)}
            className="hidden lg:flex p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-[#1a1f30] transition-colors"
            title={isCollapsed ? 'Expand Sidebar' : 'Collapse Sidebar'}
          >
            {isCollapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>

          <button
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-[#1a1f30]"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation list */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = ICONS[item.iconName] || LayoutDashboard;
            const targetPath =
              activeJobId && item.path !== '/settings' ? `${item.path}?jobId=${activeJobId}` : item.path;

            return (
              <NavLink
                key={item.path}
                to={targetPath}
                onClick={() => setMobileOpen(false)}
                title={isCollapsed ? `${item.name} ${item.badge ? `(${item.badge})` : ''}` : undefined}
                className={({ isActive }) =>
                  `group relative flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-medium transition-all duration-150 ${
                    isActive
                      ? 'bg-emerald-500/10 text-emerald-400 font-semibold border border-emerald-500/20 shadow-sm'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-[#171c2b]'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={`w-5 h-5 shrink-0 transition-colors ${
                        isActive ? 'text-emerald-400' : 'text-slate-400 group-hover:text-slate-200'
                      }`}
                    />

                    {!isCollapsed && (
                      <div className="flex-1 flex items-center justify-between min-w-0 animate-in fade-in duration-200">
                        <span className="truncate">{item.name}</span>
                        {item.badge && (
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-[#20273c] text-slate-400 border border-[#2b354f]">
                            {item.badge}
                          </span>
                        )}
                      </div>
                    )}

                    {/* Active Route Indicator bar */}
                    {isActive && (
                      <span className="absolute left-0 inset-y-1.5 w-1 rounded-r-full bg-emerald-500" />
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </div>

        {/* Footer info */}
        {!isCollapsed ? (
          <div className="p-3.5 m-3 rounded-xl bg-[#141825] border border-[#222a3d] shrink-0">
            <div className="flex items-center gap-2 mb-1.5">
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
              <p className="text-xs font-semibold text-slate-200">Phase 1: Foundation</p>
            </div>
            <p className="text-[11px] text-slate-400 leading-tight">
              CV pipeline & homography engine active in Phase 2 & 3.
            </p>
          </div>
        ) : (
          <div className="p-3 flex justify-center shrink-0">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" title="Phase 1 Active" />
          </div>
        )}
      </aside>
    </>
  );
};
