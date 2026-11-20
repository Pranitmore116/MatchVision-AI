import React from 'react';
import { useNavigate } from 'react-router-dom';
import { UploadCloud, PlayCircle, BarChart3, FlaskConical, ArrowUpRight } from 'lucide-react';

export const QuickActions: React.FC = () => {
  const navigate = useNavigate();

  const actions = [
    {
      title: 'Analyze New Match',
      desc: 'Upload MP4/MOV footage and configure the CV analysis pipeline.',
      icon: UploadCloud,
      action: () => navigate('/analysis'),
      color: 'emerald',
      badge: 'Active',
    },
    {
      title: 'Active Job Pipeline',
      desc: 'Monitor queue status, progress, and processing logs.',
      icon: PlayCircle,
      action: () => navigate('/analysis'),
      color: 'blue',
      badge: 'Active',
    },
    {
      title: 'CV Model Evaluation',
      desc: 'Benchmark mAP, MOTA tracking accuracy, and detection loss curves.',
      icon: BarChart3,
      action: () => navigate('/evaluation'),
      color: 'cyan',
      badge: 'Phase 2',
    },
    {
      title: 'Experiment Tracking',
      desc: 'Inspect YOLO / ByteTrack checkpoints, weights, and hyperparams.',
      icon: FlaskConical,
      action: () => navigate('/experiments'),
      color: 'amber',
      badge: 'Phase 4',
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
      {actions.map((act, idx) => {
        const Icon = act.icon;
        return (
          <div
            key={idx}
            onClick={act.action}
            className="p-5 rounded-xl bg-[#141824] border border-[#23293b] hover:border-emerald-500/40 hover:bg-[#181d2c] transition-all duration-200 cursor-pointer group flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="p-2.5 rounded-lg bg-[#1a2030] border border-[#283149] text-emerald-400 group-hover:scale-110 transition-transform">
                  <Icon className="w-5 h-5" />
                </div>
                <div className="flex items-center gap-1.5">
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-[#1f2537] text-slate-400 border border-[#2a334a]">
                    {act.badge}
                  </span>
                  <ArrowUpRight className="w-4 h-4 text-slate-400 group-hover:text-emerald-400 transition-colors" />
                </div>
              </div>
              <h4 className="text-sm font-semibold text-white group-hover:text-emerald-300 transition-colors">
                {act.title}
              </h4>
              <p className="text-xs text-slate-400 mt-1 leading-relaxed">{act.desc}</p>
            </div>
          </div>
        );
      })}
    </div>
  );
};
