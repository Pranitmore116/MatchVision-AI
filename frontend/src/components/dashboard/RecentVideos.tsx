import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Film, Trash2, Eye, Calendar, Clock, HardDrive, AlertCircle } from 'lucide-react';
import { useVideos, useDeleteVideo } from '../../hooks/useApi';
import { StatusBadge } from '../shared/StatusBadge';
import { ConfirmDialog } from '../shared/ConfirmDialog';
import { EmptyState } from '../shared/EmptyState';
import { LoadingState } from '../shared/LoadingState';
import { useToast } from '../shared/Toast';
import { Video } from '../../types';

export const RecentVideos: React.FC = () => {
  const navigate = useNavigate();
  const toast = useToast();
  const { data, isLoading, isError } = useVideos(0, 10);
  const deleteMutation = useDeleteVideo();

  const [videoToDelete, setVideoToDelete] = useState<Video | null>(null);

  const handleDeleteConfirm = async () => {
    if (!videoToDelete) return;
    try {
      await deleteMutation.mutateAsync(videoToDelete.id);
      toast.success('Video Deleted', `Removed "${videoToDelete.original_filename}" and all local records.`);
    } catch (err: any) {
      toast.error('Deletion Failed', err.message || 'Unable to delete video.');
    } finally {
      setVideoToDelete(null);
    }
  };

  const formatDate = (isoString: string) => {
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return isoString;
    }
  };

  const formatDuration = (sec: number | null) => {
    if (sec === null || sec === undefined) return '--:--';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  const formatSize = (bytes: number) => {
    const mb = bytes / (1024 * 1024);
    return `${mb.toFixed(1)} MB`;
  };

  return (
    <div className="bg-[#141824] border border-[#23293b] rounded-xl overflow-hidden">
      <div className="p-5 border-b border-[#23293b] flex items-center justify-between">
        <div>
          <h3 className="text-base font-semibold text-white flex items-center gap-2">
            <Film className="w-5 h-5 text-emerald-400" /> Recent Footage Ingestions
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Real-time catalog of match video files in local storage
          </p>
        </div>

        <button
          onClick={() => navigate('/analysis')}
          className="text-xs font-semibold text-emerald-400 hover:text-emerald-300 transition-colors cursor-pointer"
        >
          View All Videos →
        </button>
      </div>

      {isLoading ? (
        <LoadingState message="Loading footage catalog..." />
      ) : isError ? (
        <div className="p-6 text-center text-rose-400 flex items-center justify-center gap-2">
          <AlertCircle className="w-5 h-5" />
          <span className="text-sm">Failed to retrieve video records from backend.</span>
        </div>
      ) : data?.videos.length === 0 ? (
        <EmptyState
          icon={Film}
          title="No Match Footage Ingested"
          description="Upload football footage to initialize tracking, tactical mapping, and model analytics."
          action={{
            label: 'Ingest Match Video',
            onClick: () => navigate('/analysis'),
          }}
        />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#22283a] bg-[#121520] text-[11px] font-mono uppercase tracking-wider text-slate-400">
                <th className="py-3 px-4">Footage File</th>
                <th className="py-3 px-4">Duration</th>
                <th className="py-3 px-4">Resolution</th>
                <th className="py-3 px-4">Size</th>
                <th className="py-3 px-4">Ingested At</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1e2436] text-xs text-slate-300">
              {data?.videos.map((v) => (
                <tr key={v.id} className="hover:bg-[#181d2c]/60 transition-colors group">
                  <td className="py-3.5 px-4">
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-lg bg-[#1c2233] border border-[#283149] flex items-center justify-center text-emerald-400 shrink-0">
                        <Film className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="font-semibold text-slate-200 truncate max-w-xs" title={v.original_filename}>
                          {v.original_filename}
                        </p>
                        <p className="text-[10px] text-slate-400 font-mono">ID: {v.id.slice(0, 8)}</p>
                      </div>
                    </div>
                  </td>

                  <td className="py-3.5 px-4 font-mono">{formatDuration(v.duration)}</td>

                  <td className="py-3.5 px-4 font-mono">
                    {v.width && v.height ? `${v.width}x${v.height}` : 'N/A'}
                  </td>

                  <td className="py-3.5 px-4 font-mono">{formatSize(v.file_size)}</td>

                  <td className="py-3.5 px-4 text-slate-400">{formatDate(v.upload_timestamp)}</td>

                  <td className="py-3.5 px-4">
                    <StatusBadge status={v.status} />
                  </td>

                  <td className="py-3.5 px-4 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => navigate(`/analysis?videoId=${v.id}`)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-400 hover:bg-[#1d2334] transition-colors"
                        title="Open in Analysis Workspace"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => setVideoToDelete(v)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-950/20 transition-colors"
                        title="Delete Video"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Delete confirmation dialog */}
      <ConfirmDialog
        isOpen={Boolean(videoToDelete)}
        title="Delete Match Footage"
        message={`Are you sure you want to permanently delete "${videoToDelete?.original_filename}"? This will erase the file from storage and remove all associated analysis jobs.`}
        confirmLabel="Delete Footage"
        isDestructive={true}
        onConfirm={handleDeleteConfirm}
        onCancel={() => setVideoToDelete(null)}
      />
    </div>
  );
};
