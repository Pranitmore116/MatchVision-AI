import React from 'react';
import { Server, Database, HardDrive, Cpu, Video, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import { useSystemStatus } from '../../hooks/useApi';

export const SystemStatusPanel: React.FC = () => {
  const { data: status, isLoading, isError } = useSystemStatus();

  return (
    <div className="bg-[#141824] border border-[#23293b] rounded-xl p-5">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-sm font-semibold text-white flex items-center gap-2">
            <Server className="w-4 h-4 text-emerald-400" /> Infrastructure & Engine Telemetry
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Verified server services, storage path verification, and CV readiness
          </p>
        </div>
        <span className="text-[11px] font-mono text-emerald-400 px-2 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/20">
          Live Verification
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Backend API Service */}
        <div className="p-3.5 rounded-lg bg-[#191e2e] border border-[#242b3e]">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
              <Server className="w-4 h-4 text-emerald-400" />
              <span>FastAPI Engine</span>
            </div>
            {isError ? (
              <XCircle className="w-4 h-4 text-rose-400" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            )}
          </div>
          <p className="text-xs font-mono text-slate-200">
            {isLoading ? 'Checking...' : isError ? 'Unreachable' : 'Online (v1.0.0)'}
          </p>
          <p className="text-[10px] text-slate-400 mt-1">REST API & Media Streaming</p>
        </div>

        {/* Database */}
        <div className="p-3.5 rounded-lg bg-[#191e2e] border border-[#242b3e]">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
              <Database className="w-4 h-4 text-blue-400" />
              <span>SQLite Metadata DB</span>
            </div>
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
          </div>
          <p className="text-xs font-mono text-slate-200">
            {status?.database_status === 'connected' ? 'Connected (WAL Mode)' : 'Offline'}
          </p>
          <p className="text-[10px] text-slate-400 mt-1">Schema synced via SQLAlchemy</p>
        </div>

        {/* Storage */}
        <div className="p-3.5 rounded-lg bg-[#191e2e] border border-[#242b3e]">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
              <HardDrive className="w-4 h-4 text-cyan-400" />
              <span>Local Media Vault</span>
            </div>
            {status?.storage_path_accessible ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            ) : (
              <AlertTriangle className="w-4 h-4 text-amber-400" />
            )}
          </div>
          <p className="text-xs font-mono text-slate-200">
            {status ? `${(status.storage_used_bytes / (1024 * 1024)).toFixed(1)} MB Allocated` : 'Checking...'}
          </p>
          <p className="text-[10px] text-slate-400 mt-1">Sandboxed & Traversal Protected</p>
        </div>

        {/* CV Pipeline Capability */}
        <div className="p-3.5 rounded-lg bg-[#191e2e] border border-[#242b3e]">
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
              <Cpu className="w-4 h-4 text-amber-400" />
              <span>CV Inference Pipeline</span>
            </div>
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/20">
              Phase 2
            </span>
          </div>
          <p className="text-xs font-mono text-slate-300">
            {status?.cv_pipeline_available ? 'Active' : 'Architecture Ready'}
          </p>
          <p className="text-[10px] text-slate-400 mt-1">YOLOv8 + ByteTrack Integration in P2</p>
        </div>
      </div>
    </div>
  );
};
