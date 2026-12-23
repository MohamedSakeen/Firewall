import { useCallback, useEffect, useState } from 'react';
import { fetchPostureScore } from '../../services/api';
import StatusBadge from '../ui/StatusBadge';

const LABELS = [
  ['detection', 'Detection'],
  ['learning', 'Learning'],
  ['response_effectiveness', 'Response'],
  ['asset_risk', 'Asset Risk'],
  ['model_health', 'Model Health'],
];

const barColor = (score) => {
  if (typeof score !== 'number') return 'var(--border-strong)';
  if (score >= 80) return 'var(--color-success)';
  if (score >= 60) return 'var(--color-warning)';
  return 'var(--color-threat)';
};

export default function PostureStrip({ refreshKey }) {
  const [posture, setPosture] = useState(null);

  const load = useCallback(async () => {
    try {
      setPosture(await fetchPostureScore());
    } catch {
      setPosture(null);
    }
  }, []);

  useEffect(() => {
    const t = setTimeout(load, 0);
    return () => clearTimeout(t);
  }, [load, refreshKey]);

  const overall = posture?.overall_posture_score;
  const components = posture?.components || {};

  return (
    <div
      className="rounded px-3.5 py-2.5 flex flex-col lg:flex-row lg:items-center gap-4"
      style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}
    >
      <div className="flex items-center gap-3 shrink-0 lg:pr-4" style={{ borderRight: 'none' }}>
        <div>
          <div className="text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Security Posture</div>
          <div className="flex items-center gap-2 mt-0.5">
            <span className="text-xl font-semibold font-mono leading-none" style={{ color: barColor(overall) }}>
              {typeof overall === 'number' ? overall.toFixed(1) : '—'}
            </span>
            <span className="text-[10px] font-mono" style={{ color: 'var(--text-muted)' }}>/100</span>
            <StatusBadge value={posture?.status || 'UNKNOWN'} />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 flex-1">
        {LABELS.map(([key, label]) => {
          const val = components[key];
          const pct = typeof val === 'number' ? Math.max(0, Math.min(100, val)) : 0;
          return (
            <div key={key} className="space-y-1">
              <div className="flex items-center justify-between text-[10px]">
                <span className="uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{label}</span>
                <span className="font-mono" style={{ color: 'var(--text-primary)' }}>
                  {typeof val === 'number' ? `${val.toFixed(0)}%` : '—'}
                </span>
              </div>
              <div className="h-1 w-full rounded-sm overflow-hidden" style={{ background: 'var(--bg-inset)' }}>
                <div className="h-full transition-all duration-300" style={{ width: `${pct}%`, background: barColor(val) }} />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
