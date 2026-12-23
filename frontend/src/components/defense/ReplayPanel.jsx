import { useState } from 'react';
import { Play } from 'lucide-react';
import { runReplayScenario } from '../../services/api';
import StatusBadge from '../ui/StatusBadge';
import EmptyState from '../ui/EmptyState';
import { useToast } from '../ui/ToastProvider';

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

export default function ReplayPanel() {
  const { showToast } = useToast();
  const [scenario, setScenario] = useState('stored-traffic-audit');
  const [limit, setLimit] = useState('200');
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);

  const handleRun = async (e) => {
    e.preventDefault();
    if (!scenario.trim()) return;
    setRunning(true);
    try {
      const data = await runReplayScenario({ scenario: scenario.trim(), limit: Number(limit) || 100 });
      setResult(data);
      if (data?.status === 'NOT_RUN') {
        showToast(data.reason || 'No replay dataset available', 'warning');
      } else {
        showToast(`Replayed ${data?.packets_replayed ?? 0} packets`, 'success');
      }
    } catch {
      showToast('Replay failed', 'error');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="rounded p-3 space-y-3" style={{ background: 'var(--bg-panel)', border: '1px solid var(--border-subtle)' }}>
      <div>
        <div className="text-xs font-medium uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>Forensic Replay Lab</div>
        <div className="text-[11px] mt-0.5" style={{ color: 'var(--text-muted)' }}>Re-evaluate stored SQLite packet events against the active IDS rule pack</div>
      </div>

      <form onSubmit={handleRun} className="grid grid-cols-1 sm:grid-cols-[1fr_140px_auto] gap-2 rounded p-2.5" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
        <input type="text" value={scenario} onChange={(e) => setScenario(e.target.value)} placeholder="Scenario label" required style={inputStyle} />
        <input type="number" min="1" max="500" value={limit} onChange={(e) => setLimit(e.target.value)} placeholder="Max packets" style={{ ...inputStyle, fontFamily: 'var(--font-mono)' }} />
        <button type="submit" disabled={running} className="flex items-center justify-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded disabled:opacity-50" style={{ background: 'var(--accent)', color: '#fff' }}>
          <Play size={12} /> {running ? 'Running…' : 'Run Replay'}
        </button>
      </form>

      {!result ? (
        <EmptyState title="Ready to replay" detail="Runs non-destructively without triggering live OS firewall blocks" />
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-3 gap-2 text-xs">
            {[
              ['Status', result.status ?? '—'],
              ['Packets Replayed', result.packets_replayed ?? 0],
              ['Alerts Triggered', result.alerts_triggered ?? 0],
            ].map(([label, val]) => (
              <div key={label} className="rounded p-2.5" style={{ background: 'var(--bg-inset)', border: '1px solid var(--border-subtle)' }}>
                <div className="text-[10px] uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{label}</div>
                <div className="font-mono text-sm font-semibold mt-0.5" style={{ color: 'var(--text-heading)' }}>{val}</div>
              </div>
            ))}
          </div>

          {Array.isArray(result.alerts) && result.alerts.length > 0 && (
            <div className="overflow-x-auto rounded" style={{ border: '1px solid var(--border-subtle)' }}>
              <table className="w-full text-left text-xs font-mono">
                <thead>
                  <tr style={{ background: 'var(--bg-inset)', borderBottom: '1px solid var(--border-subtle)' }}>
                    {['Rule ID', 'Source IP', 'Attack', 'Severity', 'Score'].map((h) => (
                      <th key={h} className="px-3 py-1.5 text-[10px] uppercase tracking-wider" style={{ color: 'var(--text-muted)' }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.alerts.map((a, i) => (
                    <tr key={`${a.rule_id}-${i}`} style={{ borderBottom: '1px solid var(--border-subtle)' }}>
                      <td className="px-3 py-1.5" style={{ color: 'var(--color-primary)' }}>{a.rule_id ?? '—'}</td>
                      <td className="px-3 py-1.5" style={{ color: 'var(--color-threat)' }}>{a.src_ip ?? '—'}</td>
                      <td className="px-3 py-1.5 font-sans" style={{ color: 'var(--text-primary)' }}>{a.attack ?? '—'}</td>
                      <td className="px-3 py-1.5"><StatusBadge value={a.severity} /></td>
                      <td className="px-3 py-1.5" style={{ color: 'var(--color-warning)' }}>{a.score ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
