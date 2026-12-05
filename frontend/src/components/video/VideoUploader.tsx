import React, { useState, useRef, DragEvent, ChangeEvent } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { Upload, FileVideo, X, CheckCircle2, AlertCircle, Loader2, ServerCrash } from 'lucide-react';
import { apiClient } from '../../api/client';
import { QUERY_KEYS, useSystemStatus } from '../../hooks/useApi';
import { Video, VideoListResponse } from '../../types';
import { useToast } from '../shared/Toast';

interface VideoUploaderProps {
  onUploadSuccess?: (video: Video) => void;
}

const ALLOWED_EXTENSIONS = ['.mp4', '.mov', '.avi', '.mkv'];
const MAX_SIZE_MB = 500;
const MAX_SIZE_BYTES = MAX_SIZE_MB * 1024 * 1024;

export const VideoUploader: React.FC<VideoUploaderProps> = ({ onUploadSuccess }) => {
  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [uploadedVideo, setUploadedVideo] = useState<Video | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const toast = useToast();
  const { data: systemStatus } = useSystemStatus();
  const isBackendOnline = systemStatus?.backend_status === 'online';

  const validateFile = (file: File): string | null => {
    const ext = '.' + file.name.split('.').pop()?.toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      return `Unsupported format "${ext}". Please upload MP4, MOV, AVI, or MKV.`;
    }
    if (file.size > MAX_SIZE_BYTES) {
      return `File size (${(file.size / (1024 * 1024)).toFixed(1)} MB) exceeds the ${MAX_SIZE_MB}MB limit.`;
    }
    if (file.size === 0) {
      return 'Selected file is empty.';
    }
    return null;
  };

  const handleFile = (file: File) => {
    setErrorMsg(null);
    setUploadedVideo(null);
    const error = validateFile(file);
    if (error) {
      setErrorMsg(error);
      toast.error('File Validation Failed', error);
      return;
    }
    setSelectedFile(file);
  };

  const onDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const onDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFile(e.dataTransfer.files[0]);
    }
  };

  const onFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const picked = e.target.files?.[0];
    e.target.value = '';
    if (picked) {
      handleFile(picked);
    }
  };

  const startUpload = async () => {
    if (!selectedFile) return;

    setIsUploading(true);
    setUploadProgress(0);
    setErrorMsg(null);

    try {
      const response = await apiClient.uploadVideo(selectedFile, (progress) => {
        setUploadProgress(progress);
      });

      // Immediately sync cached video queries so MatchAnalysis doesn't see stale [] and clear selection
      queryClient.setQueryData(QUERY_KEYS.video(response.video.id), response.video);
      queryClient.setQueryData<VideoListResponse>([...QUERY_KEYS.videos, 0, 50], (old) => {
        if (!old || !Array.isArray(old.videos)) {
          return { videos: [response.video], total: 1, skip: 0, limit: 50 };
        }
        const filtered = old.videos.filter((v) => v.id !== response.video.id);
        return {
          ...old,
          videos: [response.video, ...filtered],
          total: filtered.length === old.videos.length ? (old.total ?? filtered.length) + 1 : old.total,
        };
      });
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: QUERY_KEYS.videos }),
        queryClient.invalidateQueries({ queryKey: QUERY_KEYS.stats }),
        queryClient.invalidateQueries({ queryKey: QUERY_KEYS.jobs }),
      ]);

      setUploadedVideo(response.video);
      toast.success(
        'Upload Complete',
        `"${response.video.original_filename}" processed & verified successfully.`
      );
      if (onUploadSuccess) {
        onUploadSuccess(response.video);
      }
    } catch (err: any) {
      const msg = err.response?.data?.detail || err.message || 'Failed to upload video.';
      setErrorMsg(msg);
      toast.error('Upload Error', msg);
    } finally {
      setIsUploading(false);
    }
  };

  const resetSelection = () => {
    setSelectedFile(null);
    setUploadProgress(null);
    setIsUploading(false);
    setErrorMsg(null);
    setUploadedVideo(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <div className="bg-[#141824] border border-[#23293b] rounded-xl p-6">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <Upload className="w-5 h-5 text-emerald-400" /> Match Footage Ingestion
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Upload match broadcast or tactical camera recordings (MP4, MOV, AVI, MKV up to {MAX_SIZE_MB}MB)
          </p>
        </div>
      </div>

      {systemStatus && !isBackendOnline && (
        <div className="mb-4 p-3.5 rounded-xl border border-amber-500/30 bg-amber-500/10 flex items-start gap-3">
          <ServerCrash className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div className="text-xs text-amber-200 leading-relaxed">
            <span className="font-semibold">Local Python CV Backend Offline (port 8000):</span>{' '}
            Run <code className="font-mono text-amber-300 bg-black/30 px-1.5 py-0.5 rounded">start_matchvision.bat</code> on your PC so uploads and YOLOv8 analysis connect automatically.
          </div>
        </div>
      )}

      <input
        ref={fileInputRef}
        type="file"
        accept=".mp4,.mov,.avi,.mkv"
        onChange={onFileChange}
        className="hidden"
      />

      {!selectedFile && !uploadedVideo && (
        <div
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          onDrop={onDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-5 sm:p-8 text-center cursor-pointer transition-all duration-200 ${
            isDragging
              ? 'border-emerald-500 bg-emerald-500/5'
              : 'border-[#2a324b] hover:border-emerald-500/50 hover:bg-[#181d2c]/50'
          }`}
        >
          <div className="w-14 h-14 rounded-full bg-[#1b2030] border border-[#2d364f] flex items-center justify-center mx-auto mb-4 text-emerald-400">
            <FileVideo className="w-7 h-7" />
          </div>
          <p className="text-sm font-semibold text-slate-200">
            Drag & drop footage here, or <span className="text-emerald-400 hover:underline">browse files</span>
          </p>
          <p className="text-xs text-slate-400 mt-2 font-mono">
            Supported formats: MP4, MOV, AVI, MKV • Max {MAX_SIZE_MB}MB
          </p>
        </div>
      )}

      {selectedFile && !uploadedVideo && (
        <div className="border border-[#262f46] rounded-xl p-5 bg-[#171c2b]">
          <div className="flex items-start justify-between gap-4 mb-4">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-10 h-10 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 shrink-0">
                <FileVideo className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-200 truncate">{selectedFile.name}</p>
                <p className="text-xs text-slate-400 font-mono mt-0.5">
                  {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • {selectedFile.type || 'video'}
                </p>
              </div>
            </div>
            {!isUploading && (
              <button
                onClick={resetSelection}
                className="p-1 rounded text-slate-400 hover:text-slate-200 hover:bg-[#232a3d] transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            )}
          </div>

          {isUploading && (
            <div className="space-y-2 mb-4">
              <div className="flex justify-between text-xs font-mono text-slate-300">
                <span>Uploading & extracting stream metadata...</span>
                <span>{uploadProgress || 0}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-[#1e2538] overflow-hidden">
                <div
                  className="h-full bg-emerald-500 transition-all duration-200 ease-out"
                  style={{ width: `${uploadProgress || 0}%` }}
                />
              </div>
            </div>
          )}

          <div className="flex flex-col-reverse sm:flex-row sm:items-center justify-end gap-2.5 sm:gap-3 mt-4">
            <button
              onClick={resetSelection}
              disabled={isUploading}
              className="w-full sm:w-auto px-4 py-2.5 sm:py-2 rounded-lg text-xs font-medium text-slate-300 hover:bg-[#232b40] transition-colors disabled:opacity-50 cursor-pointer text-center"
            >
              Cancel
            </button>
            <button
              onClick={startUpload}
              disabled={isUploading}
              className="w-full sm:w-auto justify-center px-5 py-2.5 sm:py-2 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-600 text-slate-950 flex items-center gap-2 transition-colors disabled:opacity-50 shadow-lg shadow-emerald-500/10 cursor-pointer"
            >
              {isUploading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" /> Ingesting...
                </>
              ) : (
                <>
                  <Upload className="w-4 h-4" /> Start Ingestion
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {uploadedVideo && (
        <div className="border border-emerald-900/50 bg-emerald-950/20 rounded-xl p-5">
          <div className="flex items-start justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-full bg-emerald-500/20 border border-emerald-500/30 flex items-center justify-center text-emerald-400 shrink-0">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <div>
                <h4 className="text-sm font-semibold text-emerald-300">Footage Ingested & Verified</h4>
                <p className="text-xs text-slate-400 font-mono mt-0.5 truncate max-w-md">
                  {uploadedVideo.original_filename} ({uploadedVideo.width}x{uploadedVideo.height} @ {uploadedVideo.fps?.toFixed(1)} fps)
                </p>
              </div>
            </div>
            <button
              onClick={resetSelection}
              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-[#1e2538] hover:bg-[#252f47] text-slate-200 border border-[#2b354e] transition-colors cursor-pointer"
            >
              Upload Another
            </button>
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="mt-4 p-3.5 rounded-lg border border-rose-900/40 bg-rose-950/20 flex items-start gap-3">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <div className="text-xs text-rose-200 leading-relaxed">{errorMsg}</div>
        </div>
      )}
    </div>
  );
};
