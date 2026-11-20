import React from 'react';
import { Film, PlayCircle, CheckCircle2, AlertOctagon, Clock, HardDrive } from 'lucide-react';
import { StatCard } from '../shared/StatCard';
import { useDashboardStats } from '../../hooks/useApi';

export const StatsSection: React.FC = () => {
  const { data: stats, isLoading } = useDashboardStats();

  const formatDuration = (seconds?: number): string => {
    if (!seconds || seconds <= 0) return '0h 0m';
    const hrs = Math.floor(seconds / 3600);
    const mins = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    if (hrs > 0) return `${hrs}h ${mins}m`;
    return `${mins}m ${secs}s`;
  };

  const formatStorage = (bytes?: number): string => {
    if (!bytes || bytes <= 0) return '0 MB';
    const mb = bytes / (1024 * 1024);
    if (mb >= 1024) return `${(mb / 1024).toFixed(2)} GB`;
    return `${mb.toFixed(1)} MB`;
  };

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
      <StatCard
        title="Total Videos"
        value={isLoading ? '...' : (stats?.total_videos ?? 0)}
        subtitle="Ingested match footage"
        icon={Film}
        accentColor="green"
      />
      <StatCard
        title="Analysis Jobs"
        value={isLoading ? '...' : (stats?.total_jobs ?? 0)}
        subtitle="Pipeline runs initiated"
        icon={PlayCircle}
        accentColor="blue"
      />
      <StatCard
        title="Completed"
        value={isLoading ? '...' : (stats?.completed_jobs ?? 0)}
        subtitle="Successfully processed"
        icon={CheckCircle2}
        accentColor="green"
      />
      <StatCard
        title="Failed Jobs"
        value={isLoading ? '...' : (stats?.failed_jobs ?? 0)}
        subtitle="Pipeline exceptions"
        icon={AlertOctagon}
        accentColor="amber"
      />
      <StatCard
        title="Duration"
        value={isLoading ? '...' : formatDuration(stats?.total_duration)}
        subtitle="Total match footage"
        icon={Clock}
        accentColor="cyan"
      />
      <StatCard
        title="Storage Used"
        value={isLoading ? '...' : formatStorage(stats?.total_storage_bytes)}
        subtitle="Local disk payload"
        icon={HardDrive}
        accentColor="blue"
      />
    </div>
  );
};
