import React, { useState } from 'react';
import { AlertCircle, Play, Film } from 'lucide-react';
import { Video } from '../../types';
import { apiClient } from '../../api/client';

interface VideoPreviewProps {
  video: Video;
}

export const VideoPreview: React.FC<VideoPreviewProps> = ({ video }) => {
  const [hasError, setHasError] = useState(false);
  const streamUrl = apiClient.getVideoStreamUrl(video.id);
  const thumbnailUrl = video.thumbnail_path ? apiClient.getVideoThumbnailUrl(video.id) : undefined;

  return (
    <div className="bg-[#141824] border border-[#23293b] rounded-xl overflow-hidden">
      <div className="p-4 border-b border-[#23293b] flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Film className="w-4 h-4 text-emerald-400" />
          <h3 className="text-sm font-semibold text-slate-200 truncate max-w-md">
            {video.original_filename}
          </h3>
        </div>
        <span className="text-xs font-mono text-slate-400">ID: {video.id.slice(0, 8)}...</span>
      </div>

      <div className="relative aspect-video bg-black flex items-center justify-center">
        {hasError ? (
          <div className="p-6 text-center text-slate-400 flex flex-col items-center">
            <AlertCircle className="w-8 h-8 text-amber-400 mb-2" />
            <p className="text-sm font-medium text-slate-300">Video preview playback issue</p>
            <p className="text-xs text-slate-500 mt-1 max-w-sm">
              Your browser may not support inline playback of this video codec ({video.codec || 'format'}).
              The raw video file is stored securely on the server and is accessible for analysis.
            </p>
          </div>
        ) : (
          <video
            key={streamUrl}
            className="w-full h-full object-contain"
            controls
            preload="metadata"
            poster={thumbnailUrl}
            onError={() => setHasError(true)}
            src={streamUrl}
          >
            Your browser does not support the video tag.
          </video>
        )}
      </div>
    </div>
  );
};
