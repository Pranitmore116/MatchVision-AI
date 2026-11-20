import React from 'react';
import { Settings, HardDrive, Server, ShieldCheck, Database, Cpu, Terminal } from 'lucide-react';
import { useSystemStatus } from '../hooks/useApi';

export const SettingsPage: React.FC = () => {
  const { data: systemStatus } = useSystemStatus();

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-2 border-b border-[#1f2536]">
        <div>
          <h1 className="text-xl font-bold text-white flex items-center gap-2">
            <Settings className="w-5 h-5 text-emerald-400" /> Platform & Engine Configuration
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Operational parameters, media storage directories, security boundaries, and runtime environments
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Application Identity Card */}
        <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Server className="w-4 h-4 text-emerald-400" /> Application Environment
          </h3>
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">System Name</span>
              <span className="font-semibold text-white">MatchVision AI</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Architecture Phase</span>
              <span className="font-mono text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20">
                Phase 1 • Foundation
              </span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Engine Core</span>
              <span className="font-mono text-slate-200">FastAPI 0.104.1 • Python 3.10</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Frontend Client</span>
              <span className="font-mono text-slate-200">React 19 • TypeScript • Vite • Tailwind</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-slate-400">Database Engine</span>
              <span className="font-mono text-slate-200">SQLite 3 (WAL Mode + Foreign Keys)</span>
            </div>
          </div>
        </div>

        {/* Storage Vault Configuration */}
        <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <HardDrive className="w-4 h-4 text-cyan-400" /> Storage Architecture & Sandboxing
          </h3>
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Storage Root</span>
              <span className="font-mono text-slate-300">backend/storage/</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Original Videos Directory</span>
              <span className="font-mono text-slate-300">storage/videos/original/</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Thumbnails Directory</span>
              <span className="font-mono text-slate-300">storage/thumbnails/</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Max Ingestion Payload</span>
              <span className="font-mono text-white">500 MB per file</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-slate-400">Current Storage Footprint</span>
              <span className="font-mono text-cyan-400 font-semibold">
                {systemStatus ? `${(systemStatus.storage_used_bytes / (1024 * 1024)).toFixed(2)} MB` : 'Checking...'}
              </span>
            </div>
          </div>
        </div>

        {/* Security & Access Controls */}
        <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" /> Security Controls & Ingestion Policies
          </h3>
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Path Traversal Defense</span>
              <span className="text-emerald-400 font-medium">Active (UUID Storage Names)</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">MIME Type & Header Verification</span>
              <span className="text-emerald-400 font-medium">Active</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">OpenCV Stream Header Probe</span>
              <span className="text-emerald-400 font-medium">Active (cv2.VideoCapture)</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-slate-400">CORS White-listing</span>
              <span className="font-mono text-slate-300">localhost:5173, localhost:3000</span>
            </div>
          </div>
        </div>

        {/* Machine Learning Engine Standby */}
        <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6 space-y-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Cpu className="w-4 h-4 text-amber-400" /> Deep Learning Hardware & Roadmap
          </h3>
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Detection Architecture Target</span>
              <span className="font-mono text-slate-200">Ultralytics YOLOv8x-Soccer</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Tracking Engine Target</span>
              <span className="font-mono text-slate-200">ByteTrack + Kalman Filter</span>
            </div>
            <div className="flex justify-between py-2 border-b border-[#20273b]">
              <span className="text-slate-400">Homography Engine Target</span>
              <span className="font-mono text-slate-200">OpenCV RANSAC + Keypoint Warping</span>
            </div>
            <div className="flex justify-between py-2">
              <span className="text-slate-400">Planned Activation</span>
              <span className="font-mono text-amber-400 font-medium">Phase 2 Execution</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
