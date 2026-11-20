import React from 'react';
import { Film, Clock, Monitor, Hash, FileCode, HardDrive } from 'lucide-react';
import { Video } from '../../types';

interface VideoMetadataCardProps {
  video: Video;
}

export const VideoMetadataCard: React.FC<VideoMetadataCardProps> = ({ video }) => {
  const formatDuration = (sec: number | null): string => {
    if (sec === null || sec === undefined) return 'N/A';
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}m ${s < 10 ? '0' : ''}${s}s`;
  };

  const formatFileSize = (bytes: number): string => {
    if (!bytes) return '0 B';
    const mb = bytes / (1024 * 1024);
    if (mb >= 1024) {
      return `${(mb / 1024).toFixed(2)} GB`;
    }
    return `${mb.toFixed(1)} MB`;
  };

  const items = [
    {
      label: 'Resolution',
      value: video.width && video.height ? `${video.width} × ${video.height}` : 'N/A',
      icon: Monitor,
    },
    {
      label: 'Duration',
      value: formatDuration(video.duration),
      icon: Clock,
    },
    {
      label: 'Frame Rate',
      value: video.fps ? `${video.fps.toFixed(1)} fps` : 'N/A',
      icon: Film,
    },
    {
      label: 'Frame Count',
      value: video.frame_count ? video.frame_count.toLocaleString() : 'N/A',
      icon: Hash,
    },
    {
      label: 'Codec',
      value: video.codec || (video.mime_type ? video.mime_type.split('/')[1]?.toUpperCase() : 'H.264/AVC'),
      icon: FileCode,
    },
    {
      label: 'File Size',
      value: formatFileSize(video.file_size),
      icon: HardDrive,
    },
  ];

  return (
    <div className="bg-[#141824] border border-[#23293b] rounded-xl p-5">
      <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-4 flex items-center gap-2">
        <Film className="w-4 h-4 text-emerald-400" /> Video Stream Metadata
      </h4>
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
        {items.map((item, idx) => {
          const Icon = item.icon;
          return (
            <div key={idx} className="bg-[#191e2e] border border-[#262e44] p-3 rounded-lg">
              <div className="flex items-center gap-2 text-slate-400 text-xs mb-1">
                <Icon className="w-3.5 h-3.5 text-emerald-400/80" />
                <span>{item.label}</span>
              </div>
              <p className="font-mono text-sm font-semibold text-slate-100">{item.value}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
};
