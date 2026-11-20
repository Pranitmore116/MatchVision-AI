import React, { createContext, useContext, useState, useEffect } from 'react';

interface AnalysisContextType {
  activeVideoId: string | null;
  activeJobId: string | null;
  videoPlaybackTime: number;
  videoViewMode: 'annotated' | 'raw';
  setActiveVideoId: (id: string | null) => void;
  setActiveJobId: (id: string | null) => void;
  setVideoPlaybackTime: (time: number) => void;
  setVideoViewMode: (mode: 'annotated' | 'raw') => void;
}

const STORAGE_KEY_VIDEO = 'matchvision_active_video_id';
const STORAGE_KEY_JOB = 'matchvision_active_job_id';
const STORAGE_KEY_TIME = 'matchvision_video_playback_time';
const STORAGE_KEY_VIEW = 'matchvision_video_view_mode';

const AnalysisContext = createContext<AnalysisContextType | undefined>(undefined);

export const AnalysisProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activeVideoId, setActiveVideoIdState] = useState<string | null>(() => {
    return localStorage.getItem(STORAGE_KEY_VIDEO) || null;
  });

  const [activeJobId, setActiveJobIdState] = useState<string | null>(() => {
    return localStorage.getItem(STORAGE_KEY_JOB) || null;
  });

  const [videoPlaybackTime, setVideoPlaybackTimeState] = useState<number>(() => {
    const saved = localStorage.getItem(STORAGE_KEY_TIME);
    return saved ? parseFloat(saved) || 0.0 : 0.0;
  });

  const [videoViewMode, setVideoViewModeState] = useState<'annotated' | 'raw'>(() => {
    return (localStorage.getItem(STORAGE_KEY_VIEW) as 'annotated' | 'raw') || 'annotated';
  });

  const setActiveVideoId = (id: string | null) => {
    setActiveVideoIdState(id);
    if (id) {
      localStorage.setItem(STORAGE_KEY_VIDEO, id);
    } else {
      localStorage.removeItem(STORAGE_KEY_VIDEO);
    }
  };

  const setActiveJobId = (id: string | null) => {
    setActiveJobIdState(id);
    if (id) {
      localStorage.setItem(STORAGE_KEY_JOB, id);
    } else {
      localStorage.removeItem(STORAGE_KEY_JOB);
    }
  };

  const setVideoPlaybackTime = (time: number) => {
    setVideoPlaybackTimeState(time);
    localStorage.setItem(STORAGE_KEY_TIME, time.toFixed(2));
  };

  const setVideoViewMode = (mode: 'annotated' | 'raw') => {
    setVideoViewModeState(mode);
    localStorage.setItem(STORAGE_KEY_VIEW, mode);
  };

  return (
    <AnalysisContext.Provider
      value={{
        activeVideoId,
        activeJobId,
        videoPlaybackTime,
        videoViewMode,
        setActiveVideoId,
        setActiveJobId,
        setVideoPlaybackTime,
        setVideoViewMode,
      }}
    >
      {children}
    </AnalysisContext.Provider>
  );
};

export function useAnalysisSession(): AnalysisContextType {
  const ctx = useContext(AnalysisContext);
  if (!ctx) {
    throw new Error('useAnalysisSession must be used within an AnalysisProvider');
  }
  return ctx;
}
