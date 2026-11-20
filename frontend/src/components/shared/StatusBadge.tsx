import React from 'react';

interface StatusBadgeProps {
  status: string;
  type?: 'video' | 'job' | 'validation';
  size?: 'sm' | 'md';
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, size = 'sm' }) => {
  const norm = status?.toLowerCase() || 'unknown';

  let bg = 'bg-slate-800 text-slate-300 border-slate-700';
  let dot = 'bg-slate-400';
  let label = status;
  let pulse = false;

  switch (norm) {
    case 'completed':
    case 'ready':
    case 'valid':
    case 'extracted':
    case 'online':
    case 'connected':
    case 'available':
      bg = 'bg-emerald-950/60 text-emerald-300 border-emerald-800/60';
      dot = 'bg-emerald-400';
      label = norm === 'valid' ? 'Valid' : norm === 'ready' ? 'Ready' : norm === 'completed' ? 'Completed' : norm;
      break;

    case 'processing':
    case 'analyzing':
    case 'preprocessing':
    case 'validating':
      bg = 'bg-blue-950/60 text-blue-300 border-blue-800/60';
      dot = 'bg-blue-400';
      pulse = true;
      label = norm === 'analyzing' ? 'Analyzing' : norm === 'processing' ? 'Processing' : norm;
      break;

    case 'queued':
    case 'pending':
    case 'uploaded':
      bg = 'bg-amber-950/60 text-amber-300 border-amber-800/60';
      dot = 'bg-amber-400';
      label = norm === 'queued' ? 'Queued' : norm === 'uploaded' ? 'Uploaded' : norm;
      break;

    case 'failed':
    case 'error':
    case 'invalid':
      bg = 'bg-rose-950/60 text-rose-300 border-rose-800/60';
      dot = 'bg-rose-400';
      label = norm === 'failed' ? 'Failed' : norm === 'invalid' ? 'Invalid' : 'Error';
      break;

    case 'cancelled':
      bg = 'bg-slate-800 text-slate-400 border-slate-700';
      dot = 'bg-slate-500';
      label = 'Cancelled';
      break;
  }

  const sizeClasses = size === 'sm' ? 'px-2 py-0.5 text-xs' : 'px-2.5 py-1 text-sm';

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-medium rounded-full border ${bg} ${sizeClasses}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${dot} ${pulse ? 'animate-pulse' : ''}`} />
      <span className="capitalize">{label}</span>
    </span>
  );
};
