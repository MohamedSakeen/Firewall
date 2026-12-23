import { useState } from 'react';
import { ChevronRight, ShieldBan } from 'lucide-react';
import StatusBadge from '../ui/StatusBadge';
import ConfirmButton from '../ui/ConfirmButton';

const inputStyle = {
  background: 'var(--bg-inset)',
  border: '1px solid var(--border-strong)',
  color: 'var(--text-primary)',
  borderRadius: 'var(--radius)',
  fontSize: '12px',
  padding: '5px 8px',
  outline: 'none',
  width: '100%',
};

const LIFECYCLE_OPTIONS = ['OPEN', 'ACKNOWLEDGED', 'RESOLVED'];
const FEEDBACK_OPTIONS = [
  ['TRUE_POSITIVE', 'True Positive', 'var(--color-threat)'],
  ['FALSE_POSITIVE', 'False Positive', 'var(--color-warning)'],
  ['BENIGN', 'Benign', 'var(--color-success)'],
];

export default function AlertDetailDrawer({
  alert,
  isViewer,
  onClose,
  onStatusChange,
  onFeedback,
  onBlock,
}) {
  const [blockReason, setBlockReason] = useState('');
  const [blockDuration, setBlockDuration] = useState('3600');
  const [busy, setBusy] = useState(false);

  const currentStatus = String(alert.status || 'OPEN').toUpperCase();
  const reasons = Array.isArray(alert.reasons) ? alert.reasons : [];

  const runBlock = async () => {
    if (!alert.src_ip || !blockReason.trim() || !blockDuration.trim()) return;
    setBusy(true);
    try {
      await onBlock({ ip: alert.src_ip, reason: blockReason.trim(), duration: Number(blockDuration) });
      setBlockReason('');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="shrink-0 overflow-y-auto flex flex-col rounded"
      style={{ width: 340, background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}
    >
      <div className="px-3 py-2 flex justify-between items-center sticky top-0" style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)' }}>
        <span className="text-xs font-semibold" style={{ color: 'var(--text-heading)' }}>Alert Triage</span>
        <button type="button" onClick={onClose} aria-label="Close alert drawer" className="p-0.5" style={{ color: 'var(--text-muted)' }}>
          <ChevronRight size={16} />
        </button>
      </div>

      <div className="p-3 space-y-4 text-xs">
        <div>
          <div className="flex justify-between items-center mb-1">
            <span className="text-[10px] font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Matched Signature</span>
            <StatusBadge value={alert.severity} />
          </div>
          <div className="rounded p-2 text-sm font-medium" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)', color: 'var(--text-heading)' }}>
            {alert.attack ?? '—'}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <span className="text-[10px] uppercase tracking-wider block mb-0.5" style={{ color: 'var(--text-muted)' }}>Alert ID</span>
            <div className="font-mono" style={{ color: 'var(--text-secondary)' }}>{alert.alert_id ?? '—'}</div>
          </div>
          <div>
            <span className="text-[10px] uppercase tracking-wider block mb-0.5" style={{ color: 'var(--text-muted)' }}>Source IP</span>
            <div className="font-mono font-medium" style={{ color: 'var(--color-threat)' }}>{alert.src_ip ?? '—'}</div>
          </div>
          <div>
            <span className="text-[10px] uppercase tracking-wider block mb-0.5" style={{ color: 'var(--text-muted)' }}>Rule ID</span>
            <div className="font-mono" style={{ color: 'var(--text-secondary)' }}>{alert.rule_id ?? '—'}</div>
          </div>
          <div>
            <span className="text-[10px] uppercase tracking-wider block mb-0.5" style={{ color: 'var(--text-muted)' }}>Score</span>
            <div className="font-mono font-medium" style={{ color: 'var(--color-warning)' }}>{alert.score ?? '—'}</div>
          </div>
          <div className="col-span-2">
            <span className="text-[10px] uppercase tracking-wider block mb-0.5" style={{ color: 'var(--text-muted)' }}>Timestamp</span>
            <div className="font-mono" style={{ color: 'var(--text-secondary)' }}>{alert.timestamp ?? '—'}</div>
          </div>
        </div>

        {reasons.length > 0 && (
          <div className="space-y-1.5" style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 10 }}>
            <span className="text-[10px] font-medium uppercase tracking-wider block" style={{ color: 'var(--text-muted)' }}>Explainable Evidence</span>
            {reasons.map((r, i) => (
              <div key={i} className="rounded p-2 font-mono text-[11px] space-y-0.5" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)', color: 'var(--text-secondary)' }}>
                <div style={{ color: 'var(--accent)' }}>{r.rule ?? 'detector'}</div>
                <div>observed={r.observed ?? '—'} / threshold={r.threshold ?? '—'} / window={r.window_seconds ?? '—'}s</div>
              </div>
            ))}
          </div>
        )}

        {!isViewer && alert.alert_id && (
          <div className="space-y-1.5" style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 10 }}>
            <span className="text-[10px] font-medium uppercase tracking-wider block" style={{ color: 'var(--text-muted)' }}>Status</span>
            <div className="grid grid-cols-3 gap-1.5">
              {LIFECYCLE_OPTIONS.map((st) => {
                const active = currentStatus === st;
                return (
                  <button
                    key={st}
                    type="button"
                    onClick={() => onStatusChange(alert.alert_id, st)}
                    className="py-1 text-[10px] font-mono rounded transition-colors"
                    style={{
                      background: active ? 'var(--accent-muted)' : 'var(--bg-inset)',
                      border: `1px solid ${active ? 'var(--accent)' : 'var(--border-subtle)'}`,
                      color: active ? 'var(--accent)' : 'var(--text-secondary)',
                    }}
                  >
                    {st === 'ACKNOWLEDGED' ? 'ACK' : st}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {!isViewer && alert.alert_id && (
          <div className="space-y-1.5" style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 10 }}>
            <span className="text-[10px] font-medium uppercase tracking-wider block" style={{ color: 'var(--text-muted)' }}>Analyst ML Feedback</span>
            <div className="grid grid-cols-3 gap-1.5">
              {FEEDBACK_OPTIONS.map(([label, text, color]) => (
                <button
                  key={label}
                  type="button"
                  onClick={() => onFeedback(alert.alert_id, label)}
                  className="py-1 text-[10px] font-medium rounded transition-opacity hover:opacity-90"
                  style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)', color }}
                >
                  {text}
                </button>
              ))}
            </div>
          </div>
        )}

        {!isViewer && (
          <div className="space-y-2" style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: 10 }}>
            <span className="text-[10px] font-medium uppercase tracking-wider block" style={{ color: 'var(--text-muted)' }}>Quarantine Source IP</span>
            <input
              type="text"
              value={blockReason}
              onChange={(e) => setBlockReason(e.target.value)}
              placeholder="Block reason"
              style={inputStyle}
            />
            <input
              type="number"
              min="1"
              max="604800"
              value={blockDuration}
              onChange={(e) => setBlockDuration(e.target.value)}
              placeholder="Duration (seconds)"
              style={inputStyle}
            />
            <ConfirmButton
              confirmLabel="Confirm Block?"
              onConfirm={runBlock}
              disabled={busy || !blockReason.trim() || !blockDuration.trim() || !alert.src_ip}
              className="w-full py-2 rounded text-xs font-medium flex items-center justify-center gap-1.5"
              style={{ background: 'var(--danger)', color: '#fff' }}
            >
              <ShieldBan size={14} />
              {busy ? 'Applying…' : 'Quarantine Source IP'}
            </ConfirmButton>
          </div>
        )}
      </div>
    </div>
  );
}
