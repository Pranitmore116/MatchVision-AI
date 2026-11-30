import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ToastProvider } from './components/shared/Toast';
import { AnalysisProvider } from './context/AnalysisContext';
import { AppShell } from './components/layout/AppShell';

import { MatchAnalysis } from './pages/MatchAnalysis';
import { VideoStudio } from './pages/VideoStudio';
import { TacticalPitch } from './pages/TacticalPitch';
import { PlayerAnalytics } from './pages/PlayerAnalytics';
import { TeamAnalytics } from './pages/TeamAnalytics';
import { Heatmaps } from './pages/Heatmaps';
import { CVEvaluation } from './pages/CVEvaluation';
import { Experiments } from './pages/Experiments';
import { Reports } from './pages/Reports';
import { SettingsPage } from './pages/SettingsPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <AnalysisProvider>
        <ToastProvider>
          <BrowserRouter basename={import.meta.env.BASE_URL}>
            <Routes>
              <Route path="/" element={<AppShell />}>
                {/* Default landing page is Match Analysis */}
                <Route index element={<Navigate to="/analysis" replace />} />
                <Route path="overview" element={<Navigate to="/analysis" replace />} />
                <Route path="dashboard" element={<Navigate to="/analysis" replace />} />
                
                <Route path="analysis" element={<MatchAnalysis />} />
                <Route path="studio" element={<VideoStudio />} />
                <Route path="tactical" element={<TacticalPitch />} />
                <Route path="players" element={<PlayerAnalytics />} />
                <Route path="teams" element={<TeamAnalytics />} />
                <Route path="heatmaps" element={<Heatmaps />} />
                <Route path="evaluation" element={<CVEvaluation />} />
                <Route path="experiments" element={<Experiments />} />
                <Route path="reports" element={<Reports />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="*" element={<Navigate to="/analysis" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </AnalysisProvider>
    </QueryClientProvider>
  );
};

export default App;
